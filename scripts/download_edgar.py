"""Download the project's SEC EDGAR filings reproducibly.

Run from the project root:
    python -m scripts.download_edgar --dry-run   # only print what would be downloaded
    python -m scripts.download_edgar             # download + write data/manifest.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger("download_edgar")
cfg = load_config()

# One Session re-uses the network connection for every request (faster than new connections).
session = requests.Session()

# SEC requires a User-Agent with name + email. The config holds the NAME of the environment
# variable ("EDGAR_USER_AGENT"); its VALUE comes from .env, which load_config() loaded.
user_agent = os.getenv(cfg["edgar"]["user_agent_env"])
session.headers.update({"User-Agent": user_agent})

# Minimum seconds between two requests, e.g. 1 / 5 = 0.2
MIN_INTERVAL = 1.0 / cfg["edgar"]["max_requests_per_second"]
_last_request_time = 0.0


def fetch(url: str) -> requests.Response:
    """GET a URL while staying under the SEC rate limit. Raises an error on HTTP failure."""
    global _last_request_time

    elapsed = time.monotonic() - _last_request_time   # seconds since the previous request
    wait = MIN_INTERVAL - elapsed                     # how much of the 0.2 s is still missing
    if wait > 0:
        time.sleep(wait)

    response = session.get(url, timeout=cfg["edgar"]["timeout_seconds"])
    _last_request_time = time.monotonic()

    response.raise_for_status()   # raises requests.HTTPError for 4xx / 5xx status codes

    log.info("GET %s -> %d (%d bytes)", url, response.status_code, len(response.content))
    return response


def to_rows(recent: dict) -> list[dict]:
    """Convert EDGAR's column-wise 'filings.recent' into one dict per filing.

    Example: {"form": ["10-K", "8-K"], "filingDate": ["2024-11-01", "2024-10-31"]}
          -> [{"form": "10-K", "filingDate": "2024-11-01"}, {"form": "8-K", "filingDate": "2024-10-31"}]
    """
    n = len(recent["form"])          # number of filings (every column has the same length)
    rows = []
    for i in range(n):
        row = {}
        for key in recent:           # key = column name, e.g. "form", "filingDate"
            row[key] = recent[key][i]    # the i-th value of that column belongs to filing i
        rows.append(row)
    return rows


def fiscal_year_of(report_date: str) -> int:
    """Fiscal year = calendar year of the period end date ('2024-01-28' -> 2024).

    Holds for Apple, Microsoft and NVIDIA: each names its fiscal year after the year it ends in.
    """
    return int(report_date[:4])      # "2024-01-28"[:4] -> "2024" -> 2024


ARCHIVE = cfg["edgar"]["base_archive_url"]


def filing_url(cik: str, accession: str, filename: str) -> str:
    """Build .../Archives/edgar/data/{CIK without leading zeros}/{accession without dashes}/{filename}."""
    return f"{ARCHIVE}/{int(cik)}/{accession.replace('-', '')}/{filename}"


def make_record(company: dict, row: dict, fiscal_period: str, fmt: str, filename: str) -> dict:
    """One line of our download list (and later of manifest.csv)."""
    return {
        "ticker": company["ticker"],
        "cik": company["cik"],
        "form": row["form"],
        "fiscal_period": fiscal_period,          # e.g. "FY2024", "Q4 FY2024", "Q1 FY2024"
        "report_date": row["reportDate"],        # end of the period the filing covers
        "event_date": "",                        # only used for 8-Ks (see select_filings)
        "filing_date": row["filingDate"],
        "accession": row["accessionNumber"],
        "format": fmt,                           # html | txt | json
        "url": filing_url(company["cik"], row["accessionNumber"], filename),
    }


def select_filings(company: dict, rows: list[dict]) -> list[dict]:
    """Apply the three selection rules to one company's filings.

    Rule 1: one 10-K per fiscal year in scope (config: fiscal_years).
    Rule 2: for each of those years, the first 8-K with item 2.02 (earnings release)
            filed after the fiscal year ended = the year-end (Q4 + full-year) release.
    Rule 3: the first N 10-Qs after the previous year's 10-K period end
            = Q1, Q2 ... of the last fiscal year in scope (config: ten_q_per_company).
    """
    fiscal_years = cfg["fiscal_years"]
    oldest_first = sorted(rows, key=lambda r: r["filingDate"])
    selected = []

    # Rule 1: one 10-K per fiscal year in scope
    ten_ks = [r for r in oldest_first
              if r["form"] == "10-K" and fiscal_year_of(r["reportDate"]) in fiscal_years]

    for k in ten_ks:
        fy = fiscal_year_of(k["reportDate"])
        selected.append(make_record(company, k, f"FY{fy}", "html", k["primaryDocument"]))

        # Rule 2: first earnings release (item 2.02) filed after this fiscal year ended
        for r in oldest_first:
            if (r["form"] == "8-K" and "2.02" in r["items"].split(",")
                    and r["filingDate"] > k["reportDate"]):
                # the full submission .txt contains the press release (Exhibit 99.1)
                rec = make_record(company, r, f"Q4 FY{fy}", "txt", f"{r['accessionNumber']}.txt")
                # For an 8-K, EDGAR's reportDate is the EVENT date (release day), not the end of
                # the fiscal period it reports on. Store the 10-K's period end as the period, so
                # the release and the 10-K for the same year share one period; keep the event date.
                rec["event_date"] = rec["report_date"]
                rec["report_date"] = k["reportDate"]
                selected.append(rec)
                break                                  # only the FIRST one after year end

    # Rule 3: the first N 10-Qs of the last fiscal year in scope
    last_fy = max(fiscal_years)
    prev_year_end = next(k["reportDate"] for k in ten_ks if fiscal_year_of(k["reportDate"]) == last_fy - 1)
    ten_qs = [r for r in oldest_first if r["form"] == "10-Q" and r["reportDate"] > prev_year_end]
    for q, r in enumerate(ten_qs[: cfg["edgar"]["ten_q_per_company"]], start=1):
        selected.append(make_record(company, r, f"Q{q} FY{last_fy}", "html", r["primaryDocument"]))

    return selected


def make_facts_record(company: dict) -> dict:
    """Record for the company's XBRL 'company facts' JSON (all tagged numbers, all years).

    Unlike a filing, this is a LIVE API answer: the SEC adds facts as new filings arrive,
    so its SHA-256 changes over time. retrieved_at in the manifest records when we got it.
    """
    return {
        "ticker": company["ticker"],
        "cik": company["cik"],
        "form": "XBRL-FACTS",
        "fiscal_period": "all",
        "report_date": "",
        "event_date": "",
        "filing_date": "",
        "accession": "",
        "format": "json",
        "url": cfg["edgar"]["companyfacts_url"].format(cik=company["cik"]),
    }


# ----------------------------------------------------------------------------- download

RAW_DIR = cfg.path("raw_dir")
EXTENSIONS = {"html": ".htm", "txt": ".txt", "json": ".json"}

# Column order of data/manifest.csv
MANIFEST_FIELDS = ["ticker", "cik", "form", "fiscal_period", "report_date", "event_date",
                   "filing_date", "accession", "format", "url", "local_path", "size_bytes",
                   "sha256", "retrieved_at"]


def local_path_for(rec: dict) -> Path:
    """Where a record is saved, e.g. data/raw/AAPL/10-K_FY2024_0000320193-24-000123.htm"""
    if rec["form"] == "XBRL-FACTS":
        name = f"companyfacts_CIK{rec['cik']}.json"
    else:
        period = rec["fiscal_period"].replace(" ", "_")          # "Q4 FY2024" -> "Q4_FY2024"
        name = f"{rec['form']}_{period}_{rec['accession']}{EXTENSIONS[rec['format']]}"
    return RAW_DIR / rec["ticker"] / name


def sha256_of(data: bytes) -> str:
    """64-character hex fingerprint of the bytes (identical bytes <=> identical hash)."""
    return hashlib.sha256(data).hexdigest()


def download_one(rec: dict) -> dict:
    """Download one file (or reuse the cached copy) and add local_path, size and SHA-256."""
    path = local_path_for(rec)

    if path.exists():
        # Cache: never download the same file twice (fast re-runs, polite to the SEC).
        data = path.read_bytes()
        log.info("cached      %s", path.relative_to(PROJECT_ROOT).as_posix())
    else:
        data = fetch(rec["url"]).content       # raw bytes, exactly as the SEC served them
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temporary ".part" file first and rename it only when complete:
        # a crash mid-write leaves a .part file, never a truncated file with the real name.
        tmp = path.with_name(path.name + ".part")
        tmp.write_bytes(data)
        tmp.replace(path)
        log.info("downloaded  %s", path.relative_to(PROJECT_ROOT).as_posix())

    rec["local_path"] = path.relative_to(PROJECT_ROOT).as_posix()
    rec["size_bytes"] = len(data)
    rec["sha256"] = sha256_of(data)
    # File modification time = when we downloaded it (UTC, ISO format)
    rec["retrieved_at"] = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
    return rec


def write_manifest(records: list[dict]) -> Path:
    """Write data/manifest.csv: one row per file, enough to rebuild and verify the dataset."""
    manifest = cfg.path("manifest")
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS)
        writer.writeheader()
        writer.writerows(records)
    return manifest


# ----------------------------------------------------------------------------- main

def build_download_list() -> list[dict]:
    """All records to download: the selected filings + one company-facts JSON per company."""
    records = []
    for company in cfg["companies"]:
        data = fetch(cfg["edgar"]["submissions_url"].format(cik=company["cik"])).json()
        records += select_filings(company, to_rows(data["filings"]["recent"]))
        records.append(make_facts_record(company))
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Download the SEC EDGAR dataset and write data/manifest.csv")
    parser.add_argument("--dry-run", action="store_true",
                        help="only print the files that would be downloaded")
    args = parser.parse_args()

    if not user_agent or "example.com" in user_agent:
        log.error("Set EDGAR_USER_AGENT in .env (\"Your Name your@email\"); the SEC requires it")
        return 1

    records = build_download_list()
    for rec in records:
        log.info("%-4s %-10s %-10s period %-10s filed %-10s %-4s %s",
                 rec["ticker"], rec["form"], rec["fiscal_period"], rec["report_date"],
                 rec["filing_date"], rec["format"], rec["url"])
    log.info("%d files selected", len(records))

    if args.dry_run:
        log.info("Dry run: nothing downloaded")
        return 0

    start = time.monotonic()
    for rec in records:
        download_one(rec)
    manifest = write_manifest(records)

    total_mb = sum(rec["size_bytes"] for rec in records) / 1_000_000
    log.info("%d files (%.1f MB) ready in %.1f s; manifest written to %s",
             len(records), total_mb, time.monotonic() - start, manifest.relative_to(PROJECT_ROOT).as_posix())
    return 0


if __name__ == "__main__":
    sys.exit(main())
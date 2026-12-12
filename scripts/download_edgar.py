"""Download the project's SEC EDGAR filings reproducibly.

Run from the project root:
    python -m scripts.download_edgar --dry-run   # only print what would be downloaded
    python -m scripts.download_edgar             # download + write data/manifest.csv
"""
from __future__ import annotations

import os
import time

import requests

from src.utils.config import load_config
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


if __name__ == "__main__":
    # Temporary test (becomes --dry-run in step 1.9): print the selected filings per company.
    total = 0
    for company in cfg["companies"]:
        data = fetch(cfg["edgar"]["submissions_url"].format(cik=company["cik"])).json()
        selected = select_filings(company, to_rows(data["filings"]["recent"]))
        total += len(selected)
        for rec in selected:
            log.info("%-4s %-5s %-10s period %s filed %s  %-4s %s",
                     rec["ticker"], rec["form"], rec["fiscal_period"], rec["report_date"],
                     rec["filing_date"], rec["format"], rec["url"])
    log.info("Selected %d filings (+ %d XBRL company-facts JSON files)", total, len(cfg["companies"]))
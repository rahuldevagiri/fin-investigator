"""Document-level metadata: who, what form, which period.

For files of our dataset the metadata comes from data/manifest.csv (written by the downloader),
so it is exact and traceable to the SEC. Uploaded files have no manifest row; their metadata
is left empty here and filled by the classifier / upload form later.
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from src.utils.config import PROJECT_ROOT, load_config

cfg = load_config()

# ticker -> company name, from the config
COMPANY_NAMES = {c["ticker"]: c["name"] for c in cfg["companies"]}

# The metadata fields every document carries (empty string if unknown)
META_FIELDS = ["ticker", "cik", "company", "form", "fiscal_period", "report_date",
               "event_date", "filing_date", "accession", "url"]


@lru_cache(maxsize=1)
def _manifest_by_path() -> dict[str, dict]:
    """Read manifest.csv once: local_path (e.g. 'data/raw/AAPL/...htm') -> row."""
    manifest = cfg.path("manifest")
    if not manifest.exists():
        return {}
    with manifest.open(encoding="utf-8") as f:
        return {row["local_path"]: row for row in csv.DictReader(f)}


def metadata_for(path: str | Path) -> dict:
    """Metadata for a file: from the manifest if it is part of the dataset, else empty fields."""
    path = Path(path).resolve()
    try:
        key = path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:              # file outside the project (e.g. an upload in a temp folder)
        key = ""
    row = _manifest_by_path().get(key, {})
    meta = {field: row.get(field, "") for field in META_FIELDS}
    meta["company"] = COMPANY_NAMES.get(meta["ticker"], "")
    meta["in_manifest"] = bool(row)
    return meta

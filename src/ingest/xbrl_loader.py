"""Load the SEC XBRL 'company facts' JSON into (1) a structured facts table and (2) text statements.

JSON structure:
    facts -> taxonomy ("us-gaap") -> concept ("NetIncomeLoss") -> units ("USD") -> list of values
    each value: {start, end, val, accn, fy, fp, form, filed, frame}

THE TRAP: "fy" and "fp" describe the FILING that reported the value, not the period the value is
about. Apple's FY2023 revenue (period 2022-09-25 to 2023-09-30) appears three times: in the FY2023
10-K (fy=2023), and again as the comparison column of the FY2024 and FY2025 10-Ks (fy=2024, 2025).
So we derive the period ONLY from start/end dates and ignore fy/fp for that purpose.

Why two outputs:
- facts table (ParsedDocument.facts -> SQLite in step 2.5): exact numbers for the numeric verifier
  and the contradiction module (one row per value per filing, so restatements stay visible);
- text statements (ParsedDocument.sections): the key metrics written as short sentences so that
  JSON content is searchable like any other document.

Try it:  python -m src.ingest.xbrl_loader data/raw/NVDA/companyfacts_CIK0001045810.json
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from src.ingest.models import ParsedDocument, Section
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
X = cfg["xbrl"]

# concept name -> canonical metric, e.g. "Revenues" -> "revenue"
CONCEPT_TO_METRIC = {concept: metric
                     for metric, concepts in X["key_metrics"].items() for concept in concepts}


def period_type(start: str | None, end: str) -> str:
    """Classify a fact's period from its dates: instant, annual, quarter or other."""
    if not start:
        return "instant"                      # balance-sheet value "as of" a date
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days
    if X["annual_days"][0] <= days <= X["annual_days"][1]:
        return "annual"
    if X["quarter_days"][0] <= days <= X["quarter_days"][1]:
        return "quarter"
    return "other"                            # e.g. six or nine months year-to-date


def extract_facts(data: dict) -> list[dict]:
    """Flatten the JSON into one row per (concept, unit, value, filing), within the configured scope."""
    first_end, last_end = X["period_end_range"]
    rows = []
    for taxonomy in X["taxonomies"]:
        for concept, body in data["facts"].get(taxonomy, {}).items():
            for unit, values in body["units"].items():
                for v in values:
                    if v.get("form") not in X["forms"] or not (first_end <= v["end"] <= last_end):
                        continue
                    ptype = period_type(v.get("start"), v["end"])
                    rows.append({
                        "taxonomy": taxonomy,
                        "concept": concept,
                        "metric": CONCEPT_TO_METRIC.get(concept, ""),
                        "label": body.get("label") or concept,
                        "unit": unit,
                        "start": v.get("start", ""),
                        "end": v["end"],
                        "period_type": ptype,
                        "value": v["val"],
                        "form": v["form"],
                        "accession": v["accn"],
                        "filed": v["filed"],
                        "filing_fy": v.get("fy"),     # fiscal year of the FILING (see trap above)
                        "filing_fp": v.get("fp"),
                    })
    return rows


def format_value(value: float, unit: str) -> str:
    """391035000000, 'USD' -> '391,035 million USD' (filings report in millions)."""
    if unit == "USD" and abs(value) >= 1_000_000:
        return f"{value / 1_000_000:,.0f} million USD"
    if unit == "USD/shares":
        return f"{value} USD per share"
    if unit == "shares":
        return f"{value:,.0f} shares"
    return f"{value:,} {unit}"


def describe_period(fact: dict) -> str:
    if fact["period_type"] == "instant":
        return f"as of {fact['end']}"
    if fact["period_type"] == "annual":
        # the fiscal year is named after the calendar year it ends in (holds for our 3 companies)
        return f"for fiscal year {fact['end'][:4]} ({fact['start']} to {fact['end']})"
    if fact["period_type"] == "quarter":
        return f"for the quarter {fact['start']} to {fact['end']}"
    return f"for the period {fact['start']} to {fact['end']}"


def build_statements(company: str, facts: list[dict]) -> list[Section]:
    """One section per key metric; one sentence per distinct (period, value), listing its filings."""
    groups: dict[tuple, list[dict]] = {}
    for f in facts:
        if f["metric"] and f["period_type"] in ("annual", "quarter", "instant"):
            key = (f["metric"], f["concept"], f["unit"], f["start"], f["end"], f["value"])
            groups.setdefault(key, []).append(f)

    sections: dict[str, Section] = {}
    for (metric, concept, unit, start, end, value), reported in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][4], kv[0][3])):
        filings = ", ".join(f"{r['form']} filed {r['filed']} (accession {r['accession']})"
                            for r in sorted(reported, key=lambda r: r["filed"]))
        sentence = (f"{company} reported {metric.replace('_', ' ')} (XBRL us-gaap:{concept}) "
                    f"{describe_period(reported[0])} of {format_value(value, unit)}. "
                    f"Source: {filings}.")
        section = sections.setdefault(metric, Section(title=f"XBRL facts: {metric.replace('_', ' ')}"))
        section.text += sentence + "\n"
    for s in sections.values():
        s.text = s.text.strip()
    return list(sections.values())


def load_xbrl_json(path: str | Path) -> ParsedDocument:
    """Load a company-facts JSON as a ParsedDocument with facts + key-metric statements."""
    path = Path(path)
    data = json.loads(path.read_bytes())
    facts = extract_facts(data)
    doc = ParsedDocument(source_path=str(path), format="json",
                         sections=build_statements(data["entityName"], facts), facts=facts)
    log.info("Loaded %s: %d facts in scope, %d key-metric statements",
             path.name, len(facts), len(doc.finalize().text.splitlines()))
    return doc


if __name__ == "__main__":
    document = load_xbrl_json(sys.argv[1])
    for s in document.sections:
        print(f"--- {s.title}")
        print(s.text[:900])

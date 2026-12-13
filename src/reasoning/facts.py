"""Structured lookup in the XBRL facts table: exact numbers for (company, metric, period).

Used by the extractive Ask mode now and by the numeric checks of the verifier (Phase 8).

A company files the same number again in later filings (comparative columns), so one period
usually has several facts. If the VALUES differ, the number was RESTATED, e.g. NVIDIA's FY2024
diluted EPS: 11.93 in the FY2024 10-K, 1.19 in the FY2025 10-K after the 10-for-1 stock split.
Both are returned, marked "as originally reported" and "latest filing", never silently merged.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from src.ingest.xbrl_loader import format_value
from src.retrieval.temporal import Period, date_range
from src.utils.config import load_config

cfg = load_config()
TICKERS = [c["ticker"] for c in cfg["companies"]]

# query words -> metric names of the facts table (terminology map + the balance-sheet metrics)
METRIC_WORDS = {metric: list(words) for metric, words in cfg["terminology"].items()}
METRIC_WORDS.setdefault("total_assets", []).append("total assets")
METRIC_WORDS.setdefault("cash_and_equivalents", []).extend(["cash and cash equivalents", "cash"])
METRIC_RE = {m: re.compile(r"\b(" + "|".join(re.escape(w) for w in sorted(ws, key=len, reverse=True)) + r")\b",
                           re.IGNORECASE) for m, ws in METRIC_WORDS.items()}
INSTANT_METRICS = {"total_assets", "cash_and_equivalents"}       # balance sheet: "as of" a date


def find_metrics(query: str) -> list[str]:
    # "cost of revenue" is not revenue: same exclusion list as relation extraction
    masked = re.sub(r"\b(" + "|".join(re.escape(s) for s in cfg["terminology_exclude"]) + r")\b", " ",
                    query, flags=re.IGNORECASE)
    return [m for m, pattern in METRIC_RE.items() if pattern.search(masked)]


@dataclass
class FactAnswer:
    ticker: str
    metric: str
    period: str
    value: str                      # formatted, e.g. "383,285 million USD"
    raw_value: float
    unit: str
    start: str
    end: str
    form: str
    accession: str
    filed: str
    note: str = ""                  # "as originally reported" / "latest filing (restated)"


def lookup(conn, tickers: list[str], metrics: list[str], periods: list[Period]) -> list[FactAnswer]:
    """Facts for every (ticker, metric, period); restated values are returned as separate rows."""
    tickers = tickers or TICKERS
    periods = [p for p in periods if not p.calendar] or [Period(y) for y in cfg["fiscal_years"]]
    answers = []
    for ticker in tickers:
        for metric in metrics:
            for period in periods:
                start, end = date_range(ticker, period)
                if metric in INSTANT_METRICS:
                    rows = conn.execute("""SELECT * FROM facts WHERE ticker=? AND metric=? AND "end"=?
                                           AND period_type='instant' ORDER BY filed""",
                                        (ticker, metric, end.isoformat())).fetchall()
                else:
                    rows = conn.execute("""SELECT * FROM facts WHERE ticker=? AND metric=? AND start=? AND "end"=?
                                           ORDER BY filed""",
                                        (ticker, metric, start.isoformat(), end.isoformat())).fetchall()
                if not rows:
                    continue
                first, last = rows[0], rows[-1]
                restated = first["value"] != last["value"]
                for row, note in ([(first, "as originally reported"), (last, "latest filing: RESTATED")] if restated
                                  else [(first, f"same value in {len(rows)} filing(s)")]):
                    answers.append(FactAnswer(ticker, metric, period.label(), format_value(row["value"], row["unit"]),
                                              row["value"], row["unit"], row["start"] or "", row["end"], row["form"],
                                              row["accession"], row["filed"], note))
    return answers


if __name__ == "__main__":
    from src.storage.db import connect
    conn = connect()
    try:
        for a in lookup(conn, ["NVDA"], ["eps_diluted", "revenue"], [Period(2024)]) + \
                 lookup(conn, ["AAPL"], find_metrics("Apple total net sales"), [Period(2023)]) + \
                 lookup(conn, ["MSFT"], ["revenue"], [Period(2024, 2)]):
            print(f"{a.ticker} {a.metric} {a.period}: {a.value}  [{a.form} filed {a.filed}, {a.note}]")
    finally:
        conn.close()

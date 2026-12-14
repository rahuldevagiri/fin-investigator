"""Split a multi-part question into simple sub-questions (rule-based).

Example: "Did Apple's R&D spending grow faster than its revenue from fiscal 2022 to fiscal 2023?"
  companies [AAPL] x metrics [rd_expense, revenue] x periods [FY2022, FY2023]
  -> 4 sub-questions: Apple R&D FY2022, Apple R&D FY2023, Apple revenue FY2022, Apple revenue FY2023
  operations [change, compare]: compute both growth rates, then compare them.

How it works:
1. Find the companies (router.find_companies), the metrics (facts.find_metrics, with the
   terminology map) and the periods (temporal.parse: "from fiscal 2022 to fiscal 2024" gives all
   three years).
2. Every combination company x metric x period is one sub-question. Each one has a structured part
   (for the XBRL lookup) and a short text (for retrieval).
3. Cue words from the config say which operations combine the answers: compare, change, ratio, sum.
   The arithmetic itself is done later in Python (multistep.py), never by an LLM.

If no metric from the terminology map is found ("number of employees", "Data Center revenue",
"total operating expenses"), the sub-question has no metric. Then it is answered by retrieval only,
with the question's topic restricted to one company and one period.

An LLM decomposition is optional in the plan; it is not used here (the LLM provider is built in
Phase 8), so every plan says source="rules".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.reasoning.facts import METRIC_RE, find_metrics
from src.retrieval.router import COMPANY_ALIASES, _cue_re, find_companies
from src.retrieval.temporal import YEAR, Period, parse
from src.utils.config import load_config

cfg = load_config()
RS = cfg["reasoning"]
OPERATION_RES = {op: _cue_re(cues) for op, cues in RS["operations"].items()}
COMPANY_NAMES = {c["ticker"]: c["name"] for c in cfg["companies"]}
# "the first two quarters of fiscal 2024" -> Q1 and Q2 (the temporal parser only gives FY2024)
FIRST_QUARTERS_RE = re.compile(r"\bfirst\s+(two|three|2|3)\s+(?:fiscal\s+)?quarters\b", re.IGNORECASE)
QUARTER_COUNT = {"two": 2, "three": 3, "2": 2, "3": 3}
# A capitalised name right before a revenue word is a part of the company, not the whole company:
# "Data Center revenue", "Intelligent Cloud revenue", "Services net sales". XBRL `revenue` is the
# CONSOLIDATED total, so such a question must not be answered with it (entity/scope check).
SEGMENT_RE = re.compile(r"\b((?:[A-Z][A-Za-z&]*\s+){1,3})(?=(?:revenue|revenues|net sales|sales)\b)")
NOT_SEGMENT_WORDS = {"total", "net", "the"}
# words removed when the question is turned into a topic for retrieval
QUESTION_WORDS_RE = re.compile(r"\b(how|why|did|does|do|what|was|were|is|which|whose|by|much|many|factor|the|its|their|of|"
                               r"from|to|between|and|or|in|at|end|each|year|fiscal)\b|[?,.']", re.IGNORECASE)


@dataclass
class SubQuestion:
    ticker: str
    metric: str | None          # canonical metric name (xbrl.key_metrics), None = text only
    period: Period
    text: str                   # short query for retrieval, e.g. "Apple Inc. revenue FY2023"


@dataclass
class Plan:
    query: str
    operations: list[str]                       # compare / change / ratio / sum (empty = plain lookup)
    sub_questions: list[SubQuestion]
    ratio: tuple[str, str] | None = None        # (numerator metric, denominator metric)
    segment: str | None = None                  # "Data Center": a part of the company, not the total
    source: str = "rules"
    notes: list[str] = field(default_factory=list)

    @property
    def is_multi_step(self) -> bool:
        return len(self.sub_questions) > 1


def find_operations(query: str) -> list[str]:
    return [op for op, pattern in OPERATION_RES.items() if pattern.search(query)]


def _periods(query: str, tickers: list[str], notes: list[str]) -> list[Period]:
    periods = [p for p in parse(query, tickers).periods if not p.calendar]
    first = FIRST_QUARTERS_RE.search(query)
    if first:
        n = QUARTER_COUNT[first.group(1).lower()]
        years = sorted({p.fiscal_year for p in periods})
        periods = [Period(y, q) for y in years for q in range(1, n + 1)]
        notes.append(f"'{first.group(0)}' -> quarters 1 to {n}")
    return periods


def _metric_text(query: str, metric: str) -> str:
    """The words the question itself uses for the metric ("R&D spending" -> "R&D"); a metric the
    question does not name (a ratio denominator) is written as its plain name: "revenue"."""
    found = METRIC_RE[metric].search(query)
    return found.group(0) if found else metric.replace("_", " ")


def find_segment(query: str) -> str | None:
    for m in SEGMENT_RE.finditer(query):
        words = [w for w in m.group(1).split() if w.lower() not in NOT_SEGMENT_WORDS]
        name = " ".join(words)
        if name and name.lower() not in COMPANY_ALIASES:
            return name
    return None


def _topic(query: str) -> str:
    """The question without company names, years and question words: 'number employees change'."""
    text = query
    for alias in sorted(COMPANY_ALIASES, key=len, reverse=True):
        text = re.sub(r"\b" + re.escape(alias) + r"(?:'s)?\b", " ", text, flags=re.IGNORECASE)
    text = re.sub(YEAR, " ", text, flags=re.IGNORECASE)
    text = QUESTION_WORDS_RE.sub(" ", text)
    return " ".join(text.split())


def decompose(query: str) -> Plan:
    notes: list[str] = []
    tickers = find_companies(query)
    metrics = find_metrics(query)
    periods = _periods(query, tickers, notes)
    operations = find_operations(query)
    segment = find_segment(query)
    if segment and "revenue" in metrics:
        metrics.remove("revenue")
        notes.append(f"segment '{segment}' -> not the consolidated revenue; answered by retrieval")

    ratio = None
    if "ratio" in operations:
        denominator = RS["ratio_denominator"]
        if denominator not in metrics:
            metrics.append(denominator)
            notes.append(f"ratio with one metric -> divided by {denominator}")
        numerators = [m for m in metrics if m != denominator]
        ratio = (numerators[0], denominator) if numerators else None

    if not tickers:
        notes.append("no company named -> cannot decompose")
    if not periods:
        notes.append("no period found -> sub-questions without a period are not built")
    if not metrics:
        notes.append("no known metric -> text-only sub-questions (retrieval, no XBRL lookup)")

    topic = _topic(query)
    subs = []
    for ticker in tickers:
        for period in periods:
            if metrics:
                for metric in metrics:
                    subs.append(SubQuestion(ticker, metric, period,
                                            f"{COMPANY_NAMES[ticker]} {_metric_text(query, metric)} {period.label()}"))
            else:
                subs.append(SubQuestion(ticker, None, period, f"{COMPANY_NAMES[ticker]} {topic} {period.label()}"))
    return Plan(query, operations, subs, ratio, segment, notes=notes)


if __name__ == "__main__":
    import sys

    questions = sys.argv[1:] or [
        "Did Apple's R&D spending grow faster than its revenue from fiscal 2022 to fiscal 2023?",
        "What was Microsoft's total revenue in the first two quarters of fiscal 2024 combined?",
        "How did Apple's number of employees change from fiscal 2022 to fiscal 2023?",
    ]
    for q in questions:
        plan = decompose(q)
        print(f"\n{q}\n  operations: {plan.operations}  ratio: {plan.ratio}  notes: {plan.notes}")
        for s in plan.sub_questions:
            print(f"  - {s.ticker} {s.metric} {s.period.label()}: {s.text}")

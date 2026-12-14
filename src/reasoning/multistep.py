"""Answer a multi-part question step by step: decompose, look up each part, combine in Python.

1. decompose.py splits the question into sub-questions (company x metric x period).
2. For every sub-question:
   - the exact number from the XBRL facts table (facts.lookup), if it has a metric
   - the best passages from retrieval (its own short query, e.g. "Apple Inc. R&D FY2023")
   Each result is stored as a Finding (an intermediate result with its source).
3. The numbers are combined in PYTHON, never by an LLM: ratio, sum, change (growth), compare.
4. The trace lists every source used, so it shows that >= 2 documents contributed.

Restated numbers (the same period reported with a different value in a later filing, e.g. NVIDIA
EPS after the 2024 stock split): the latest filing's value is used, so every number in a
comparison is on the same basis, and the restatement is written into the trace.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src.reasoning.decompose import COMPANY_NAMES, Plan, SubQuestion, decompose
from src.reasoning.facts import FactAnswer, lookup
from src.retrieval.search import Hit, Retriever
from src.utils.config import load_config

cfg = load_config()
RS = cfg["reasoning"]


@dataclass
class Finding:
    sub: SubQuestion
    fact: FactAnswer | None                 # exact XBRL number (None: no metric, or no fact found)
    restated: bool = False
    hits: list[Hit] = field(default_factory=list)

    @property
    def value(self) -> float | None:
        return self.fact.raw_value if self.fact else None


@dataclass
class MultiStepResult:
    plan: Plan
    findings: list[Finding]
    steps: list[str]                        # each calculation, written out
    answer: str
    sources: list[str]                      # distinct documents / filings that contributed

    @property
    def n_sources(self) -> int:
        return len(self.sources)


# ----------------------------------------------------------------------------- formatting

def money(value: float, unit: str) -> str:
    if unit == "USD" and abs(value) >= 1e6:
        return f"${value / 1e6:,.0f} million"
    if unit.startswith("USD"):                              # USD/shares (EPS)
        return f"${value:,.2f}"
    return f"{value:,.2f}"


def pct(x: float) -> str:
    return f"{x:+.1f}%"


METRIC_NAMES = {"revenue": "revenue", "gross_profit": "gross profit", "operating_income": "operating income",
                "net_income": "net income", "rd_expense": "R&D expense", "eps_diluted": "diluted EPS",
                "total_assets": "total assets", "cash_and_equivalents": "cash and cash equivalents"}


def _label(ticker: str, name: str) -> str:
    """"AAPL", "rd_expense" -> "Apple R&D expense"."""
    for metric, words in METRIC_NAMES.items():
        name = name.replace(metric, words)
    return f"{COMPANY_NAMES[ticker].split()[0]} {name}"


# ----------------------------------------------------------------------------- steps 1-2

def find(sub: SubQuestion, conn, retriever: Retriever) -> Finding:
    fact, restated = None, False
    if sub.metric:
        facts = lookup(conn, [sub.ticker], [sub.metric], [sub.period])
        if facts:
            fact = facts[-1]                                # latest filing (see module docstring)
            restated = len(facts) > 1
    hits = retriever.search(sub.text, RS["sub_question_strategy"], k=RS["sub_question_k"]).hits
    return Finding(sub, fact, restated, hits)


# ----------------------------------------------------------------------------- step 3: combine

def _series(findings: list[Finding]) -> dict[tuple[str, str], list[Finding]]:
    """(ticker, metric) -> findings with a number, ordered by period."""
    series: dict[tuple[str, str], list[Finding]] = {}
    for f in findings:
        if f.value is not None:
            series.setdefault((f.sub.ticker, f.sub.metric), []).append(f)
    for fs in series.values():
        fs.sort(key=lambda f: (f.sub.period.fiscal_year, f.sub.period.quarter or 0))
    return series


def combine(plan: Plan, findings: list[Finding]) -> tuple[list[str], str]:
    """Do the arithmetic the operations ask for. Returns (written-out steps, short answer)."""
    steps: list[str] = []
    series = _series(findings)
    # values to work with: (ticker, name) -> [(period label, value, display)]
    values = {key: [(f.sub.period.label(), f.value, money(f.value, f.fact.unit)) for f in fs]
              for key, fs in series.items()}

    if "ratio" in plan.operations and plan.ratio:
        numerator, denominator = plan.ratio
        ratio_values = {}
        for ticker in dict.fromkeys(t for t, _ in series):
            num = dict((p, v) for p, v, _ in values.get((ticker, numerator), []))
            den = dict((p, v) for p, v, _ in values.get((ticker, denominator), []))
            rows = []
            for period in [p for p in num if p in den]:
                r = num[period] / den[period] * 100
                unit = series[(ticker, numerator)][0].fact.unit
                steps.append(f"{_label(ticker, numerator)} / {METRIC_NAMES[denominator]} {period}: "
                             f"{money(num[period], unit)} / {money(den[period], unit)} = {r:.1f}%")
                rows.append((period, r, f"{r:.1f}%"))
            ratio_values[(ticker, f"{numerator} as % of {denominator}")] = rows
        values = ratio_values

    if "sum" in plan.operations:
        summed = {}
        for (ticker, name), rows in values.items():
            total = sum(v for _, v, _ in rows)
            unit = series[(ticker, name)][0].fact.unit if (ticker, name) in series else ""
            steps.append(f"{_label(ticker, name)} {' + '.join(p for p, _, _ in rows)}: "
                         f"{' + '.join(d for _, _, d in rows)} = {money(total, unit)}")
            summed[(ticker, name)] = [(" + ".join(p for p, _, _ in rows), total, money(total, unit))]
        values = summed

    # A ratio is already a percentage: its change is a DIFFERENCE in percentage points (12.4% -> 12.0%
    # is -0.4 pp), not a growth rate of a percentage (-2.6%), which would be misleading.
    is_ratio = "ratio" in plan.operations and plan.ratio is not None
    changes = {}
    if "change" in plan.operations:
        for (ticker, name), rows in values.items():
            if len(rows) < 2:
                continue
            for (p0, v0, d0), (p1, v1, d1) in zip(rows, rows[1:]):
                delta = f"{v1 - v0:+.1f} pp" if is_ratio else pct((v1 / v0 - 1) * 100)
                steps.append(f"{_label(ticker, name)} {p0} -> {p1}: {d0} -> {d1} ({delta})")
            (pf, vf, df), (pl, vl, dl) = rows[0], rows[-1]
            changes[(ticker, name)] = (vl - vf) if is_ratio else (vl / vf - 1) * 100
            if len(rows) > 2:
                overall = f"{changes[(ticker, name)]:+.1f} pp" if is_ratio else \
                    f"{pct(changes[(ticker, name)])}, factor {vl / vf:.2f}"
                steps.append(f"{_label(ticker, name)} {pf} -> {pl}: {overall}")
    change_text = (lambda v: f"{v:+.1f} pp") if is_ratio else pct

    if "compare" in plan.operations:
        if changes:
            ranked = sorted(changes.items(), key=lambda kv: kv[1], reverse=True)
            steps.append("change ranked: " + ", ".join(f"{_label(*k)} {change_text(v)}" for k, v in ranked))
            answer = f"{_label(*ranked[0][0])} grew most ({change_text(ranked[0][1])})"
            answer += (f", vs {_label(*ranked[1][0])} {change_text(ranked[1][1])}." if len(ranked) > 1 else ".")
        else:
            latest = {k: rows[-1] for k, rows in values.items() if rows}
            ranked = sorted(latest.items(), key=lambda kv: kv[1][1], reverse=True)
            steps.append("ranked: " + ", ".join(f"{_label(*k)} {r[2]} ({r[0]})" for k, r in ranked))
            answer = f"{_label(*ranked[0][0])} is highest: {ranked[0][1][2]}." if ranked else ""
    elif changes:
        answer = "; ".join(f"{_label(*k)} {values[k][0][0]} -> {values[k][-1][0]}: {values[k][0][2]} -> "
                           f"{values[k][-1][2]} ({change_text(v)})" for k, v in changes.items()) + "."
    else:
        answer = "; ".join(f"{_label(*k)} {p}: {d}" for k, rows in values.items() for p, _, d in rows)
        answer = answer + "." if answer else ""

    missing = [f.sub for f in findings if f.sub.metric and f.value is None]
    if missing:
        steps.append("no XBRL number for: " + ", ".join(f"{s.ticker} {s.metric} {s.period.label()}"
                                                        for s in missing))
    if not answer:
        answer = "No numbers to combine: read the passages of each sub-question."
    return steps, answer


def _sources(findings: list[Finding]) -> list[str]:
    sources = []
    for f in findings:
        if f.fact:
            sources.append(f"{f.fact.ticker} {f.fact.form} filed {f.fact.filed} (XBRL, {f.fact.accession})")
        sources += [f"{h.ticker} {h.form} {h.fiscal_period}" for h in f.hits[:1]]   # best passage per step
    return list(dict.fromkeys(sources))


def answer(query: str, conn=None, retriever: Retriever | None = None) -> MultiStepResult:
    own = retriever is None
    retriever = retriever or Retriever()
    conn = conn or retriever.conn
    try:
        plan = decompose(query)
        findings = [find(sub, conn, retriever) for sub in plan.sub_questions]
    finally:
        if own:
            retriever.close()
    steps, short = combine(plan, findings)
    for f in findings:
        if f.restated:
            steps.append(f"{f.sub.ticker} {f.sub.metric} {f.sub.period.label()}: restated in a later filing; "
                         f"latest value used ({f.fact.value})")
    return MultiStepResult(plan, findings, steps, short, _sources(findings))


if __name__ == "__main__":
    import sys

    questions = sys.argv[1:] or [
        "Did Apple's R&D spending grow faster than its revenue from fiscal 2022 to fiscal 2023?",
        "Compare the gross margin percentage of Apple and NVIDIA in fiscal 2024.",
    ]
    r = Retriever()
    try:
        for q in questions:
            res = answer(q, retriever=r)
            print(f"\n{q}\n  answer: {res.answer}")
            for s in res.steps:
                print(f"  step: {s}")
            print(f"  sources ({res.n_sources}):")
            for s in res.sources:
                print(f"    - {s}")
    finally:
        r.close()

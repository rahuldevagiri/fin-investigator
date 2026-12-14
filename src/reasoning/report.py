"""The investigation report: five sections for one question (master prompt, Section E).

  1. Supported facts       numbers found in the filings, each with its source
  2. Conflicting evidence  other claims about the same numbers that disagree, each with the
                           explanation from contradictions.py (period, entity, scope, restatement,
                           or genuine)
  3. Inferences            what WE computed (growth, ratio, sum, ranking): not stated in any filing
  4. Missing information   what the question needs but the corpus does not give
  5. Uncertainty           why the answer could still be off (restatements, rounding, text-only
                           steps, extraction errors, unequal period lengths)

Everything is built from the multi-step result (multistep.py) and the contradiction checks; no
LLM. Keeping facts and inferences apart lets a reader see which numbers were quoted and which
were calculated.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.reasoning.claims import Claim, Source, claims_about, parse_amount
from src.reasoning.contradictions import check_assertion, check_period, period_length_note
from src.reasoning.multistep import MultiStepResult, _label, answer as multistep_answer
from src.retrieval.search import Retriever

# a dollar amount stated in the question: "Was Microsoft's revenue $105.4 billion ..."
QUESTION_AMOUNT_RE = re.compile(r"\$\s?[\d,]+(?:\.\d+)?\s*(?:billion|million|thousand)?", re.I)
SHOWN_LABELS = ("restatement", "scope", "period", "genuine")     # "entity" pairs are summarised


@dataclass
class Line:
    text: str
    source: str = ""                    # citation; empty for our own calculations


@dataclass
class Report:
    query: str
    answer: str
    supported: list[Line] = field(default_factory=list)
    conflicts: list[Line] = field(default_factory=list)
    inferences: list[Line] = field(default_factory=list)
    missing: list[Line] = field(default_factory=list)
    uncertainty: list[Line] = field(default_factory=list)
    result: MultiStepResult | None = None

    def sections(self) -> list[tuple[str, list[Line]]]:
        return [("Supported facts", self.supported), ("Conflicting evidence", self.conflicts),
                ("Inferences", self.inferences), ("Missing information", self.missing),
                ("Uncertainty", self.uncertainty)]

    def to_text(self) -> str:
        out = [f"Q: {self.query}", f"Answer: {self.answer}"]
        for title, lines in self.sections():
            out.append(f"\n## {title}")
            out += [f"- {ln.text}" + (f"  [{ln.source}]" if ln.source else "") for ln in lines] or ["- (none)"]
        return "\n".join(out)


def asserted_claim(query: str, ticker: str, metric: str, period: str) -> Claim | None:
    """The number a yes/no question states, as a claim that can be checked."""
    m = QUESTION_AMOUNT_RE.search(query)
    amount = parse_amount(m.group(0)) if m else None
    if amount is None:
        return None
    value, precision = amount
    unit = "USD/shares" if metric == "eps_diluted" else "USD"
    return Claim(ticker, metric, period, value, unit, "consolidated", "level", precision,
                 Source("question", ticker, "", "", "", "the question", query))


def verdict(asserted: Claim, ref: Claim | None, comparisons) -> str:
    """Answer to "Was X's <metric> $N in <period>?": yes/no, and what $N really is if not."""
    stated = f"{asserted.describe_value()} ({asserted.entity} {asserted.metric.replace('_', ' ')} {asserted.period})"
    if ref is None:
        return f"Cannot check {stated}: no filed number for that period."
    if any(c.label == "consistent" and c.b is ref for c in comparisons):
        return f"Yes: {stated} matches the filed number {ref.describe_value()}."
    answer = f"No: the filed number is {ref.describe_value()}."
    elsewhere = [c for c in comparisons if c.b is not ref and c.label != "genuine"]
    if elsewhere:
        c = elsewhere[0]
        answer += (f" {asserted.describe_value()} matches {c.b.describe_value()}, the number for "
                   f"{c.b.scope}, {c.b.period} ({c.label} difference).")
    return answer


def segment_claims(conn, ticker: str, segment: str, period) -> list[Claim]:
    """Segment revenue has no XBRL fact in our facts table, but text and table claims carry the
    segment as their scope ("Data Center revenue for fiscal year 2024 was $47.5 billion")."""
    found = [c for c in claims_about(conn, ticker, "revenue", period)
             if c.kind == "level" and c.period == period.label() and c.scope.lower().startswith(segment.lower())]
    return sorted(found, key=lambda c: (c.precision, c.source.date))  # most exact (tables) first


def investigate(query: str, retriever: Retriever) -> Report:
    conn = retriever.conn
    result = multistep_answer(query, conn, retriever)
    plan = result.plan
    report = Report(query, result.answer, result=result)

    segment_values: list[tuple[str, Claim]] = []
    for f in result.findings:
        sub, period = f.sub, f.sub.period.label()
        name = _label(sub.ticker, sub.metric or "") if sub.metric else ""

        # 1. supported facts: the XBRL number and the best passage of every sub-question
        if f.fact:
            report.supported.append(Line(f"{name} {period}: {f.fact.value}",
                                         f"{f.fact.form} filed {f.fact.filed}, XBRL {f.fact.accession}"))
        if f.hits and not f.fact:                       # text-only step: the passage IS the evidence
            h = f.hits[0]
            report.supported.append(Line(f"passage for '{sub.text}': " + " ".join(h.text.split())[:220] + " ...",
                                         f"chunk {h.chunk_id}: {h.ticker} {h.form} {h.fiscal_period}"))

        # 4. missing
        if sub.metric and not f.fact:
            report.missing.append(Line(f"no XBRL number for {name} {period}"))
        if not sub.metric and plan.segment:
            found = segment_claims(conn, sub.ticker, plan.segment, sub.period)
            for c in found:
                report.supported.append(Line(f"{_label(sub.ticker, plan.segment)} revenue {period}: "
                                             f"{c.describe_value()} (claim from {c.source.kind})", c.source.cite()))
            if found:
                segment_values.append((period, found[0]))
                continue
        if not sub.metric:
            report.missing.append(Line(f"'{sub.text}': no structured number (a segment or text-only topic); "
                                       "only the passages above answer it"))
            continue

        # 2. conflicting evidence: every other claim about this number, explained
        asserted = asserted_claim(query, sub.ticker, sub.metric, period)
        if asserted:
            ref, comparisons = check_assertion(conn, asserted)
            report.answer = verdict(asserted, ref, comparisons)
        else:
            ref, comparisons = check_period(conn, sub.ticker, sub.metric, period)
        entity = [c for c in comparisons if c.label == "entity"]
        for c in comparisons:
            if c.label in SHOWN_LABELS or (asserted and c.label == "entity"):
                why = c.explanation
                if asserted and c.label == "genuine":
                    why = "the number in the question does not match the filed number"
                report.conflicts.append(Line(f"[{c.label}] {c.b.describe_value()} ({c.b.scope}, {c.b.period}) "
                                             f"vs {c.a.describe_value()}: {why}", c.b.source.cite()))
        if entity and not asserted:
            segments = sorted({c.b.scope for c in entity})
            report.conflicts.append(Line(f"[entity] {len(entity)} segment numbers for {name} {period} "
                                         f"({', '.join(segments)}): parts of the company, not conflicts"))
        consistent = sum(c.label == "consistent" for c in comparisons)
        if consistent and not asserted:
            report.supported.append(Line(f"{name} {period} as first reported ({ref.describe_value()}) is "
                                         f"confirmed by {consistent} other claim(s) (later filings, press "
                                         "releases, tables)"))

        # 5. uncertainty
        if f.restated:
            report.uncertainty.append(Line(f"{name} {period} was restated in a later filing; the latest "
                                           f"value ({f.fact.value}) is used so all numbers share one basis"))
        if any(c.label == "genuine" for c in comparisons) and not asserted:
            report.uncertainty.append(Line(f"{name} {period}: a claim disagrees with no explanation; most "
                                           "likely a text-extraction error (6 of 23 text claims were wrong "
                                           "in the labelled sample), but check the source"))

    # 3. inferences: the calculations of combine(), and the answer built from them
    calculations = [s for s in result.steps                      # restatements / gaps: sections 4-5
                    if not s.startswith("no XBRL number") and "restated in a later filing" not in s]
    report.inferences += [Line(s) for s in calculations]
    if len(segment_values) >= 2:                                # growth of a segment, from claims
        (p0, c0), (p1, c1) = segment_values[0], segment_values[-1]
        growth = (c1.value / c0.value - 1) * 100
        step = f"{plan.segment} revenue {p0} -> {p1}: {c0.describe_value()} -> {c1.describe_value()} ({growth:+.1f}%)"
        report.inferences.append(Line(step))
        report.answer = step + "."
        report.uncertainty.append(Line("segment numbers come from text/table claims, not XBRL; press-release "
                                       "figures are rounded (e.g. to $0.01 billion)"))
    if calculations:
        report.inferences.append(Line(f"answer: {result.answer}"))

    # 5. uncertainty that depends on the whole plan
    periods = sorted({(f.sub.ticker, f.sub.period.label()) for f in result.findings
                      if f.sub.period.quarter is None})
    for (t0, p0), (t1, p1) in zip(periods, periods[1:]):
        note = period_length_note(t0, p0, p1) if t0 == t1 else ""
        if note:
            report.uncertainty.append(Line(f"{t0}: {note}; a change between them is not like-for-like"))
    if result.n_sources < 2 and plan.is_multi_step:
        report.uncertainty.append(Line(f"only {result.n_sources} source(s) contributed"))
    if any(not f.sub.metric for f in result.findings) and len(segment_values) < len(result.findings):
        report.uncertainty.append(Line("text-only steps are answered by retrieved passages, not checked numbers"))
    if any("%" in s for s in calculations):
        report.uncertainty.append(Line("percentages are computed from exact XBRL values and rounded to 0.1"))
    report.uncertainty += [Line(f"assumption of the plan: {n}") for n in plan.notes]
    return report


if __name__ == "__main__":
    import sys

    questions = sys.argv[1:] or [
        "Did Apple's R&D spending grow faster than its revenue from fiscal 2022 to fiscal 2023?",
        "Was Microsoft's revenue $105.4 billion in fiscal 2024?",
    ]
    r = Retriever()
    try:
        for q in questions:
            print("\n" + investigate(q, r).to_text())
    finally:
        r.close()

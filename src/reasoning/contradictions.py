"""Contradiction checks: is a disagreement between two claims real, or is it explained?

Two numbers for "the same thing" often differ for a good reason. Before calling a pair a GENUINE
contradiction, the checks below look for such a reason, IN THIS ORDER (master prompt, Section E):

  1. period       different reporting period (FY2023 vs FY2024, quarter vs year, 53 vs 52 weeks)
  2. entity       a segment vs the whole company ("Intelligent Cloud" vs Microsoft)
  3. scope        GAAP vs non-GAAP, a forecast ("outlook") vs a reported number
  4. terminology  different words for the same line item ("net sales" = "revenue"): handled by the
                  terminology map BEFORE comparing, so both claims are already "revenue"; the
                  check only reports it
  5. units        $383.3 billion vs $383,285 million: equal within the rounding of the shorter one
  6. restatement  a later filing reports a different value for the same period (stock split,
                  segment recast)
Only if none applies: GENUINE contradiction. With our data that usually means one of the two
claims was extracted wrongly (claims_sample.csv: 6 of 23 text claims were wrong), so the label
says to check the sources, not that a filing is wrong.

The first check that applies explains the pair. The order matters: an 8-K quarter number and a
10-K year number are a period difference, even if one of them is also non-GAAP.

Text claims without a number are compared with NLI (nli.py), see text_compare().
"""
from __future__ import annotations

from dataclasses import dataclass

from src.reasoning.claims import Claim, claims_from_facts, claims_from_tables, claims_from_text, label_to_period
import re

from src.retrieval.temporal import DATE, Period, date_range
from src.utils.config import load_config

cfg = load_config()
C = cfg["contradictions"]
NOT_ENTITY = {"consolidated", "GAAP", "non-GAAP", "outlook"}       # scopes that are not a segment
METRIC_WORDS = cfg["terminology"]

LABELS = ["consistent", "period", "entity", "scope", "units", "restatement", "genuine"]
DATE_RE = re.compile(DATE)                                        # "October 13, 2023"


@dataclass
class Comparison:
    a: Claim
    b: Claim
    label: str              # one of LABELS
    explanation: str


# ----------------------------------------------------------------------------- helpers

def same_value(a: Claim, b: Claim) -> tuple[bool, bool]:
    """(equal, only_after_rounding). Equal if the difference is within half the precision of the
    more rounded number: $383.3 billion stands for 383.25 to 383.35 billion. No percentage
    tolerance here: two exact filed numbers that differ by 0.4% (a segment recast) are NOT equal.
    (The verifier in Phase 8 compares an answer's rounded number with a source: it uses
    verification.numeric_rel_tolerance.)"""
    if a.unit != b.unit:
        return False, False
    diff = abs(a.value - b.value)
    if diff == 0:
        return True, False
    if diff <= max(a.precision, b.precision) / 2 + 1e-9:
        return True, True
    return False, False


def segment(c: Claim) -> str:
    """The segment part of a claim's scope ("Intelligent Cloud, non-GAAP" -> "Intelligent Cloud")."""
    parts = [p for p in c.scope.split(", ") if p not in NOT_ENTITY]
    return parts[0] if parts else ""


def gaap(c: Claim) -> str:
    if "non-GAAP" in c.scope:
        return "non-GAAP"
    if "outlook" in c.scope:
        return "outlook"
    return "GAAP"            # reported numbers are GAAP unless the filing says otherwise


def official(c: Claim) -> bool:
    """XBRL facts and 10-K table rows: numbers exactly as the company filed them."""
    return c.source.kind == "xbrl" or "(table)" in c.source.ref


def period_days(ticker: str, label: str) -> int | None:
    p = label_to_period(label)
    if p is None:
        return None
    start, end = date_range(ticker, p)
    return (end - start).days + 1


def period_length_note(ticker: str, label_a: str, label_b: str) -> str:
    """'FY2023 has 371 days, FY2022 364' if two periods differ in length (53- vs 52-week years)."""
    da, db = period_days(ticker, label_a), period_days(ticker, label_b)
    if da and db and abs(da - db) >= C["period_length_days"]:
        return f"{label_a} has {da} days and {label_b} {db} days ({round(da / 7)} vs {round(db / 7)} weeks)"
    return ""


def terminology_note(c: Claim) -> str:
    """Which word the source used for the metric, if it is not the metric's plain name."""
    text = c.source.text.lower()
    for word in sorted(METRIC_WORDS.get(c.metric, []), key=len, reverse=True):
        if word in text and word != c.metric.replace("_", " "):
            return f"the source says '{word}', which is the same line item as {c.metric.replace('_', ' ')}"
    return ""


# ----------------------------------------------------------------------------- the checks, in order

def compare(a: Claim, b: Claim) -> Comparison:
    """Explain the relation between two claims about the same company and metric. The checks run
    in the fixed order; the first one that applies is the label. A period/entity/scope difference
    is reported even if the values happen to be equal: then the two numbers are not about the
    same thing, so they neither confirm nor contradict each other."""
    # 1. period
    if a.period != b.period:
        note = period_length_note(a.entity, a.period, b.period)
        return Comparison(a, b, "period", f"different periods: {a.period or '?'} vs {b.period or '?'}"
                          + (f"; {note}" if note else ""))
    # 2. entity
    if segment(a) != segment(b):
        return Comparison(a, b, "entity", f"different entity: {segment(a) or 'whole company'} vs "
                                          f"{segment(b) or 'whole company'}")
    # 3. scope
    if gaap(a) != gaap(b):
        return Comparison(a, b, "scope", f"different scope: {gaap(a)} vs {gaap(b)}")
    # 4. terminology: already normalised (both claims carry the same canonical metric); a note only
    term = terminology_note(b) or terminology_note(a)
    # 5. units: a different unit is a different measure (USD vs USD per share)
    if a.unit != b.unit:
        return Comparison(a, b, "units", f"different units: {a.unit} vs {b.unit}")
    equal, rounded = same_value(a, b)
    if equal:
        reason = "same value" + (" after rounding (the shorter number is rounded)" if rounded else "")
        return Comparison(a, b, "consistent", reason + (f"; {term}" if term else ""))
    # 6. restatement: two official numbers for the same period from different filings
    if official(a) and official(b) and a.source.date != b.source.date:
        first, later = sorted((a, b), key=lambda c: c.source.date)
        return Comparison(a, b, "restatement",
                          f"restated: {first.describe_value()} in the filing of {first.source.date}, "
                          f"{later.describe_value()} in the later filing of {later.source.date}")
    # 7. nothing explains it
    return Comparison(a, b, "genuine", "no period, entity, scope, unit or restatement difference explains it: "
                                       "check both sources (an extraction error is the most common cause)")

# ----------------------------------------------------------------------------- investigations

def all_claims(conn, ticker: str, metric: str) -> list[Claim]:
    """Every claim about (ticker, metric) in the corpus: text and table claims for all periods,
    plus the XBRL facts for every fiscal year and quarter of the corpus years."""
    periods = [Period(fy, q) for fy in cfg["fiscal_years"] for q in (None, 1, 2, 3, 4)]
    xbrl = [c for p in periods for c in claims_from_facts(conn, ticker, metric, p)]
    return xbrl + claims_from_text(conn, ticker, metric) + claims_from_tables(conn, ticker, metric)


def reference(claims: list[Claim], period: str) -> Claim | None:
    """The number to compare against: the first XBRL filing for the period (as originally
    reported, consolidated, GAAP)."""
    xbrl = [c for c in claims if c.source.kind == "xbrl" and c.period == period]
    return min(xbrl, key=lambda c: c.source.date) if xbrl else None


def check_period(conn, ticker: str, metric: str, period: str) -> tuple[Claim | None, list[Comparison]]:
    """Compare every claim for (ticker, metric, period) with the reference number."""
    claims = all_claims(conn, ticker, metric)
    ref = reference(claims, period)
    if ref is None:
        return None, []
    others = [c for c in claims if c.period == period and c is not ref]
    comparisons = [compare(ref, c) for c in others]
    # segment numbers are not compared with the consolidated reference only: the first official
    # number of each segment is compared with that segment's later official numbers (recasts)
    by_segment: dict[str, list[Claim]] = {}
    for c in others:
        if official(c) and segment(c):
            by_segment.setdefault(segment(c), []).append(c)
    for group in by_segment.values():
        group.sort(key=lambda c: c.source.date)
        comparisons += [compare(group[0], c) for c in group[1:]]
    return ref, comparisons


def check_assertion(conn, asserted: Claim) -> tuple[Claim | None, list[Comparison]]:
    """Is a stated number (e.g. from a question: 'Was Microsoft's revenue $105.4 billion in fiscal
    2024?') right? Returns the reference for the stated period and every claim in the corpus that
    has the stated VALUE, each explained: they show what the number really is."""
    claims = all_claims(conn, asserted.entity, asserted.metric)
    ref = reference(claims, asserted.period)
    same_number = [c for c in claims if same_value(asserted, c)[0]]
    comparisons = [compare(asserted, c) for c in same_number]
    if ref is not None:
        comparisons.insert(0, compare(asserted, ref))
    return ref, comparisons


@dataclass
class TextComparison:
    a: str
    b: str
    label: str              # consistent / period / genuine
    p_contradiction: float
    explanation: str


def text_compare(nli, a: str, b: str) -> TextComparison:
    """Two sentences without a structured number (e.g. two statements about an acquisition).

    NLI decides whether they conflict, both ways round (a small model is not symmetric; the larger
    probability counts). But NLI only sees the words: "valued at $68.7 billion" (January 2022) and
    "purchase price of $75.4 billion" (October 2023) look contradictory to it. So the PERIOD check
    still comes first: sentences that name different dates describe different moments."""
    forward, backward = nli.predict([(a, b), (b, a)])
    p = max(forward.probs["contradiction"], backward.probs["contradiction"])
    if p <= C["nli_contradiction_threshold"]:
        return TextComparison(a, b, "consistent", p, f"NLI: no contradiction (p = {p:.2f})")
    dates_a, dates_b = set(DATE_RE.findall(a)), set(DATE_RE.findall(b))
    if dates_a and dates_b and not dates_a & dates_b:
        shown = lambda ds: ", ".join(" ".join(d) for d in sorted(ds))
        return TextComparison(a, b, "period", p,
                              f"NLI sees a contradiction (p = {p:.2f}), but the sentences describe different "
                              f"dates ({shown(dates_a)} vs {shown(dates_b)}): not the same moment")
    return TextComparison(a, b, "genuine", p, f"NLI: contradiction (p = {p:.2f}) and no date difference")
"""Self-verification of a generated answer (master prompt, Section F).

The answer is NOT checked by asking the LLM whether it is right. Instead:

1. Split the answer into atomic claims (one sentence = one claim), each with the evidence numbers
   it cites ([2], [3]).
2. Check every claim:
   - citation  it cites at least one evidence item, every cited number exists, and every cited
               passage still exists in the database (the chunk is read again)
   - numeric   every number in the claim matches a number in the cited evidence (or an XBRL fact),
               within verification.numeric_rel_tolerance ($383.3 billion = 383,285 million)
   - NLI       the cited evidence entails the claim (P(entailment) >= threshold); a high
               P(contradiction) marks the claim as contradicted
   A claim without a citation is checked against ALL evidence: if that supports it, it is
   "supported, uncited" and the verifier names the evidence it found.
3. Coverage: every sub-question of the plan is answered (its number, or a calculation built on it,
   appears in the answer).
4. Decision: accept (all claims supported, everything covered) / retry with more or other evidence
   (at most verification.max_retries) / abstain ("insufficient evidence").
"""
from __future__ import annotations

import re
from contextlib import nullcontext
from dataclasses import dataclass, field

from src.llm.generate import INSUFFICIENT, Evidence, GeneratedAnswer, generate
from src.llm.providers import LLMProvider
from src.nlu.nli import NLI, COMPANY_NAMES, period_words, with_context
from src.reasoning.decompose import find_segment
from src.reasoning.facts import find_metrics, lookup
from src.reasoning.multistep import METRIC_NAMES, money
from src.retrieval.router import find_companies
from src.retrieval.temporal import parse as parse_periods
from src.retrieval.search import Retriever
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
V = cfg["verification"]

CITATION_RE = re.compile(r"\[(\d+)\]")
# names used to see which companies a sentence is about (for the contradiction rule)
COMPANY_WORDS = {"AAPL": ("apple",), "MSFT": ("microsoft",), "NVDA": ("nvidia",)}
# a number with an optional sign, dollar sign and unit. Not part of a word (Q1, 10-K, FY2023).
# Digits are "1,234,567" (commas only between groups of three, so "52, so" gives 52) or "1234";
# a unit letter may follow directly ("$24,512M", "$9.1B", "$9.1bn").
NUMBER_RE = re.compile(r"(?<![\w.])([-−+])?\$?\s?(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(M|B|bn)?(?![\w-])\s*"
                       r"(%|percent|pp|percentage points?|billion|million|thousand)?", re.I)
SCALE = {"billion": 1e9, "million": 1e6, "thousand": 1e3}
SHORT_UNITS = {"m": "million", "b": "billion", "bn": "billion"}
YEAR_RE = re.compile(r"(19|20)\d\d")
SPAN_RE = re.compile(r"\b(?:six|nine|twelve) months\b|\bfirst (?:two|three) quarters\b|\bfirst half\b", re.I)
MONTH_BEFORE_RE = re.compile(r"(?:January|February|March|April|May|June|July|August|September|October|"
                             r"November|December)\s*$")
SENTENCE_RE = re.compile(r"(?<=[.!?\]])\s+(?=[A-Z\"(])|\n+")
BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+\.)\s+")


# ----------------------------------------------------------------------------- data

@dataclass
class Number:
    text: str
    value: float          # scaled: "$383.3 billion" -> 383.3e9
    digits: float         # as written: 383.3 (tables write "$26,251" and mean millions)
    percent: bool
    line: str = ""        # evidence only: the line (table row) the number is on


@dataclass
class ClaimCheck:
    text: str                               # the sentence without its citations
    cited: list[int]
    citation_ok: bool = False
    numbers: list[str] = field(default_factory=list)
    unmatched_numbers: list[str] = field(default_factory=list)
    entailment: float = 0.0
    contradiction: float = 0.0
    best_evidence: int | None = None        # the evidence item that entails it most
    status: str = ""                        # supported / supported_uncited / unsupported / contradicted
    reasons: list[str] = field(default_factory=list)

    @property
    def supported(self) -> bool:
        return self.status in ("supported", "supported_uncited")


@dataclass
class Verification:
    answer: GeneratedAnswer
    claims: list[ClaimCheck]
    covered: list[str]
    not_covered: list[str]
    abstained_by_model: bool = False

    @property
    def supported_share(self) -> float:
        return sum(c.supported for c in self.claims) / len(self.claims) if self.claims else 0.0

    @property
    def coverage(self) -> float:
        total = len(self.covered) + len(self.not_covered)
        return len(self.covered) / total if total else 1.0

    @property
    def passed(self) -> bool:
        return bool(self.claims) and self.supported_share == 1.0 and not self.not_covered


@dataclass
class FinalAnswer:
    query: str
    decision: str                           # accept / partial / abstain
    text: str                               # what the user sees
    attempts: list[Verification]
    chosen: Verification | None

    @property
    def retries(self) -> int:
        return len(self.attempts) - 1


# ----------------------------------------------------------------------------- 1. claims

def split_claims(text: str) -> list[tuple[str, list[int]]]:
    """Sentences with their citations. A sentence without its own citation inherits none."""
    out = []
    for piece in SENTENCE_RE.split(text):
        piece = BULLET_RE.sub("", piece.strip())
        cited = [int(n) for n in CITATION_RE.findall(piece)]
        bare = CITATION_RE.sub("", piece).strip(" .")
        # lead-ins state nothing: "To determine X, we need ...", "Comparing these figures:"
        if bare.endswith(":") or bare.lower().startswith(tuple(V["lead_in_starts"])):
            continue
        if len(bare.split()) >= V["min_claim_words"]:
            out.append((bare, cited))
    return out


def numbers_in(text: str) -> list[Number]:
    """Numbers that a claim states. Years and citation numbers are not claims about values."""
    found = []
    for m in NUMBER_RE.finditer(CITATION_RE.sub(" ", text)):
        sign, digits = m.group(1), m.group(2).replace(",", "")
        unit = SHORT_UNITS.get((m.group(3) or "").lower()) or (m.group(4) or "").lower()
        if not unit and "$" not in m.group(0) and YEAR_RE.fullmatch(digits):
            continue
        if not unit and MONTH_BEFORE_RE.search(text[:m.start()]):   # the day of a date: "December 31"
            continue
        number = float(digits)
        if sign in ("-", "−"):
            number = -number
        percent = unit in ("%", "percent", "pp") or unit.startswith("percentage")
        found.append(Number(m.group(0).strip(), number * SCALE.get(unit, 1), number, percent))
    return found


# ----------------------------------------------------------------------------- 2. checks

def close(a: float, b: float) -> bool:
    return abs(a - b) <= V["numeric_rel_tolerance"] * max(abs(a), abs(b)) + 1e-9


def row_words(text: str) -> set[str]:
    """Content words of a claim or an evidence line, for the row check (no numbers, no company
    names, no generic words such as "total" or "fiscal" from verification.row_check_ignore)."""
    words = {w for w in re.findall(r"[a-z]{3,}", text.lower())}
    return words - STOP - set(V["row_check_ignore"])


def number_matches(n: Number, pool: list[Number], claim_words: set[str] | None = None) -> bool:
    """A claim number matches if the evidence has the same kind of number with the same value,
    either scaled ($383.3 billion = 383,285 million) or as written ($26,251 in a table "in
    millions" = $26,251 million). Signs are ignored: "decreased 2.8%" vs "-2.8%".
    Row check: a number from a passage only counts if its LINE shares a content word with the
    claim. "Cash and cash equivalents | $7,280" does not support "operating expenses were $7,280
    million" (a real miss on dev question d-m01 before this check)."""
    for e in pool:
        if n.percent != e.percent:
            continue
        if e.line and claim_words is not None and not (claim_words & row_words(e.line)):
            continue
        if close(abs(n.value), abs(e.value)) or close(abs(n.digits), abs(e.digits)):
            return True
    return False


def evidence_numbers(item: Evidence, conn=None) -> list[Number]:
    """Numbers of one evidence item. Passages are read again from the database line by line, so
    each number keeps its line (table row) for the row check."""
    if item.kind == "passage" and conn is not None and item.chunk_id is not None:
        row = conn.execute("SELECT text FROM chunks WHERE chunk_id = ?", (item.chunk_id,)).fetchone()
        if row:
            pool = []
            for line in row["text"].splitlines():
                for n in numbers_in(line):
                    n.line = line
                    pool.append(n)
            return pool
    pool = numbers_in(item.text)
    if item.fact:                                        # the exact XBRL value as well
        pool.append(Number(item.fact.value, item.fact.raw_value, item.fact.raw_value, False))
    return pool


def premises(item: Evidence, conn) -> list[str]:
    """What NLI reads for one evidence item: plain sentences, short enough for the model.
    - xbrl: the number written as a sentence ("Apple Inc. reported revenue of 383,285 million USD
      ($383.3 billion) for fiscal 2023.")
    - calculation: the step, with arrows as words
    - passage: every sentence of the chunk, with the source in front (with_context, Phase 6)"""
    if item.kind == "xbrl" and item.fact:
        f = item.fact
        words = METRIC_NAMES.get(f.metric, f.metric.replace("_", " "))
        extra = f" (${f.raw_value / 1e9:,.1f} billion)" if f.unit == "USD" and abs(f.raw_value) >= 1e9 else ""
        return [f"{COMPANY_NAMES[f.ticker]} reported {words} of {money(f.raw_value, f.unit)}{extra} "
                f"for {period_words(f.period)}."]
    if item.kind == "calculation":
        return [calculation_words(item.text)]
    row = conn.execute("SELECT text, ticker, form, fiscal_period FROM chunk_view WHERE chunk_id = ?",
                       (item.chunk_id,)).fetchone()
    if row is None:
        return []
    sentences = [s for s in SENTENCE_RE.split(" ".join(row["text"].split())) if len(s.split()) >= 4]
    return [with_context(s, row["ticker"], row["form"], row["fiscal_period"]) for s in sentences]


WORD_RE = re.compile(r"[a-z0-9.]+")
STOP = {"the", "and", "for", "was", "were", "its", "of", "in", "to", "a", "by", "from", "with", "that", "is"}
_NLI_CACHE: dict[tuple[str, str], object] = {}


def overlap(premise: str, claim: str) -> int:
    """How many content words (and numbers) a premise shares with the claim."""
    words = lambda s: {w.strip(".") for w in WORD_RE.findall(s.lower().replace(",", ""))} - STOP
    return len(words(premise) & words(claim))


def cached_predict(nli: NLI, pairs: list[tuple[str, str]]):
    """NLI with a cache: retries and the coverage step ask about the same pairs again."""
    todo = [p for p in dict.fromkeys(pairs) if p not in _NLI_CACHE]
    if todo:
        for pair, result in zip(todo, nli.predict(todo)):
            _NLI_CACHE[pair] = result
    return [_NLI_CACHE[p] for p in pairs]


RANKED_RE = re.compile(r"^(?:change )?ranked: (.+)$")
SIGNED_PCT_RE = re.compile(r"([+-])(\d+(?:\.\d+)?)%")


def calculation_words(text: str) -> str:
    """Calculation steps in words NLI understands (tested on dev: "ranked: A x, B y" is neutral
    to "A had the larger x"; "A (x) is higher than B (y)" entails it).
      "A -> B"                    -> "A to B"
      "+14.0%" / "-2.8%"          -> "an increase of 14.0%" / "a decrease of 2.8%"
      "ranked: A 72.7%, B 46.2%"  -> "A (72.7%) is higher than B (46.2%)." """
    ranked = RANKED_RE.match(text)
    if ranked:
        parts = [p.strip() for p in ranked.group(1).split(", ")]
        if text.startswith("change"):        # "A +14.0%" -> "A grew more (+14.0%) than B (-2.8%)"
            parts = [p.rsplit(" ", 1) for p in parts]
            text = " ".join(f"{a[0]} grew more ({a[1]}) than {b[0]} ({b[1]})." for a, b in zip(parts, parts[1:]))
        else:
            text = " ".join(f"{a} is higher than {b}." for a, b in zip(parts, parts[1:]))
    text = text.replace(" -> ", " to ").replace("->", "to")
    return SIGNED_PCT_RE.sub(lambda m: ("an increase of " if m.group(1) == "+" else "a decrease of ")
                             + m.group(2) + "%", text)


def companies_in(text: str) -> set[str]:
    low = text.lower()
    return {t for t, words in COMPANY_WORDS.items() if any(w in low for w in words)}


def chunk_exists(conn, chunk_id: int | None) -> bool:
    return chunk_id is None or conn.execute("SELECT 1 FROM chunks WHERE chunk_id = ?",
                                            (chunk_id,)).fetchone() is not None


def xbrl_conflict(text: str, conn) -> str:
    """The numeric check against the XBRL facts. If the claim names exactly one company, one
    metric and one fiscal period, the claim's amount must equal that fact (in any filing, so a
    restated value also counts). Returns the reason if it does not, else "".
    Why: a table row holds the numbers of several years ("Total net sales | 383,285 | 394,328"),
    so finding the number in the evidence does not show that it belongs to the stated year."""
    companies, metrics = find_companies(text), find_metrics(text)
    if len(companies) != 1 or len(metrics) != 1:
        return ""
    # not comparable with one company-wide fact: a segment ("Gaming revenue") or a span of several
    # quarters ("six months ended March 30, 2024"), which the period parser reads as a whole year
    if find_segment(text) or SPAN_RE.search(text):
        return ""
    try:
        periods = [p for p in parse_periods(text, companies).periods if not p.calendar]
    except ValueError:                      # an impossible date ("March 34"): no period to check
        return ""
    amounts = [n for n in numbers_in(text) if not n.percent]
    if len(periods) != 1 or not amounts:
        return ""
    facts = lookup(conn, companies, metrics, periods)
    if not facts:
        return ""
    pool = [Number(f.value, f.raw_value, f.raw_value, False) for f in facts]
    if any(number_matches(n, pool) for n in amounts):
        return ""
    filed = " / ".join(dict.fromkeys(f.value for f in facts))
    return f"XBRL: {companies[0]} {metrics[0]} {periods[0].label()} is {filed}, not {amounts[0].text}"


def check_claim(text: str, cited: list[int], evidence: list[Evidence], nli: NLI, conn) -> ClaimCheck:
    """Check one claim against the evidence list of an answer (or, in the verifier test set, the
    gold evidence of a question)."""
    c = ClaimCheck(text, cited)
    items = {e.id: e for e in evidence}

    # citation check
    missing = [n for n in cited if n not in items]
    gone = [n for n in cited if n in items and not chunk_exists(conn, items[n].chunk_id)]
    c.citation_ok = bool(cited) and not missing and not gone
    if not cited:
        c.reasons.append("no citation: checked against all evidence")
    if missing:
        c.reasons.append(f"cites evidence that does not exist: {missing}")
    if gone:
        c.reasons.append(f"cited chunk no longer in the database: {gone}")
    pool_items = [items[n] for n in cited if n in items] if c.citation_ok else list(items.values())

    # numeric check: against the cited items plus every XBRL fact
    numbers = numbers_in(text)
    c.numbers = [n.text for n in numbers]
    pool = [n for e in pool_items for n in evidence_numbers(e, conn)]
    pool += [n for e in items.values() if e.kind == "xbrl" for n in evidence_numbers(e)]
    claim_words = row_words(text)
    c.unmatched_numbers = [n.text for n in numbers if not number_matches(n, pool, claim_words)]
    if c.unmatched_numbers:
        c.reasons.append(f"numbers not found in the evidence: {c.unmatched_numbers}")
    conflict = xbrl_conflict(text, conn)
    if conflict:
        c.unmatched_numbers.append(conflict)
        c.reasons.append(conflict)

    # NLI check: the best-entailing premise among the cited items (and all calculations together).
    # Only the premises that share the most words/numbers with the claim are given to NLI (speed:
    # NLI on every sentence of every passage took minutes per answer on the CPU).
    candidates = [(overlap(p, text), p, e.id) for e in pool_items for p in premises(e, conn)]
    candidates.sort(key=lambda x: x[0], reverse=True)
    pairs = [(p, text) for _, p, _ in candidates[:V["nli_max_premises"]]]
    owners = [eid for _, _, eid in candidates[:V["nli_max_premises"]]]
    calcs = [e for e in pool_items if e.kind in ("calculation", "xbrl")]
    if len(calcs) > 1:                       # facts that only support the claim together
        pairs.append((" ".join(premises(e, conn)[0] for e in calcs), text))
        owners.append(calcs[0].id)
    if pairs:
        results = cached_predict(nli, pairs)
        best = max(range(len(results)), key=lambda i: results[i].entailment)
        c.entailment = results[best].entailment
        c.best_evidence = owners[best]
        # a contradiction only counts from a premise about the same companies: "Microsoft reported
        # $88,523 million" is not evidence against "Apple had the larger operating income"
        claim_companies = companies_in(text)
        c.contradiction = max((r.probs["contradiction"] for (p, _), r in zip(pairs, results)
                               if companies_in(p) <= claim_companies), default=0.0)

    # verdict
    entailed = c.entailment >= V["nli_entail_threshold"]
    if c.contradiction >= V["nli_contradiction_threshold"] and not entailed:
        c.status = "contradicted"
        c.reasons.append(f"evidence contradicts it (P = {c.contradiction:.2f})")
    elif entailed and not c.unmatched_numbers and not missing and not gone:
        c.status = "supported" if c.citation_ok else "supported_uncited"
    else:
        c.status = "unsupported"
        if not entailed:
            c.reasons.append(f"not entailed by the evidence (P = {c.entailment:.2f})")
    return c


# ----------------------------------------------------------------------------- 3. coverage

def coverage(answer: GeneratedAnswer, claims: list[ClaimCheck]) -> tuple[list[str], list[str]]:
    """A sub-question with an XBRL number is covered if the answer states that number, or a
    calculation that uses it and whose result the answer states. Text-only sub-questions are
    covered if a supported claim cites one of their passages."""
    stated = [n for c in claims for n in numbers_in(c.text)]
    calcs = [e for e in answer.evidence if e.kind == "calculation"]
    supported_cites = {n for c in claims if c.supported for n in (c.cited or [c.best_evidence])}
    passage_by_chunk = {e.chunk_id: e.id for e in answer.evidence if e.kind == "passage"}
    covered, not_covered = [], []
    for f in answer.result.findings:
        name = f.sub.text
        if f.fact:
            own = Number("", f.fact.raw_value, f.fact.raw_value, False)
            used_in = [e for e in calcs if money(f.fact.raw_value, f.fact.unit) in e.text]
            results = [n for e in used_in for n in numbers_in(e.text) if n.percent]
            ok = any(number_matches(n, [own]) for n in stated) or \
                any(number_matches(n, results) for n in stated if n.percent)
        else:
            ok = any(passage_by_chunk.get(h.chunk_id) in supported_cites for h in f.hits)
        (covered if ok else not_covered).append(name)
    return covered, not_covered


def verify(answer: GeneratedAnswer, nli: NLI, conn) -> Verification:
    if answer.text.strip().upper().startswith(INSUFFICIENT):
        return Verification(answer, [], [], [f.sub.text for f in answer.result.findings], abstained_by_model=True)
    claims = [check_claim(text, cited, answer.evidence, nli, conn) for text, cited in split_claims(answer.text)]
    covered, not_covered = coverage(answer, claims)
    return Verification(answer, claims, covered, not_covered)


# ----------------------------------------------------------------------------- 4. decision

def shown_text(v: Verification) -> str:
    """Only the supported claims, each with a citation (the verifier's own if the model gave none)."""
    parts = []
    for c in v.claims:
        if c.supported:
            cite = "".join(f"[{n}]" for n in (c.cited or [c.best_evidence]))
            parts.append(f"{c.text}. {cite}")
    return " ".join(parts)


def answer_verified(query: str, retriever: Retriever, nli: NLI,
                    provider: LLMProvider | None | str = "config", strategy: str = "router",
                    decompose: bool = True, stopwatch=None) -> FinalAnswer:
    """Generate, verify, and retry with more / other evidence until the answer passes.
    `strategy` other than "router" (ablation "router off") is used for every attempt, retries too;
    `decompose=False` is the ablation "decomposition off". `stopwatch` times the stages (Phase 9)."""
    def attempt(**kwargs) -> Verification:
        answer = generate(query, retriever, provider, decompose=decompose, stopwatch=stopwatch, **kwargs)
        with stopwatch.stage("verify") if stopwatch else nullcontext():
            return verify(answer, nli, retriever.conn)

    attempts = [attempt(strategy=strategy)]
    for retry in V["retries"][:V["max_retries"]]:
        if attempts[-1].passed:
            break
        retry_strategy = retry["strategy"] if strategy == "router" else strategy
        log.info("verification failed (supported %.2f, coverage %.2f): retry with k=%s, %s",
                 attempts[-1].supported_share, attempts[-1].coverage, retry["k"], retry_strategy)
        attempts.append(attempt(k=retry["k"], strategy=retry_strategy))
    best = max(attempts, key=lambda v: (v.passed, v.supported_share, v.coverage))
    if best.passed:
        return FinalAnswer(query, "accept", shown_text(best), attempts, best)
    if best.claims and best.supported_share >= V["min_supported_share"]:
        return FinalAnswer(query, "partial", shown_text(best), attempts, best)
    return FinalAnswer(query, "abstain", "Insufficient evidence: the answer could not be verified against the "
                                         "sources.", attempts, best)


if __name__ == "__main__":
    import sys

    questions = sys.argv[1:] or ["What was Microsoft's net income in fiscal 2023?"]
    nli_model, r = NLI(), Retriever()
    try:
        for q in questions:
            final = answer_verified(q, r, nli_model)
            print(f"\n=== {q}\n  decision: {final.decision} after {final.retries} retries")
            for i, v in enumerate(final.attempts):
                print(f"  --- attempt {i + 1}: supported {v.supported_share:.2f}, coverage {v.coverage:.2f}"
                      f"{' (model said INSUFFICIENT)' if v.abstained_by_model else ''}")
                print("      answer: " + " ".join(v.answer.text.split())[:300])
                for c in v.claims:
                    print(f"      [{c.status}] {c.text[:90]} | cites {c.cited} | entail {c.entailment:.2f}"
                          + (f" | {'; '.join(c.reasons)}" if c.reasons else ""))
                if v.not_covered:
                    print(f"      not covered: {v.not_covered}")
            print(f"  SHOWN: {final.text}")
    finally:
        r.close()

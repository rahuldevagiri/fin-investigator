"""Structured claims: (entity, metric, period, value, unit, scope, source).

A claim is one statement of one number, wherever it comes from:
- XBRL facts: every filing that reports the number is a separate claim, so a restatement shows up
  as two claims with different values from different filings (accession, filed date).
- Text: the reports_metric / reports_change relations extracted in Phase 2 (src/ingest/extract.py)
  from sentences such as "For fiscal 2022, revenue was a record $26.91 billion". They already
  carry the metric, the $ amount, a scope ("Data Center", "non-GAAP") and their chunk.

The contradiction checks (contradictions.py) compare claims about the same entity and metric, so
every claim has to say exactly WHICH period, scope and unit it means:
- period: from the sentence ("fiscal 2022", "fourth quarter") or, if the sentence names none, from
  the document (an 8-K for Q4 FY2024 reports the quarter unless the sentence says "year").
- scope: "consolidated" unless a segment or GAAP / non-GAAP qualifier is given; sentences about
  the future ("outlook", "expected to be") get scope "outlook": a forecast is not a reported number.
- precision: the place value of the last written digit ($64.7 billion -> 0.1 billion). A rounded
  number only disagrees with an exact one if the difference is larger than its precision.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from src.retrieval.temporal import Period, date_range, parse
from src.utils.config import load_config

cfg = load_config()
COMPANY_TICKERS = {c["name"]: c["ticker"] for c in cfg["companies"]}
MONEY_RE = re.compile(r"\$?([\d,]+(?:\.(\d+))?)\s*(billion|million|thousand)?", re.IGNORECASE)
SCALE = {"billion": 1e9, "million": 1e6, "thousand": 1e3, None: 1.0}
# An amount right after these words is an EFFECT on the metric, not the metric itself:
# "an increase in operating income of $135 million", "inventory provisions which were $125 million",
# "amortization expense ... $585 million", "revenue recognized ... included in deferred revenue".
# Found in the claims sample (results/claims_sample.csv) and the contradiction scan: all 16 pairs
# labelled "genuine" were such effects. Such claims are kept with kind "effect", never as a level.
EFFECT_WORDS = {"effect", "benefit", "impact", "impacted", "provision", "provisions", "amortization",
                "deferred", "increase", "decrease", "charge", "charges"}
EFFECT_WINDOW_WORDS = 12
OUTLOOK_RE = re.compile(r"\boutlook\b|\bexpected to be\b|\bis expected\b|\bwe expect\b", re.IGNORECASE)
QUARTER_WORDS_RE = re.compile(r"\bquarter\b|\bquarterly\b|\bthree months\b", re.IGNORECASE)
YEAR_WORDS_RE = re.compile(r"\b(fiscal year|fiscal-year|full year|full-year|fiscal 20\d\d|annual)\b", re.IGNORECASE)
PERIOD_LABEL_RE = re.compile(r"(?:Q([1-4]) )?FY(\d{4})")
# Scope words from Phase 2 that are headings or noise, not a part of the company
NOT_A_SCOPE = {"company's", "business highlights", "highlights", "summary", "annual", "segment"}
# "Revenue in Intelligent Cloud was ..." (segment AFTER the metric word)
SEGMENT_AFTER_RE = re.compile(r"\b(?i:revenue|revenues|net sales)\s+in\s+([A-Z][\w&]*(?:\s+(?:and\s+)?[A-Z][\w&]*)*)")
# "Microsoft Cloud quarterly revenue", "Data Center revenue" (segment BEFORE the metric word)
SEGMENT_BEFORE_RE = re.compile(r"\b((?:[A-Z][\w&]*\s+){1,3})(?:quarterly\s+|annual\s+)?(?:revenue|revenues|net sales)\b")


@dataclass
class Source:
    kind: str               # "xbrl" or "text"
    ticker: str
    form: str
    fiscal_period: str      # the document's period (an FY2024 10-K also reports FY2023 numbers)
    date: str               # filed (XBRL) or filing date of the document (text)
    ref: str                # accession (XBRL) or "chunk <id>" (text)
    text: str = ""          # the sentence (text claims)

    def cite(self) -> str:
        return f"{self.ticker} {self.form} {self.fiscal_period}, {self.date}, {self.ref}"


@dataclass
class Claim:
    entity: str             # ticker
    metric: str             # canonical metric name (xbrl.key_metrics)
    period: str             # "FY2023", "Q4 FY2024"; "" if unknown
    value: float            # in the base unit: USD, USD per share
    unit: str               # "USD" or "USD/shares"
    scope: str              # "consolidated", a segment name, "GAAP", "non-GAAP", "outlook", ...
    kind: str               # "level" (the amount), "change" (an increase / decrease) or "effect"
                            # (an amount that affected the metric: provision, amortization, ...)
    precision: float        # place value of the last written digit (0 for exact XBRL values)
    source: Source
    period_note: str = ""   # how the period was decided

    def describe_value(self) -> str:
        """$245,122.0 million / $11.93 (per share)."""
        if self.unit == "USD" and abs(self.value) >= 1e6:
            return f"${self.value / 1e6:,.1f} million"
        return f"${self.value:,.2f}"

    def describe(self) -> str:
        shown = self.describe_value()
        return (f"{self.entity} {self.metric} {self.period or '(period?)'} = {shown} "
                f"[{self.kind}, {self.scope}] ({self.source.cite()})")


# ----------------------------------------------------------------------------- helpers

def is_effect(line: str, value_text: str) -> bool:
    """True if one of EFFECT_WORDS is among the EFFECT_WINDOW_WORDS words before the amount."""
    digits = re.search(r"[\d.,]+", value_text)
    position = line.find(digits.group(0)) if digits else -1
    if position < 0:
        return False
    before = re.findall(r"[a-z]+", line[:position].lower())[-EFFECT_WINDOW_WORDS:]
    return bool(EFFECT_WORDS & set(before))


def line_with(sentence: str, value_text: str) -> str:
    """The line of a (multi-line) extracted sentence that contains the amount: scope and period
    words on OTHER lines belong to other numbers (a press release lists several results)."""
    digits = re.search(r"[\d.,]+", value_text)
    for line in sentence.split("\n"):
        if digits and digits.group(0) in line:
            return line
    return sentence


HEADING_RE = re.compile(r"^[A-Z][A-Za-z&]*(?:\s+(?:and\s+)?[A-Z][A-Za-z&]*){0,3}$")    # "Data Center"
# period words on the claim's OWN line ("For the quarter, ...", "Full-year revenue ...")
PERIOD_CUE_RE = re.compile(r"\bfor the quarter\b|\bfor fiscal (?:year )?20\d\d\b|\bfull[- ]year\b|\bfiscal[- ]year\b|"
                           r"\bfourth[- ]quarter\b|\bfor the (?:fiscal )?year\b", re.IGNORECASE)
LOOK_BACK_LINES = cfg["reasoning"]["context_lines"]


def lines_before(conn, chunk_id: int, line: str) -> list[str]:
    """Up to LOOK_BACK_LINES lines before `line` in its chunk, nearest first. A press release puts
    the segment in a heading ("Data Center") and the period in an earlier sentence ("For fiscal
    2024, ..."), so a single extracted sentence can miss both."""
    row = conn.execute("SELECT text FROM chunks WHERE chunk_id=?", (chunk_id,)).fetchone()
    text, key = (row["text"] if row else ""), line.strip()[:60]
    pos = text.find(key) if key else -1
    if pos < 0:
        return []
    before = text[:pos].split("\n")
    # nearest first: the text before the claim on its own line, then the lines above it
    previous = [before[-1]] + list(reversed(before[-1 - LOOK_BACK_LINES:-1]))
    return [x.strip() for x in previous if x.strip()]

_KNOWN: set[str] = set()


def known_segments(conn) -> set[str]:
    """Segment / product names found in Phase 2: has_segment objects and the scopes of metric
    relations ("Data Center", "Intelligent Cloud", "iPhone"), lower case, noise removed. A heading or
    capitalised name only counts as a scope if it is one of these ("Seasonality", "Record" are not)."""
    if not _KNOWN:
        rows = conn.execute("""SELECT object AS name FROM relations WHERE predicate='has_segment'
                               UNION SELECT scope FROM relations
                               WHERE predicate IN ('reports_metric', 'reports_change') AND scope != ''""")
        for r in rows:
            for part in r["name"].split(", "):
                name = part.strip(" .").lower()
                if name and name not in NOT_A_SCOPE and name not in ("gaap", "non-gaap"):
                    _KNOWN.add(name)
    return _KNOWN


def heading_scope(previous: list[str], known: set[str]) -> str:
    """The nearest heading above the claim, if it names a known segment. Only the FIRST heading
    counts: skipping an unknown one would reach the heading of the section before it."""
    for x in previous:
        if HEADING_RE.match(x):
            name = x.lower()
            return x if any(name == k or name.startswith(k + " ") for k in known) else ""
    return ""


def refine_scope(raw_scope: str, line: str, known: set[str]) -> str:
    """Segment and GAAP qualifier of one claim, judged on its own line."""
    segment = ""
    after = SEGMENT_AFTER_RE.search(line)
    before = SEGMENT_BEFORE_RE.search(line)
    if after:
        segment = after.group(1)
    elif before:
        words = [w for w in before.group(1).split() if w.lower() not in ("total", "net", "the")]
        segment = " ".join(words)
    if segment.lower() not in known:                    # "Record quarterly revenue": not a segment
        segment = ""
    if not segment:                                      # keep a Phase 2 segment that is not noise
        parts = [p for p in raw_scope.split(", ") if p.strip(" .").lower() in known]
        segment = parts[0] if parts else ""
    gaap = "non-GAAP" if re.search(r"non-GAAP", line, re.IGNORECASE) else \
        ("GAAP" if re.search(r"\bGAAP\b", line) else "")
    return ", ".join(p for p in (segment, gaap) if p) or "consolidated"


def parse_amount(text: str) -> tuple[float, float] | None:
    """'$26.91billion' -> (26.91e9, 0.01e9); '$1.18' -> (1.18, 0.01)."""
    m = MONEY_RE.search(text)
    if not m:
        return None
    number = float(m.group(1).replace(",", ""))
    scale = SCALE[m.group(3).lower() if m.group(3) else None]
    decimals = len(m.group(2)) if m.group(2) else 0
    return number * scale, scale / 10 ** decimals


def label_to_period(label: str) -> Period | None:
    m = PERIOD_LABEL_RE.fullmatch(label or "")
    return Period(int(m.group(2)), int(m.group(1)) if m.group(1) else None) if m else None


def resolve_period(period_text: str, sentence: str, ticker: str, doc_period: str) -> tuple[str, str]:
    """The period a text claim talks about, and how it was decided."""
    doc = label_to_period(doc_period)
    if period_text:
        found = [p for p in parse(period_text, [ticker]).periods if not p.calendar]
        if found:
            return found[0].label(), f"from the sentence: '{period_text}'"
        # "fourth quarter" without a year: the document's fiscal year
        quarter = parse(f"{period_text} of fiscal {doc.fiscal_year}", [ticker]).periods if doc else []
        if quarter:
            return quarter[0].label(), f"'{period_text}' + the document's fiscal year"
        return "", f"period text not understood: '{period_text}'"
    if doc is None:
        return "", "no period in the sentence or the document"
    if doc.quarter and QUARTER_WORDS_RE.search(sentence):
        return doc.label(), "the document's quarter (sentence says 'quarter')"
    if doc.quarter and YEAR_WORDS_RE.search(sentence):
        return f"FY{doc.fiscal_year}", "sentence says 'year' in a quarterly document"
    if doc.quarter is None and QUARTER_WORDS_RE.search(sentence):
        return "", "sentence about a quarter in an annual document: quarter unknown"
    return doc.label(), "the document's period"


def doc_quarter_words(line: str) -> bool:
    """True if the line says it is about a quarter ("quarterly revenue of ...")."""
    return bool(QUARTER_WORDS_RE.search(line))


def period_from_above(previous: list[str], line: str, ticker: str, doc_period: str) -> tuple[str, str]:
    """The claim's own line names no period: look at the (up to 2) nearest lines above it.
    A full period there ("Highlights from the second quarter of fiscal year 2024 ...", "For fiscal
    2024, revenue was ...") is read by the temporal parser; the first period named is the one meant.
    Single cue words above ("our fiscal year") are NOT used: in a press release they often belong to
    a quote about a different number. Without a full period: the document's period."""
    for x in previous[:2]:
        found = [p for p in parse(x, [ticker]).periods if not p.calendar]
        if found:
            return found[0].label(), f"from the text above: '{x[:60]}'"
    return resolve_period("", line, ticker, doc_period)

# ----------------------------------------------------------------------------- claims

def claims_from_facts(conn, ticker: str, metric: str, period: Period) -> list[Claim]:
    """Every XBRL fact for (ticker, metric, period): one claim per filing that reported it."""
    start, end = date_range(ticker, period)
    rows = conn.execute("""SELECT f.*, d.fiscal_period AS doc_period FROM facts f JOIN documents d USING (doc_id)
                           WHERE f.ticker=? AND f.metric=? AND f.start=? AND f."end"=? ORDER BY f.filed""",
                        (ticker, metric, start.isoformat(), end.isoformat())).fetchall()
    seen, claims = set(), []
    for r in rows:
        if (r["accession"], r["value"]) in seen:               # same filing, same number: one claim
            continue
        seen.add((r["accession"], r["value"]))
        unit = "USD/shares" if "/" in (r["unit"] or "") else (r["unit"] or "")
        claims.append(Claim(ticker, metric, period.label(), r["value"], unit, "consolidated", "level", 0.0,
                            Source("xbrl", ticker, r["form"], f"filed for {r['filing_fp']} {r['filing_fy']}",
                                   r["filed"], r["accession"]), "XBRL period dates"))
    return claims


def claims_from_text(conn, ticker: str, metric: str, kinds: tuple[str, ...] = ("level",)) -> list[Claim]:
    """Text claims for (ticker, metric) from the Phase 2 relations, all periods."""
    company = next(name for name, t in COMPANY_TICKERS.items() if t == ticker)
    # "level" and "effect" both come from reports_metric relations ("effect" is decided per line)
    predicates = sorted({{"level": "reports_metric", "effect": "reports_metric",
                          "change": "reports_change"}[k] for k in kinds})
    rows = conn.execute(f"""SELECT r.*, v.form, v.fiscal_period, v.filing_date FROM relations r
                            JOIN chunk_view v USING (chunk_id)
                            WHERE r.subject=? AND r.object=? AND r.predicate IN ({','.join('?' * len(predicates))})
                            ORDER BY v.filing_date, r.chunk_id""",
                        (company, metric, *predicates)).fetchall()
    claims = []
    for r in rows:
        amount = parse_amount(r["value"] or "")
        if amount is None:
            continue
        value, precision = amount
        unit = "USD/shares" if metric == "eps_diluted" else "USD"
        line = line_with(r["evidence"] or "", r["value"] or "")
        previous = lines_before(conn, r["chunk_id"], line)
        known = known_segments(conn)
        scope = refine_scope(r["scope"] or "", line, known)
        heading = heading_scope(previous, known)
        if heading and scope in ("consolidated", "GAAP", "non-GAAP"):
            scope = heading if scope == "consolidated" else f"{heading}, {scope}"
        if OUTLOOK_RE.search(r["evidence"] or ""):
            scope = "outlook"
        on_line = [p for p in parse(line, [ticker]).periods if not p.calendar]   # "... during 2023."
        if r["period"] or on_line or PERIOD_CUE_RE.search(line) or QUARTER_WORDS_RE.search(line) \
                or YEAR_WORDS_RE.search(line):
            period, note = resolve_period(r["period"] or "", line, ticker, r["fiscal_period"])
            if not r["period"] and on_line and not doc_quarter_words(line):
                period, note = on_line[0].label(), "from the claim's own line"
        else:
            period, note = period_from_above(previous, line, ticker, r["fiscal_period"])
        kind = "level" if r["predicate"] == "reports_metric" else "change"
        if kind == "level" and is_effect(line, r["value"] or ""):
            kind = "effect"
        if kind not in kinds:
            continue
        claims.append(Claim(ticker, metric, period, value, unit, scope, kind, precision,
                            Source("text", ticker, r["form"], r["fiscal_period"], r["filing_date"],
                                   f"chunk {r['chunk_id']}", " ".join((r["evidence"] or "").split())), note))
    return claims


YEAR_HEADER_RE = re.compile(r"\|\s*(20\d\d)\b")                  # "... | 2024 | 2023 | Percentage Change"
TABLE_ROW_RE = re.compile(r"^([^|]+?)\s*\|\s*(.+)$")
CELL_NUMBER_RE = re.compile(r"^\$?\s*\(?\s*([\d,]+(?:\.\d+)?)\s*\)?$")


def claims_from_tables(conn, ticker: str, metric: str) -> list[Claim]:
    """Segment rows of annual (10-K) tables, e.g. under the heading "Revenue":
         (In millions, except percentages) | 2024 | 2023 | Percentage Change
         Revenue
         Intelligent Cloud | 105,362 | 87,907 | 20%
    -> claim (MSFT, revenue, FY2024, 105,362 million, scope "Intelligent Cloud").
    Only rows labelled with a known segment name or "Total" (scope consolidated), only under a
    heading line that is a word for the metric, and only with a year header above: anything less
    certain is skipped. Quarterly tables are skipped (their columns mix three and six months)."""
    known = known_segments(conn)
    metric_words = {w.lower() for w in cfg["terminology"].get(metric, [])}
    rows = conn.execute("""SELECT chunk_id, text, form, fiscal_period, filing_date FROM chunk_view
                           WHERE ticker=? AND form='10-K' AND text LIKE '%|%'""", (ticker,)).fetchall()
    claims, seen = [], set()
    for r in rows:
        lines = r["text"].split("\n")
        years, heading_ok, millions = [], False, False
        for i, line in enumerate(lines):
            header = YEAR_HEADER_RE.findall(line)
            if len(header) >= 2:                                  # a new table header
                years, heading_ok = [int(y) for y in header], False
                # "(In millions)" is on the header line or on one of the 3 lines above it
                millions = any("in millions" in x.lower() for x in lines[max(0, i - 3):i + 1])
                continue
            if i == len(lines) - 1:                               # last line: may be cut off by the chunk end
                continue
            if "|" not in line:                                   # a heading line inside the table
                heading_ok = line.strip().lower() in metric_words
                continue
            m = TABLE_ROW_RE.match(line.strip())
            if not (m and years and heading_ok):
                continue
            label = m.group(1).strip()
            if label.lower() == "total":
                scope = "consolidated"
            elif label.lower() in known:
                scope = label
            else:
                continue
            cells = [c.strip() for c in m.group(2).split("|")]
            if not millions:                                      # unit unknown: skip, never guess
                continue
            for year, cell in zip(years, cells):
                number = CELL_NUMBER_RE.match(cell)
                if not number:
                    continue
                value = float(number.group(1).replace(",", "")) * 1e6
                key = (scope, year, value, r["fiscal_period"])
                if key in seen:                                   # the same row in an overlapping chunk
                    continue
                seen.add(key)
                claims.append(Claim(ticker, metric, f"FY{year}", value, "USD", scope, "level", 1e6,
                                    Source("text", ticker, r["form"], r["fiscal_period"], r["filing_date"],
                                           f"chunk {r['chunk_id']} (table)", line.strip()),
                                    "year column of the table header"))
    return claims


def claims_about(conn, ticker: str, metric: str, period: Period) -> list[Claim]:
    """All claims that could be about (ticker, metric, period): XBRL for that period, and text claims
    for that period or with an unknown period (the contradiction checks sort out the rest)."""
    label = period.label()
    text = [c for c in claims_from_text(conn, ticker, metric) + claims_from_tables(conn, ticker, metric)
            if c.period in (label, "")]
    return claims_from_facts(conn, ticker, metric, period) + text


if __name__ == "__main__":
    import sys

    from src.storage.db import connect

    cases = [("NVDA", "eps_diluted", Period(2024)), ("AAPL", "revenue", Period(2023)),
             ("MSFT", "revenue", Period(2024)), ("MSFT", "revenue", Period(2024, 4))]
    if len(sys.argv) == 4:                                   # python -m src.reasoning.claims NVDA revenue FY2024
        cases = [(sys.argv[1], sys.argv[2], label_to_period(sys.argv[3]))]
    conn = connect()
    try:
        for ticker, metric, period in cases:
            print(f"\n=== {ticker} {metric} {period.label()}")
            for c in claims_about(conn, ticker, metric, period):
                print(f"  {c.describe()}\n      period: {c.period_note}"
                      + (f"\n      text: {c.source.text[:150]}" if c.source.text else ""))
    finally:
        conn.close()

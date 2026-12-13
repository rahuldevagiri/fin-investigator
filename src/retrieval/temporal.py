"""Temporal parser: time expressions in a query -> fiscal periods -> exact date ranges per company.

FISCAL CALENDARS (config companies[].fiscal_year_end_rule), checked against the XBRL facts:
  Apple      "last Saturday of September"  52/53-week years; FY2023 = 2022-09-25 .. 2023-09-30
  Microsoft  "June 30"                      FY2023 = 2022-07-01 .. 2023-06-30
  NVIDIA     "last Sunday of January"       52/53-week years; FY2023 = 2022-01-31 .. 2023-01-29
  A fiscal year is named after the calendar year in which it ENDS, and it starts the day after
  the previous fiscal year ends.

QUARTERS
  Fixed-date calendar (Microsoft): calendar quarters, Q1 = Jul-Sep ... Q4 = Apr-Jun.
  52/53-week calendar (Apple, NVIDIA): quarters of 13 weeks. A 53-week year happens when the
  weekday rule pushes the year end one week later (Apple FY2023); the extra week goes to Q1
  (Apple FY2023 Q1 = 2022-09-25 .. 2022-12-31, 14 weeks). Q4 always ends on the year end.

QUERY PHRASES (each match is removed from the text so later patterns cannot match it again)
  "fiscal year ended September 30, 2023"      -> the FY ending within date_match_days of the date
  "quarter ended April 30, 2023"              -> the quarter ending near that date
  "calendar 2023"                             -> 2023-01-01 .. 2023-12-31 (not a fiscal year)
  "Q3 2024", "third quarter of fiscal 2024"   -> fiscal quarter
  "from FY2022 to FY2024", "between 2022 and 2023" -> every fiscal year in the range
  "FY2023", "FY23", "fiscal 2023"             -> fiscal year
  "2023" (bare year)                          -> fiscal year: filings speak in fiscal years
  "latest", "last year", "most recent"        -> reference_fiscal_year (newest year in the corpus)
  "last three years"                          -> the newest three fiscal years
  "prior year", "previous year"               -> the same period one year earlier ("Q2 FY24 vs the
                                                 prior year" -> Q2 FY2023); alone -> FY2023
Every interpretation is also written to `notes`, so the UI can SHOW how the query was read.
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from src.utils.config import load_config

cfg = load_config()
T = cfg["temporal"]
RULES = {c["ticker"]: c["fiscal_year_end_rule"] for c in cfg["companies"]}
REFERENCE_FY = T["reference_fiscal_year"]

MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
WEEKDAYS = {name.lower(): i for i, name in enumerate(calendar.day_name)}          # Monday = 0
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4}
NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "2": 2, "3": 3, "4": 4, "5": 5}


# ----------------------------------------------------------------------------- calendars

def fiscal_year_end(ticker: str, fy: int) -> date:
    """Last day of fiscal year `fy` for a company, from its rule in the config."""
    rule = RULES[ticker].lower()
    weekday_rule = re.fullmatch(r"last (\w+) of (\w+)", rule)
    if weekday_rule:
        weekday, month = WEEKDAYS[weekday_rule.group(1)], MONTHS[weekday_rule.group(2)]
        last_day = date(fy, month, calendar.monthrange(fy, month)[1])
        return last_day - timedelta(days=(last_day.weekday() - weekday) % 7)   # step back to the weekday
    month_name, day = rule.split()                                              # "june 30"
    return date(fy, MONTHS[month_name], int(day))


def fiscal_year_range(ticker: str, fy: int) -> tuple[date, date]:
    return fiscal_year_end(ticker, fy - 1) + timedelta(days=1), fiscal_year_end(ticker, fy)


def _add_months(d: date, months: int) -> date:
    month_index = d.month - 1 + months
    return date(d.year + month_index // 12, month_index % 12 + 1, 1)


def quarter_range(ticker: str, fy: int, quarter: int) -> tuple[date, date]:
    start, end = fiscal_year_range(ticker, fy)
    if not RULES[ticker].lower().startswith("last "):                   # fixed date: calendar quarters
        q_start = _add_months(start, 3 * (quarter - 1))
        return q_start, _add_months(q_start, 3) - timedelta(days=1)
    weeks = ((end - start).days + 1) // 7                                 # 52 or 53
    q1_days = 7 * (13 + (weeks - 52))                                     # the extra week goes to Q1
    q_ends = [start + timedelta(days=q1_days - 1)]
    q_ends += [q_ends[0] + timedelta(weeks=13 * i) for i in (1, 2)]
    q_ends.append(end)
    q_start = start if quarter == 1 else q_ends[quarter - 2] + timedelta(days=1)
    return q_start, q_ends[quarter - 1]


def fiscal_year_of(ticker: str, d: date) -> int:
    """The fiscal year that contains date d."""
    return d.year if d <= fiscal_year_end(ticker, d.year) else d.year + 1


# ----------------------------------------------------------------------------- periods

@dataclass(frozen=True)
class Period:
    fiscal_year: int
    quarter: int | None = None          # 1-4, None = whole year
    calendar: bool = False              # True = calendar year (Jan 1 - Dec 31), not fiscal

    def label(self) -> str:
        if self.calendar:
            return f"calendar {self.fiscal_year}"
        return f"Q{self.quarter} FY{self.fiscal_year}" if self.quarter else f"FY{self.fiscal_year}"


def date_range(ticker: str, period: Period) -> tuple[date, date]:
    if period.calendar:
        return date(period.fiscal_year, 1, 1), date(period.fiscal_year, 12, 31)
    if period.quarter:
        return quarter_range(ticker, period.fiscal_year, period.quarter)
    return fiscal_year_range(ticker, period.fiscal_year)


def fiscal_period_labels(ticker: str, period: Period) -> list[str]:
    """Values of documents.fiscal_period that report on this period (for metadata boosts).
    A fiscal year is reported by its 10-K ("FY2024") and its year-end 8-K ("Q4 FY2024")."""
    if period.calendar:          # every fiscal year that overlaps the calendar year
        years = {fiscal_year_of(ticker, date(period.fiscal_year, 1, 1)),
                 fiscal_year_of(ticker, date(period.fiscal_year, 12, 31))}
        return sorted(label for y in years for label in (f"FY{y}", f"Q4 FY{y}"))
    if period.quarter:
        q = f"Q{period.quarter} FY{period.fiscal_year}"
        return [q, f"FY{period.fiscal_year}"] if period.quarter == 4 else [q]
    return [f"FY{period.fiscal_year}", f"Q4 FY{period.fiscal_year}"]


@dataclass
class TemporalParse:
    periods: list[Period] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)      # how each expression was interpreted
    matched: list[str] = field(default_factory=list)    # the time expressions as written in the query

    def add(self, period: Period, note: str) -> None:
        if period not in self.periods:
            self.periods.append(period)
        self.notes.append(note)


# ----------------------------------------------------------------------------- parsing

YEAR = r"(?:FY\s?'?(\d{2}|20\d{2})|(?:fiscal\s+(?:year\s+)?)?(20\d{2}))"     # FY24 / FY2024 / fiscal 2024 / 2024
DATE = r"([A-Z][a-z]+)\s+(\d{1,2}),\s+(20\d{2})"                             # September 30, 2023
PATTERNS = [
    ("year_ended", re.compile(r"\b(?:fiscal\s+)?years?\s+ended\s+" + DATE)),
    ("quarter_ended", re.compile(r"\b(?:quarter|three\s+months)\s+ended\s+" + DATE, re.IGNORECASE)),
    ("calendar", re.compile(r"\bcalendar\s+(?:year\s+)?(20\d{2})\b", re.IGNORECASE)),
    ("quarter", re.compile(r"\b(?:Q([1-4])|(first|second|third|fourth)\s+(?:fiscal\s+)?quarter)"
                           r"(?:\s+of|,)?\s+" + YEAR + r"\b", re.IGNORECASE)),
    ("range", re.compile(r"\b(?:from|between)\s+" + YEAR + r"\s+(?:to|and|through|until|-)\s+" + YEAR + r"\b",
                         re.IGNORECASE)),
    ("fiscal_year", re.compile(r"\b(?:FY\s?'?(\d{2}|20\d{2})|fiscal\s+(?:year\s+)?(20\d{2}))\b", re.IGNORECASE)),
    ("bare_year", re.compile(r"\b(20\d{2})\b")),
    ("last_n_years", re.compile(r"\b(?:last|past|previous)\s+(two|three|four|five|[2-5])\s+(?:fiscal\s+)?years\b",
                                re.IGNORECASE)),
    ("latest", re.compile(r"\b(?:latest|most\s+recent|last\s+(?:fiscal\s+)?year|this\s+(?:fiscal\s+)?year|"
                          r"current\s+(?:fiscal\s+)?year)\b", re.IGNORECASE)),
    ("prior", re.compile(r"\b(?:prior|previous|preceding)\s+(?:fiscal\s+)?year\b|\byear\s+before\b", re.IGNORECASE)),
]


def _year(two_or_four: str) -> int:
    return int(two_or_four) + 2000 if len(two_or_four) == 2 else int(two_or_four)


def _first_year(groups: tuple) -> int:
    return _year(next(g for g in groups if g))


def _match_end_date(month: str, day: str, year: str, tickers: list[str], quarter: bool):
    """(ticker, Period) whose end is within date_match_days of the given date, else None."""
    target = date(int(year), MONTHS[month.lower()], int(day))
    tolerance = timedelta(days=T["date_match_days"])
    for ticker in tickers:
        for fy in (target.year, target.year + 1):
            if quarter:
                for q in (1, 2, 3, 4):
                    if abs(quarter_range(ticker, fy, q)[1] - target) <= tolerance:
                        return ticker, Period(fy, q)
            elif abs(fiscal_year_end(ticker, fy) - target) <= tolerance:
                return ticker, Period(fy)
    return None


def parse(query: str, tickers: list[str] | None = None) -> TemporalParse:
    """Find all time expressions in the query. `tickers`: companies the query is about (used for
    "year ended <date>"); default all companies."""
    tickers = tickers or list(RULES)
    result = TemporalParse()
    text = query
    prior_requested = False

    for kind, pattern in PATTERNS:
        for m in pattern.finditer(text):
            g = m.groups()
            result.matched.append(m.group(0))
            if kind in ("year_ended", "quarter_ended"):
                if g[0].lower() not in MONTHS:
                    continue
                hit = _match_end_date(*g, tickers=tickers, quarter=kind == "quarter_ended")
                if hit:
                    ticker, period = hit
                    result.add(period, f"'{m.group(0)}' -> {period.label()} (matches {ticker}'s calendar)")
                else:
                    result.notes.append(f"'{m.group(0)}' matches no fiscal {kind.split('_')[0]} end; ignored")
            elif kind == "calendar":
                period = Period(int(g[0]), calendar=True)
                result.add(period, f"'{m.group(0)}' -> calendar year {g[0]} (Jan 1 - Dec 31)")
            elif kind == "quarter":
                q = int(g[0]) if g[0] else ORDINALS[g[1].lower()]
                period = Period(_first_year(g[2:]), q)
                result.add(period, f"'{m.group(0)}' -> {period.label()} (fiscal quarter)")
            elif kind == "range":
                first, last = sorted((_first_year(g[0:2]), _first_year(g[2:4])))
                for y in range(first, last + 1):
                    result.add(Period(y), f"'{m.group(0)}' -> FY{y} (range FY{first}-FY{last})")
            elif kind == "fiscal_year":
                period = Period(_first_year(g))
                result.add(period, f"'{m.group(0)}' -> {period.label()}")
            elif kind == "bare_year":
                period = Period(int(g[0]))
                result.add(period, f"'{m.group(0)}' -> {period.label()} (bare year read as FISCAL year)")
            elif kind == "last_n_years":
                n = NUMBER_WORDS[g[0].lower()]
                for y in range(REFERENCE_FY - n + 1, REFERENCE_FY + 1):
                    result.add(Period(y), f"'{m.group(0)}' -> FY{y} (newest {n} years in the corpus)")
            elif kind == "latest":
                result.add(Period(REFERENCE_FY), f"'{m.group(0)}' -> FY{REFERENCE_FY} (newest year in the corpus)")
            elif kind == "prior":
                prior_requested = True
                result.notes.append(f"'{m.group(0)}' -> the year before the other years in the query")
        # blank out what this pattern matched (same length: positions stay valid)
        text = pattern.sub(lambda m: " " * len(m.group(0)), text)

    if prior_requested:
        # "Q2 FY24 vs the prior year" compares the SAME quarter one year earlier (year over year),
        # so the earliest period found keeps its quarter; with no period, use the reference year.
        fiscal = [p for p in result.periods if not p.calendar]
        base = min(fiscal, key=lambda p: (p.fiscal_year, p.quarter or 0)) if fiscal else Period(REFERENCE_FY)
        prior = Period(base.fiscal_year - 1, base.quarter)
        result.add(prior, f"prior year -> {prior.label()} (same period one year earlier)")
    return result


# ----------------------------------------------------------------------------- self-tests

def _test_parse() -> None:
    cases = {
        "Apple revenue in FY2023": ["FY2023"],
        "NVIDIA data center revenue Q3 FY24": ["Q3 FY2024"],
        "third quarter of fiscal 2024 gross margin": ["Q3 FY2024"],
        "Microsoft net income 2022": ["FY2022"],
        "revenue in calendar 2023": ["calendar 2023"],
        "R&D growth from FY2022 to FY2024": ["FY2022", "FY2023", "FY2024"],
        "net sales between 2022 and 2023": ["FY2022", "FY2023"],
        "Apple net sales for the fiscal year ended September 30, 2023": ["FY2023"],
        "NVIDIA revenue for the quarter ended April 30, 2023": ["Q1 FY2024"],
        "latest operating income": ["FY2024"],
        "EPS over the last three years": ["FY2022", "FY2023", "FY2024"],
        "FY2024 revenue compared with the prior year": ["FY2024", "FY2023"],
        "NVIDIA revenue in the fourth quarter of fiscal 2023 vs the prior year": ["Q4 FY2023", "Q4 FY2022"],
        "Microsoft cloud revenue in Q2 FY24 vs the prior year": ["Q2 FY2024", "Q2 FY2023"],
        "revenue versus the previous year": ["FY2023"],
        "what are Apple's risk factors": [],
    }
    for query, expected in cases.items():
        got = [p.label() for p in parse(query).periods]
        assert got == expected, (query, got, expected)
    print(f"parse: {len(cases)} example queries OK")


def _test_against_xbrl() -> None:
    """Every annual and quarterly period in the XBRL facts must equal the computed range."""
    from src.storage.db import connect
    conn = connect()
    try:
        rows = conn.execute("""SELECT ticker, period_type, MIN(start) AS start, "end" FROM facts
                               WHERE period_type IN ('annual', 'quarter') AND "end" >= '2021-06-01'
                               GROUP BY ticker, period_type, "end" """).fetchall()
    finally:
        conn.close()
    checked = 0
    for r in rows:
        start, end = date.fromisoformat(r["start"]), date.fromisoformat(r["end"])
        fy = fiscal_year_of(r["ticker"], end)
        if r["period_type"] == "annual":
            computed = [fiscal_year_range(r["ticker"], fy)]
        else:
            computed = [quarter_range(r["ticker"], fy, q) for q in (1, 2, 3, 4)]
        assert (start, end) in computed, (r["ticker"], r["period_type"], start, end, computed)
        checked += 1
    print(f"calendars: {checked} XBRL periods (3 companies) match the computed ranges")


if __name__ == "__main__":
    _test_parse()
    _test_against_xbrl()
    for t in RULES:
        print(t, "FY2023:", *fiscal_year_range(t, 2023), "| Q1:", *quarter_range(t, 2023, 1))
    demo = parse("Did Apple's R&D grow faster than revenue from FY2022 to FY2023, and what about calendar 2023?")
    print("\n".join(demo.notes))

"""Rule-based query router: which retrievers, with which weights and filters, and WHY.

QUERY FEATURES (transparent rules; strategy "router_ml" replaces the wording rules for exact,
semantic, relational and multi_hop with the fine-tuned intent classifier, see route())
  exact     a number ("391,035", "$60.9 billion"; years do not count), a "quoted term", a
            TICKER, or a line-item name from the terminology map ("net sales", "diluted EPS")
            when the query has no explanatory wording
            -> BM25 is good at exact tokens: weights bm25 2, dense 1
  semantic  explanatory wording ("why", "how", "risks", "impact") and no exact feature
            -> embeddings match meaning: weights bm25 1, dense 2
  relational  a relationship keyword (acquire, segment, CFO ...) AND an entity the graph knows
            -> graph retrieval added with weight graph_weight
  temporal  the temporal parser found periods -> boost chunks from documents of those periods
            (a boost, not a filter: a FY2024 10-K also reports the FY2023 numbers)
  companies named -> filter to those companies (a question about Apple never needs NVIDIA text)
  multi_hop comparison wording or several companies/periods to combine -> flagged for the
            multi-step module (Phase 7); until then it is retrieved like any other query
Every decision adds a sentence to `reasons`, which the UI shows next to the results.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.retrieval.graph import PREDICATE_PATTERNS
from src.retrieval.temporal import Period, fiscal_period_labels, parse
from src.utils.config import load_config

cfg = load_config()
R = cfg["router"]
TICKERS = {c["ticker"]: c["ticker"] for c in cfg["companies"]}
COMPANY_ALIASES = {}
for c in cfg["companies"]:
    for alias in (c["ticker"], c["name"].split()[0], c["name"]):
        COMPANY_ALIASES[alias.lower()] = c["ticker"]

# numbers that are not years: 391,035 / 60.9 / $4.93 / 126%
NUMBER_RE = re.compile(r"\$\s?\d[\d,.]*|\b\d{1,3}(?:,\d{3})+\b|\b\d+\.\d+\b|\b\d+%|\b(?!(?:19|20)\d{2}\b)\d{3,}\b")
QUOTED_RE = re.compile(r"[\"“']([^\"”']{3,})[\"”']")
LINE_ITEMS = sorted({s for words in cfg["terminology"].values() for s in words}, key=len, reverse=True)
LINE_ITEM_RE = re.compile(r"\b(" + "|".join(re.escape(s) for s in LINE_ITEMS) + r")\b", re.IGNORECASE)
TICKER_RE = re.compile(r"\b(" + "|".join(TICKERS) + r")\b")          # uppercase only


def _cue_re(cues: list[str]) -> re.Pattern:
    return re.compile("|".join(r"\b" + re.escape(c.strip()) + r"\b" if c.strip() == c else re.escape(c)
                               for c in cues), re.IGNORECASE)


SEMANTIC_RE = _cue_re(R["semantic_cues"])
MULTI_HOP_RE = _cue_re(R["multi_hop_cues"])


@dataclass
class RouteDecision:
    query: str
    intents: list[str] = field(default_factory=list)          # exact / semantic / relational / temporal / multi_hop
    weights: dict[str, float] = field(default_factory=dict)   # retriever -> RRF weight (0 = not used)
    companies: list[str] = field(default_factory=list)        # tickers to filter on
    periods: list[Period] = field(default_factory=list)
    period_labels: set[str] = field(default_factory=set)      # documents.fiscal_period values to boost
    lexical_query: str = ""                                   # query for BM25 (see route())
    reasons: list[str] = field(default_factory=list)


def find_companies(query: str) -> list[str]:
    text = query.lower()
    found = [t for alias, t in COMPANY_ALIASES.items() if re.search(r"\b" + re.escape(alias) + r"\b", text)]
    return list(dict.fromkeys(found))


def route(query: str, graph=None, intent: tuple[str, float] | None = None) -> RouteDecision:
    """Decide the retrieval strategy for one query. `graph`: an EntityGraph (to check entities).

    `intent`: (label, probability) from the fine-tuned classifier (strategy "router_ml"). When
    given, it replaces the wording rules for exact / semantic / relational / multi-hop.
    """
    d = RouteDecision(query)
    if intent is not None:
        _ml_wording(d, *intent)
    else:
        _rule_wording(d, query, graph)
    return _filters_and_periods(d, query, multi_hop_by_rules=intent is None)


def _ml_wording(d: RouteDecision, label: str, probability: float) -> None:
    """Weights from the classifier's label (config router.ml_intent_weights)."""
    d.intents.append(label)
    d.weights = dict(R["weights"][R["ml_intent_weights"][label]])
    if label == "relational":
        d.weights["graph"] = R["graph_weight"]
    d.reasons.append(f"intent classifier: {label} (p={probability:.2f}) -> weights {d.weights}")


def _rule_wording(d: RouteDecision, query: str, graph) -> None:
    """Weights from the transparent wording rules (Phase 3)."""
    # --- exact vs semantic
    exact_hits = [("number", m.group(0)) for m in NUMBER_RE.finditer(query)]
    exact_hits += [("quoted term", m.group(1)) for m in QUOTED_RE.finditer(query)]
    exact_hits += [("ticker", m.group(0)) for m in TICKER_RE.finditer(query)]
    semantic_hits = [m.group(0) for m in SEMANTIC_RE.finditer(query)]
    # A line-item name is a WEAK exact signal: "Apple revenue in FY2023" is a lookup, but
    # "Why did NVIDIA's gross margin improve?" asks for an explanation -> it counts only
    # when there is no explanatory wording.
    if not semantic_hits:
        exact_hits += [("line item", m.group(0)) for m in LINE_ITEM_RE.finditer(query)]
    if exact_hits:
        d.intents.append("exact")
        d.weights = dict(R["weights"]["exact"])
        d.reasons.append("exact terms (" + ", ".join(f"{k} '{v}'" for k, v in exact_hits[:4])
                         + ") -> BM25-heavy " + str(d.weights))
    elif semantic_hits:
        d.intents.append("semantic")
        d.weights = dict(R["weights"]["semantic"])
        d.reasons.append(f"explanatory wording ({', '.join(semantic_hits[:4])}) and no exact terms "
                         f"-> dense-heavy {d.weights}")
    else:
        d.weights = dict(R["weights"]["default"])
        d.reasons.append(f"no exact or explanatory cues -> balanced {d.weights}")

    # --- relational
    predicates = [p for p, pattern in PREDICATE_PATTERNS.items() if pattern.search(query)]
    entities = graph.find_entities(query) if graph is not None else []
    if predicates and entities:
        d.intents.append("relational")
        d.weights["graph"] = R["graph_weight"]
        d.reasons.append(f"relationship ({', '.join(predicates)}) about {', '.join(entities)} "
                         f"-> graph retrieval added (weight {R['graph_weight']})")


def _filters_and_periods(d: RouteDecision, query: str, multi_hop_by_rules: bool) -> RouteDecision:
    """Company filter, period boost, BM25 query (both strategies) and the multi-hop rule (rules only)."""
    # --- companies
    d.companies = find_companies(query)
    if d.companies and R["company_filter"]:
        d.reasons.append(f"companies named ({', '.join(d.companies)}) -> only their documents")

    # --- temporal
    parsed = parse(query, d.companies or None)
    if parsed.periods:
        if "temporal" not in d.intents:                        # the classifier may have said it already
            d.intents.append("temporal")
        d.periods = parsed.periods
        for ticker in d.companies or list(TICKERS):
            for period in parsed.periods:
                d.period_labels.update(fiscal_period_labels(ticker, period))
        d.reasons.append(f"periods {[p.label() for p in parsed.periods]} -> boost x{R['period_boost']} for "
                         f"documents of {sorted(d.period_labels)}")
        d.reasons += [f"  {note}" for note in parsed.notes]

    # --- BM25 query: drop words that the filter and the boost already handle. "FY2023" never
    # occurs in the text (filings write "2023"), and with the company filter on, "Apple" only
    # favours chunks that repeat the company name (press-release contact blocks).
    lexical = query
    removed = list(parsed.matched)
    if d.companies and R["company_filter"]:
        removed += [alias for alias, t in COMPANY_ALIASES.items() if t in d.companies]
    for phrase in sorted(removed, key=len, reverse=True):
        lexical = re.sub(r"\b" + re.escape(phrase) + r"('s)?\b", " ", lexical, flags=re.IGNORECASE)
    d.lexical_query = " ".join(lexical.split()) or query
    if d.lexical_query != query:
        d.reasons.append(f"BM25 query without company/period words (handled by filter/boost): "
                         f"'{d.lexical_query}'")

    # --- multi-hop (with the classifier, its own label already says multi_hop or not)
    if not multi_hop_by_rules:
        return d
    multi_cues = [m.group(0).strip() for m in MULTI_HOP_RE.finditer(query)]
    n_years = len({p.fiscal_year for p in parsed.periods})
    if multi_cues or len(d.companies) > 1 or (n_years > 1 and LINE_ITEM_RE.search(query)):
        d.intents.append("multi_hop")
        why = (f"comparison wording ({', '.join(multi_cues)})" if multi_cues
               else f"{len(d.companies)} companies" if len(d.companies) > 1 else f"{n_years} periods")
        d.reasons.append(f"{why} -> multi-step question (decomposition in Phase 7; single pass for now)")
    return d

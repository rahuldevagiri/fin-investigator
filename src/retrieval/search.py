"""One entry point for all retrieval strategies (used by the UI, the evaluation and later phases).

  strategy  "bm25" | "dense" | "graph"  one retriever alone
            "hybrid"  fixed: BM25 + dense, equal weights, RRF, no filters (the "router off" ablation)
            "router"  the router's weights, graph when relational, company filter, period boost
            "router_ml"  the same, but the fine-tuned intent classifier (5 labels) chooses the weights,
                      and the scope rule marks out-of-scope questions (Phase 6)

Every result carries its chunk metadata and its rank in each retriever, so the UI can show why
a chunk was retrieved.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from src.retrieval import bm25, dense
from src.retrieval.fusion import rrf
from src.retrieval.graph import EntityGraph
from src.retrieval.router import RouteDecision, route
from src.storage.db import connect
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
R = cfg["router"]
STRATEGIES = ["bm25", "dense", "graph", "hybrid", "router", "router_ml"]


@dataclass
class Hit:
    chunk_id: int
    score: float
    ranks: dict[str, int]                 # retriever -> rank of this chunk in its list (1 = best)
    ticker: str
    form: str
    fiscal_period: str
    section_title: str
    text: str
    boosted: bool = False                 # period boost applied


@dataclass
class SearchResult:
    strategy: str
    hits: list[Hit]
    decision: RouteDecision | None = None
    graph_lines: list[str] = field(default_factory=list)
    seconds: float = 0.0


class Retriever:
    """Loads all indexes once (updating them from SQLite if new chunks exist)."""

    def __init__(self):
        # check_same_thread=False: the Streamlit app keeps one Retriever across its script threads
        self.conn = connect(check_same_thread=False)
        self.bm25, _ = bm25.update_from_db(self.conn)
        self.dense, _ = dense.update_from_db(self.conn)
        self.graph = EntityGraph(self.conn)
        self._intent_classifier = None              # loaded on first "router_ml" query (~1 s)

    def close(self) -> None:
        self.conn.close()

    def _ranked_lists(self, query: str, names: list[str],
                      lexical_query: str | None = None) -> tuple[dict[str, list[int]], list[str]]:
        k = R["candidate_k"]
        lists, graph_lines = {}, []
        if "bm25" in names:
            lists["bm25"] = [c for c, _ in self.bm25.search(lexical_query or query, k)]
        if "dense" in names:
            lists["dense"] = [c for c, _ in dense.search(self.dense, query, k)]
        if "graph" in names:
            result = self.graph.search(query, k)
            lists["graph"] = [c for c, _ in result.chunks]
            graph_lines = self.graph.explain(result)
        return lists, graph_lines

    def _hits(self, scored: list[tuple[int, float]], lists: dict[str, list[int]]) -> list[Hit]:
        if not scored:
            return []
        ids = [c for c, _ in scored]
        rows = {r["chunk_id"]: r for r in self.conn.execute(
            f"SELECT chunk_id, ticker, form, fiscal_period, section_title, text FROM chunk_view "
            f"WHERE chunk_id IN ({','.join('?' * len(ids))})", ids)}
        positions = {name: {c: i + 1 for i, c in enumerate(lst)} for name, lst in lists.items()}
        return [Hit(c, s, {n: p[c] for n, p in positions.items() if c in p}, rows[c]["ticker"], rows[c]["form"],
                    rows[c]["fiscal_period"], rows[c]["section_title"] or "", rows[c]["text"])
                for c, s in scored if c in rows]

    def search(self, query: str, strategy: str = "router", k: int = cfg["retrieval"]["top_k"]) -> SearchResult:
        start = time.perf_counter()
        if strategy in ("bm25", "dense", "graph"):
            lists, graph_lines = self._ranked_lists(query, [strategy])
            scored = [(c, 1.0 / rank) for rank, c in enumerate(lists[strategy][:k], start=1)]
            return SearchResult(strategy, self._hits(scored, lists), None, graph_lines, time.perf_counter() - start)

        if strategy == "hybrid":
            lists, _ = self._ranked_lists(query, ["bm25", "dense"])
            hits = self._hits(rrf(lists)[:k], lists)
            return SearchResult(strategy, hits, None, [], time.perf_counter() - start)

        if strategy not in ("router", "router_ml"):
            raise ValueError(f"unknown strategy {strategy!r}; choose from {STRATEGIES}")
        decision = route(query, self.graph) if strategy == "router" else self._route_ml(query)
        names = [n for n, w in decision.weights.items() if w > 0]
        lists, graph_lines = self._ranked_lists(query, names, decision.lexical_query)
        hits = self._hits(rrf(lists, decision.weights), lists)         # all candidates, filtered below
        if decision.companies and R["company_filter"]:
            hits = [h for h in hits if h.ticker in decision.companies]
        if decision.period_labels:
            for h in hits:
                if h.fiscal_period in decision.period_labels:
                    h.score *= R["period_boost"]
                    h.boosted = True
            hits.sort(key=lambda h: h.score, reverse=True)
        return SearchResult(strategy, hits[:k], decision, graph_lines, time.perf_counter() - start)

    def _route_ml(self, query: str) -> RouteDecision:
        """Router with the fine-tuned classifier; out-of-scope questions are still retrieved but
        marked "unanswerable" (the answer step can then refuse; the verifier checks the rest)."""
        from src.nlu import scope                                    # spaCy + transformers: load only when used
        from src.nlu.intent_classifier import IntentClassifier
        if self._intent_classifier is None:
            self._intent_classifier = IntentClassifier()
        decision = route(query, self.graph, intent=self._intent_classifier.predict([query])[0])
        check = scope.check(query)
        if not check.in_scope:
            decision.intents.insert(0, "unanswerable")
            decision.reasons.insert(0, f"scope rule: {check.reason} -> marked unanswerable")
        return decision


if __name__ == "__main__":
    # python -m src.retrieval.search "query" [strategy ...]
    import sys

    query = sys.argv[1] if len(sys.argv) > 1 else "Apple total net sales FY2023"
    strategies = sys.argv[2:] or STRATEGIES
    retriever = Retriever()
    try:
        for strategy in strategies:
            res = retriever.search(query, strategy, k=5)
            print(f"\n=== {strategy} ({res.seconds * 1000:.0f} ms)")
            if res.decision:
                print("  intents:", res.decision.intents)
                for reason in res.decision.reasons:
                    print("  why:", reason)
            for line in res.graph_lines[:3]:
                print("  graph:", line)
            for h in res.hits:
                print(f"  {h.score:.4f} #{h.chunk_id} {h.ticker} {h.form} {h.fiscal_period}"
                      f"{' (period boost)' if h.boosted else ''} ranks {h.ranks} | {h.text[:70]!r}")
    finally:
        retriever.close()

"""Reciprocal Rank Fusion (RRF), from scratch.

    RRF(d) = sum over retrievers r of  w_r / (k + rank_r(d))

  rank_r(d)  position of d in retriever r's list, counted from 1. Retrievers that do not
             return d contribute nothing, so documents found by several retrievers rise.
  k          damping constant (config retrieval.rrf_k = 60, the value commonly used since
             Cormack et al. 2009; see docs/REFERENCES.md).
             Rank 1 gives 1/61 and rank 5 gives 1/65: the top of one list cannot dominate.
             Without k (k = 0) rank 1 would score 1/1 = 1.0, twice rank 2 (0.5).
  w_r        weight per retriever (default 1); the router changes it per query type.

WHY RANKS AND NOT SCORES: BM25 scores are unbounded (0 to ~25 here) and cosine similarities lie
in [-1, 1]. Adding them would let BM25 decide everything; normalising them is fragile (the score
distributions differ per query). Ranks have the same meaning for every retriever.

Worked example (self-test below): BM25 ranks A, B, C; dense ranks B, D, A; k = 60.
  A = 1/61 + 1/63 = 0.032266   B = 1/62 + 1/61 = 0.032522   C = 1/63 = 0.015873   D = 1/62 = 0.016129
  -> B, A, D, C. B is first in neither list but high in both.
"""
from __future__ import annotations

from collections import defaultdict

from src.utils.config import load_config

cfg = load_config()


def rrf(rankings: dict[str, list[int]], weights: dict[str, float] | None = None,
        k: int = cfg["retrieval"]["rrf_k"]) -> list[tuple[int, float]]:
    """rankings: retriever name -> chunk ids, best first. Returns (chunk_id, rrf score), best first."""
    weights = weights or {}
    scores: dict[int, float] = defaultdict(float)
    for name, ids in rankings.items():
        w = weights.get(name, 1.0)
        for rank, doc_id in enumerate(ids, start=1):      # rank 1 = best
            scores[doc_id] += w / (k + rank)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)


if __name__ == "__main__":
    A, B, C, D = 1, 2, 3, 4
    fused = rrf({"bm25": [A, B, C], "dense": [B, D, A]}, k=60)
    print([(doc, round(s, 6)) for doc, s in fused])
    assert [doc for doc, _ in fused] == [B, A, D, C]
    print("self-test passed")

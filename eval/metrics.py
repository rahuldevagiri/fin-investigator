"""Retrieval metrics: relevance by evidence span, Recall@k, MRR, nDCG@k.

Relevance (independent of chunk size): every evidence snippet has one or more occurrences
(doc_id, start, end) in the parsed documents. A retrieved chunk (doc_id, start_char, end_char)
covers an evidence item if it overlaps one occurrence by at least `min_overlap` of the snippet
length. A query with several evidence items needs ALL of them (multi-hop!), so:

- Recall@k   share of the query's evidence items covered by the top-k chunks
- MRR        1 / rank of the first chunk that covers any evidence item (0 if none in the list)
- nDCG@k     a chunk gains 1 if it covers an evidence item not covered by a higher chunk
             (a second chunk with the same table row adds nothing); discount 1/log2(rank+1);
             divided by the best possible DCG, min(#evidence, k) gains at the top ranks.

Example: 2 evidence items, chunks at ranks 1 and 3 cover them -> Recall@5 = 1, MRR = 1,
DCG = 1/log2(2) + 1/log2(4) = 1.5, ideal = 1 + 1/log2(3) = 1.631, nDCG = 0.92.
"""
from __future__ import annotations

import math


def covered(chunk: tuple[int, int, int], evidence: dict, min_overlap: float) -> bool:
    """chunk = (doc_id, start_char, end_char); evidence has 'occurrences' [[doc_id, start, end], ...]."""
    doc_id, c_start, c_end = chunk
    for o_doc, o_start, o_end in evidence["occurrences"]:
        if o_doc == doc_id:
            overlap = min(c_end, o_end) - max(c_start, o_start)
            if overlap >= min_overlap * (o_end - o_start):
                return True
    return False


def coverage_matrix(chunks: list[tuple[int, int, int]], evidence: list[dict], min_overlap: float) -> list[set[int]]:
    """For each ranked chunk, the set of evidence indexes it covers."""
    return [{i for i, ev in enumerate(evidence) if covered(c, ev, min_overlap)} for c in chunks]


def recall_at_k(cov: list[set[int]], n_evidence: int, k: int) -> float:
    found = set().union(*cov[:k]) if cov[:k] else set()
    return len(found) / n_evidence


def mrr(cov: list[set[int]]) -> float:
    for rank, items in enumerate(cov, start=1):
        if items:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(cov: list[set[int]], n_evidence: int, k: int) -> float:
    seen, dcg = set(), 0.0
    for rank, items in enumerate(cov[:k], start=1):
        new = items - seen
        if new:
            dcg += 1.0 / math.log2(rank + 1)
            seen |= new
    ideal = sum(1.0 / math.log2(r + 1) for r in range(1, min(n_evidence, k) + 1))
    return dcg / ideal if ideal else 0.0


def _self_test() -> None:
    ev = [{"occurrences": [[1, 100, 140]]}, {"occurrences": [[2, 0, 20], [3, 50, 70]]}]
    chunks = [(1, 0, 130), (9, 0, 500), (3, 60, 400), (1, 90, 200)]
    cov = coverage_matrix(chunks, ev, 0.5)
    assert cov == [{0}, set(), {1}, {0}], cov          # chunk 3 overlaps 10 of 20 chars = 50%
    assert recall_at_k(cov, 2, 1) == 0.5 and recall_at_k(cov, 2, 3) == 1.0
    assert mrr(cov) == 1.0 and mrr([set(), {0}]) == 0.5
    expected = (1 + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    assert abs(ndcg_at_k(cov, 2, 10) - expected) < 1e-12
    print(f"metrics self-test OK (nDCG example {expected:.3f})")


if __name__ == "__main__":
    _self_test()

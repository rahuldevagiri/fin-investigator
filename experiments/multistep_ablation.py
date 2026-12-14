"""Ablation: single-pass vs multi-step retrieval on the multi-hop queries.

single-pass: the whole question is retrieved once (router), top k chunks.
multi-step:  every sub-question (decompose.py) is retrieved separately; the ranked lists are merged
             round-robin (1st of each list, then 2nd of each, ...), duplicates removed, cut at k.
             So both get exactly k chunks: the comparison is fair in the number of chunks read.
             It is NOT fair in cost: multi-step runs one search per sub-question (latency column).

Metrics per query as in eval/run_retrieval.py, plus all_found@k (every evidence item in the top k:
the question can only be fully answered from passages if this is 1).

Run: python -m experiments.multistep_ablation [--set eval|dev]
     -> results/multistep_ablation[_dev].csv and results/multistep_ablation[_dev].json
"""
from __future__ import annotations

import argparse
import json
import time

import pandas as pd

from eval.metrics import coverage_matrix, mrr, recall_at_k
from eval.run_retrieval import SETS, load_queries
from src.reasoning.decompose import decompose
from src.retrieval.search import Retriever
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
E, RS = cfg["eval"], cfg["reasoning"]


def round_robin(lists: list[list[int]], k: int) -> list[int]:
    merged, seen = [], set()
    for rank in range(max((len(x) for x in lists), default=0)):
        for ranked in lists:
            if rank < len(ranked) and ranked[rank] not in seen:
                seen.add(ranked[rank])
                merged.append(ranked[rank])
    return merged[:k]


def main() -> None:
    parser = argparse.ArgumentParser(description="Single-pass vs multi-step retrieval")
    parser.add_argument("--set", choices=list(SETS), default="eval")
    set_name = parser.parse_args().set
    queries = [q for q in load_queries(SETS[set_name][0]) if q["category"] == "multi_hop"]
    ks, depth, strategy = E["k_values"], max(E["k_values"]), RS["sub_question_strategy"]
    retriever = Retriever()
    spans = {r["chunk_id"]: (r["doc_id"], r["start_char"], r["end_char"])
             for r in retriever.conn.execute("SELECT chunk_id, doc_id, start_char, end_char FROM chunks")}
    retriever.search("warm up the embedding model", "dense", k=1)
    rows = []
    try:
        for q in queries:
            plan = decompose(q["query"])
            t0 = time.perf_counter()
            single = [h.chunk_id for h in retriever.search(q["query"], strategy, k=depth).hits]
            t1 = time.perf_counter()
            lists = [[h.chunk_id for h in retriever.search(s.text, strategy, k=depth).hits]
                     for s in plan.sub_questions]
            multi = round_robin(lists, depth) if lists else single       # no plan: same as single-pass
            t2 = time.perf_counter()
            n = len(q["evidence"])
            for mode, chunks, seconds in (("single_pass", single, t1 - t0), ("multi_step", multi, t2 - t1)):
                cov = coverage_matrix([spans[c] for c in chunks], q["evidence"], E["min_snippet_overlap"])
                row = {"mode": mode, "id": q["id"], "n_evidence": n, "n_sub_questions": len(plan.sub_questions),
                       "mrr": mrr(cov), "ms": round(seconds * 1000, 1)}
                row.update({f"recall@{k}": recall_at_k(cov, n, k) for k in ks})
                row.update({f"all_found@{k}": float(recall_at_k(cov, n, k) == 1.0) for k in (5, 10, 20)})
                rows.append(row)
    finally:
        retriever.close()

    df = pd.DataFrame(rows)
    metrics = [c for c in df.columns if c.startswith(("recall@", "all_found@")) or c in ("mrr", "ms")]
    summary = df.groupby("mode", sort=False)[metrics].mean().round(3)
    suffix = "" if set_name == "eval" else "_dev"
    out = cfg.path("results_dir")
    df.round(4).to_csv(out / f"multistep_ablation{suffix}.csv", index=False)
    (out / f"multistep_ablation{suffix}.json").write_text(json.dumps(
        {"query_set": SETS[set_name][0], "n_queries": len(queries), "strategy": strategy,
         "config_hash": cfg.hash, "summary": summary.to_dict(orient="index")}, indent=2), encoding="utf-8")
    print(summary.T.to_string())


if __name__ == "__main__":
    main()

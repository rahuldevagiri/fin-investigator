"""Evaluate the retrieval strategies on the answerable queries of eval/queries.jsonl.

For every strategy and query: the top max(k) chunks, which evidence items they cover, Recall@k,
MRR, nDCG@10 and the latency. Outputs:
  results/retrieval_per_query.csv     one row per (strategy, query)
  results/retrieval_summary.csv       mean per strategy, overall and per category
  results/retrieval_eval.json         the same plus run metadata

Run:  python -m eval.run_retrieval              (eval set -> results/retrieval_*.csv)
      python -m eval.run_retrieval --set dev    (dev set  -> results/dev_retrieval_*.csv; use this one for tuning)
"""
from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timezone

import pandas as pd

from eval.metrics import coverage_matrix, mrr, ndcg_at_k, recall_at_k
from src.retrieval.search import Retriever
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
E = cfg["eval"]
SETS = {"eval": (E["queries"], "retrieval"), "dev": (E["dev"]["queries"], "dev_retrieval")}


def load_queries(path: str = E["queries"]) -> list[dict]:
    with (PROJECT_ROOT / path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the retrieval strategies")
    parser.add_argument("--set", choices=list(SETS), default="eval")
    path, prefix = SETS[parser.parse_args().set]
    queries = [q for q in load_queries(path) if q["answerable"]]
    ks, depth = E["k_values"], max(E["k_values"])
    retriever = Retriever()
    spans = {r["chunk_id"]: (r["doc_id"], r["start_char"], r["end_char"])
             for r in retriever.conn.execute("SELECT chunk_id, doc_id, start_char, end_char FROM chunks")}
    retriever.search("warm up the embedding model", "dense", k=1)        # model load is not query latency
    rows = []
    try:
        for strategy in E["strategies"]:
            for q in queries:
                res = retriever.search(q["query"], strategy, k=depth)
                cov = coverage_matrix([spans[h.chunk_id] for h in res.hits], q["evidence"], E["min_snippet_overlap"])
                n = len(q["evidence"])
                row = {"strategy": strategy, "id": q["id"], "category": q["category"], "n_evidence": n,
                       "mrr": mrr(cov), "ndcg@10": ndcg_at_k(cov, n, 10), "ms": res.seconds * 1000,
                       "first_hit_rank": next((i for i, c in enumerate(cov, start=1) if c), None)}
                row.update({f"recall@{k}": recall_at_k(cov, n, k) for k in ks})
                rows.append(row)
            log.info("%s done", strategy)
    finally:
        retriever.close()

    per_query = pd.DataFrame(rows)
    metrics = [f"recall@{k}" for k in ks] + ["mrr", "ndcg@10"]
    overall = per_query.groupby("strategy", sort=False)[metrics].mean().assign(category="all")
    by_cat = per_query.groupby(["strategy", "category"], sort=False)[metrics].mean().reset_index("category")
    summary = pd.concat([overall, by_cat]).reset_index().round(3)
    latency = {s: {"p50_ms": round(statistics.median(g["ms"]), 1),
                   "p95_ms": round(float(g["ms"].quantile(0.95)), 1)} for s, g in per_query.groupby("strategy")}

    out = cfg.path("results_dir")
    per_query.round(4).to_csv(out / f"{prefix}_per_query.csv", index=False)
    summary.to_csv(out / f"{prefix}_summary.csv", index=False)
    statuses = {q.get("verification", {}).get("status", "pending") for q in load_queries(path)}
    (out / f"{prefix}_eval.json").write_text(json.dumps({
        "generated": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", "config_hash": cfg.hash,
        "query_set": path, "n_queries": len(queries), "eval_set_verification": sorted(statuses),
        "relevance": f"chunk covers >= {E['min_snippet_overlap']:.0%} of an evidence snippet occurrence",
        "overall": overall.round(3).to_dict(orient="index"), "latency": latency}, indent=2), encoding="utf-8")

    print(summary[summary.category == "all"].drop(columns="category").to_string(index=False))
    print("\nlatency:", latency)


if __name__ == "__main__":
    main()

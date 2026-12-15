"""Resource-constrained retrieval grid (master prompt, Section G): which retrieval settings give the
best recall for their cost on this laptop?

Variants (one setting changed at a time against the current config, "base"):
  embedding model   bge-small (base) vs all-MiniLM-L6-v2
  index type        flat (exact, base) vs HNSW (approximate)
  chunk size        256 / 512 (base) / 1024 tokens, overlap = 1/8 of the size
  depth k           recall@3/5/10/20 of every variant (k only cuts the ranked list)

HOW: every variant gets its own config file in data/processed/grid/<variant>/ (gitignored). Its
paths point into that folder, so the real database, indexes and results/ are never touched; the
chunk-size variants build a whole new database there with scripts.build_index. A child process per
variant then (1) embeds the chunks and builds the FAISS index, timed, (2) evaluates bm25 / dense /
hybrid / router on the dev and eval queries, timed, (3) records its memory. The parent collects
the rows into results/retrieval_grid.csv + .json and draws the plots.

Relevance is snippet-based (eval/metrics.py), so recall is comparable across chunk sizes.
Choices are made on DEV (16 queries); the eval numbers are reported next to them.

Run:  python -m experiments.retrieval_grid                  (all variants; about 1 h)
      python -m experiments.retrieval_grid --only base hnsw (chosen variants)
      python -m experiments.retrieval_grid --plots-only     (redraw the plots from the CSV)
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

from src.utils.config import CONFIG_ENV_VAR, PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
G = cfg["experiments"]["retrieval_grid"]
GRID_DIR = PROJECT_ROOT / G["work_dir"]


def variants() -> dict[str, dict]:
    """name -> config overrides (dotted keys). 'base' is the current config."""
    out = {"base": {}}
    for model in G["embedding_models"]:
        if model["name"] != cfg["retrieval"]["dense"]["model_name"]:
            out[model["label"]] = {"retrieval.dense.model_name": model["name"],
                                   "retrieval.dense.query_prefix": model["query_prefix"]}
    out["hnsw"] = {"retrieval.dense.index_type": "hnsw"}
    for size in G["chunk_sizes"]:
        if size != cfg["chunking"]["chunk_size_tokens"]:
            out[f"chunk{size}"] = {"chunking.chunk_size_tokens": size,
                                   "chunking.chunk_overlap_tokens": size // G["overlap_divisor"]}
    return out


def needs_new_db(overrides: dict) -> bool:
    return any(key.startswith("chunking.") for key in overrides)


def write_config(name: str, overrides: dict) -> Path:
    """Copy of the current config with the overrides and all paths inside the variant folder."""
    data = copy.deepcopy({k: v for k, v in cfg.items() if not k.startswith("_")})
    folder = GRID_DIR / name
    for key, value in overrides.items():
        node = data
        *parents, last = key.split(".")
        for p in parents:
            node = node[p]
        node[last] = value
    rel = folder.relative_to(PROJECT_ROOT).as_posix()
    data["paths"]["index_dir"] = f"{rel}/index"
    data["paths"]["results_dir"] = f"{rel}/results"
    data["paths"]["logs_dir"] = f"{rel}/logs"
    if needs_new_db(overrides):                          # a new chunking needs its own database
        data["paths"]["processed_dir"] = rel
        data["paths"]["db"] = f"{rel}/fin.sqlite"
    for sub in ("index", "results", "logs"):
        (folder / sub).mkdir(parents=True, exist_ok=True)
    path = folder / "config.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


# ------------------------------------------------------------------------- child: one variant
def run_variant(name: str) -> None:
    """Runs inside the child process; its config comes from FININV_CONFIG."""
    import faiss
    import numpy as np

    from eval.metrics import coverage_matrix, mrr, ndcg_at_k, recall_at_k
    from eval.run_retrieval import load_queries
    from src.retrieval import dense
    from src.retrieval.search import Retriever
    from src.storage.db import connect
    from src.utils.profiling import Stopwatch, percentile, peak_rss_mb, rss_mb

    vcfg = load_config()
    E, D = vcfg["eval"], vcfg["retrieval"]["dense"]
    conn = connect()
    n_chunks = conn.execute("SELECT COUNT(*) FROM chunks WHERE near_duplicate_of IS NULL").fetchone()[0]
    rows = conn.execute("""SELECT chunk_id, text, company, ticker, form, fiscal_period, section_title
                           FROM chunk_view WHERE near_duplicate_of IS NULL ORDER BY chunk_id""").fetchall()

    # (1) build the dense index from scratch, timing embedding and FAISS separately
    start = time.perf_counter()
    dense.get_model(D["model_name"])
    load_s = time.perf_counter() - start
    start = time.perf_counter()
    vectors = dense.embed([dense.passage_text(r) for r in rows], D["model_name"])
    embed_s = time.perf_counter() - start
    start = time.perf_counter()
    index = dense.new_index(vectors.shape[1], D["index_type"])
    index.add_with_ids(vectors, np.array([r["chunk_id"] for r in rows], dtype=np.int64))
    faiss_build_s = time.perf_counter() - start
    path = dense.index_path(D["model_name"], D["index_type"])
    faiss.write_index(index, str(path))
    conn.close()

    # (2) evaluate; the Retriever loads the index just written and BM25 (built if missing)
    retriever = Retriever()
    spans = {r["chunk_id"]: (r["doc_id"], r["start_char"], r["end_char"])
             for r in retriever.conn.execute("SELECT chunk_id, doc_id, start_char, end_char FROM chunks")}
    tokens = [len(r["text"].split()) for r in rows]
    ks, depth = E["k_values"], max(E["k_values"])
    sw = Stopwatch()
    query_vec = dense.embed(["warm up"], D["model_name"])
    for _ in range(G["faiss_timing_repeats"]):          # the index search alone (no query embedding)
        with sw.stage("faiss_search"):
            index.search(query_vec, depth)
    results = []
    for set_name, query_file in (("dev", E["dev"]["queries"]), ("eval", E["queries"])):
        queries = [q for q in load_queries(query_file) if q["answerable"]]
        for strategy in G["strategies"]:
            per_query = []
            for q in queries:
                with sw.stage(f"{strategy}_query"):
                    res = retriever.search(q["query"], strategy, k=depth)
                cov = coverage_matrix([spans[h.chunk_id] for h in res.hits], q["evidence"], E["min_snippet_overlap"])
                n = len(q["evidence"])
                per_query.append({**{f"recall@{k}": recall_at_k(cov, n, k) for k in ks},
                                  "mrr": mrr(cov), "ndcg@10": ndcg_at_k(cov, n, 10)})
            mean = pd.DataFrame(per_query).mean().round(3).to_dict()
            results.append({"variant": name, "set": set_name, "strategy": strategy, "n_queries": len(queries), **mean})
    retriever.close()

    timing = sw.summary()
    info = {"variant": name, "model": D["model_name"], "index_type": D["index_type"],
            "chunk_size": vcfg["chunking"]["chunk_size_tokens"], "n_chunks": n_chunks,
            "median_words_per_chunk": int(np.median(tokens)), "model_load_s": round(load_s, 1),
            "embed_s": round(embed_s, 1), "faiss_build_s": round(faiss_build_s, 3),
            "index_mb": round(path.stat().st_size / 2**20, 2),
            # from the raw times: summary() rounds to 1 ms, too coarse for a sub-millisecond search
            "faiss_search_ms_p50": round(percentile(sw.times["faiss_search"], 50) * 1000, 3),
            "faiss_search_ms_p95": round(percentile(sw.times["faiss_search"], 95) * 1000, 3),
            "rss_mb_end": rss_mb(), "peak_rss_mb": peak_rss_mb()}
    for strategy in G["strategies"]:
        info[f"{strategy}_ms_p50"] = round(timing[f"{strategy}_query"]["p50_s"] * 1000, 1)
        info[f"{strategy}_ms_p95"] = round(timing[f"{strategy}_query"]["p95_s"] * 1000, 1)
    out = vcfg.path("results_dir") / "grid_row.json"
    out.write_text(json.dumps({"info": info, "metrics": results}, indent=2), encoding="utf-8")
    log.info("variant %s done -> %s", name, out)


# ------------------------------------------------------------------------- parent: all variants
def build_db(config_path: Path) -> float:
    """A new database with the variant's chunking (scripts.build_index), timed."""
    env = dict(os.environ, **{CONFIG_ENV_VAR: str(config_path)})
    start = time.perf_counter()
    subprocess.run([sys.executable, "-m", "scripts.build_index", "--rebuild"], cwd=PROJECT_ROOT, env=env, check=True)
    return round(time.perf_counter() - start, 1)


def collect() -> tuple[pd.DataFrame, pd.DataFrame]:
    infos, metrics = [], []
    for name in variants():
        row_file = GRID_DIR / name / "results" / "grid_row.json"
        if row_file.exists():
            data = json.loads(row_file.read_text(encoding="utf-8"))
            build = GRID_DIR / name / "db_build_s.txt"
            data["info"]["db_build_s"] = float(build.read_text()) if build.exists() else None
            infos.append(data["info"])
            metrics.extend(data["metrics"])
    return pd.DataFrame(infos), pd.DataFrame(metrics)


def plots(info: pd.DataFrame, metrics: pd.DataFrame) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")                                # no window, files only
    import matplotlib.pyplot as plt

    out_dir = cfg.path("results_dir") / "plots"
    out_dir.mkdir(exist_ok=True)
    ks = cfg["eval"]["k_values"]
    files = []
    for set_name in ("dev", "eval"):
        # recall@k per variant (strategy router = the system's default), the k grid
        fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
        for ax, strategy in zip(axes, ("dense", "router")):
            sub = metrics[(metrics["set"] == set_name) & (metrics["strategy"] == strategy)]
            for _, r in sub.iterrows():
                # hnsw is dashed: its recall equals flat's, so a solid line would hide "base"
                ax.plot(ks, [r[f"recall@{k}"] for k in ks], marker="o", label=r["variant"],
                        linestyle="--" if r["variant"] == "hnsw" else "-")
            ax.set(title=f"{strategy} ({set_name})", xlabel="k (chunks retrieved)", xticks=ks)
            ax.grid(alpha=0.3)
        axes[0].set_ylabel("Recall@k")
        axes[1].legend(fontsize=8)
        fig.tight_layout()
        files.append(out_dir / f"retrieval_grid_recall_{set_name}.png")
        fig.savefig(files[-1], dpi=120)
        plt.close(fig)
    # chunk size at an EQUAL TEXT BUDGET: a 1024-token chunk holds twice the text of a 512-token
    # chunk, so Recall@10 favours big chunks. Here x = k * median words per chunk (what an LLM reads).
    sizes = info[info["variant"].isin(["base", "chunk256", "chunk1024"])]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, set_name in zip(axes, ("dev", "eval")):
        for _, s in sizes.iterrows():
            r = metrics[(metrics["set"] == set_name) & (metrics["strategy"] == "router")
                        & (metrics["variant"] == s["variant"])].iloc[0]
            ax.plot([k * s["median_words_per_chunk"] for k in ks], [r[f"recall@{k}"] for k in ks],
                    marker="o", label=f"{s['chunk_size']} tokens")
        ax.set(title=f"router ({set_name})", xlabel="words retrieved (k x median words per chunk)")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Recall")
    axes[1].legend(fontsize=8)
    fig.tight_layout()
    files.append(out_dir / "retrieval_grid_chunk_budget.png")
    fig.savefig(files[-1], dpi=120)
    plt.close(fig)

    # cost vs quality: dense recall@10 (eval) against the time to embed the corpus
    sub = metrics[(metrics["set"] == "eval") & (metrics["strategy"] == "dense")].merge(info, on="variant")
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.scatter(sub["embed_s"], sub["recall@10"])
    for _, r in sub.iterrows():
        ax.annotate(r["variant"], (r["embed_s"], r["recall@10"]), fontsize=8, xytext=(4, 4), textcoords="offset points")
    ax.set(xlabel="seconds to embed the corpus (CPU)", ylabel="dense Recall@10 (eval)",
           title="Embedding cost vs recall")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    files.append(out_dir / "retrieval_grid_cost.png")
    fig.savefig(files[-1], dpi=120)
    plt.close(fig)
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieval grid (embedding model, index, chunk size, k)")
    parser.add_argument("--only", nargs="*", help="run only these variants")
    parser.add_argument("--variant", help=argparse.SUPPRESS)       # internal: child mode
    parser.add_argument("--plots-only", action="store_true")
    args = parser.parse_args()
    if args.variant:
        run_variant(args.variant)
        return

    all_variants = variants()
    if not args.plots_only:
        chosen = args.only or list(all_variants)
        for name in chosen:
            overrides = all_variants[name]
            config_path = write_config(name, overrides)
            if needs_new_db(overrides):
                log.info("=== %s: building a new database (%s)", name, overrides)
                (GRID_DIR / name / "db_build_s.txt").write_text(str(build_db(config_path)))
            log.info("=== %s: index + evaluation", name)
            env = dict(os.environ, **{CONFIG_ENV_VAR: str(config_path)})
            subprocess.run([sys.executable, "-m", "experiments.retrieval_grid", "--variant", name],
                           cwd=PROJECT_ROOT, env=env, check=True)

    info, metrics = collect()
    out = cfg.path("results_dir")
    wide = metrics.merge(info, on="variant")
    wide.to_csv(out / "retrieval_grid.csv", index=False)
    (out / "retrieval_grid.json").write_text(json.dumps({
        "generated": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", "config_hash": cfg.hash,
        "variants": {n: o for n, o in all_variants.items()}, "info": info.to_dict(orient="records")},
        indent=2), encoding="utf-8")
    for f in plots(info, metrics):
        log.info("plot: %s", f)
    cols = ["variant", "set", "strategy", "recall@5", "recall@10", "recall@20", "mrr"]
    print(metrics[metrics["strategy"].isin(["dense", "router"])][cols].to_string(index=False))
    print(info.to_string(index=False))


if __name__ == "__main__":
    main()

"""LLM grid (master prompt, Section G): model size and context length vs answer quality and speed.

Runs (from experiments.llm_grid in the config):
  model size      qwen2.5 0.5B / 1.5B / 3B instruct, each with the configured context (5 passages)
  context length  the 3B model with 3 and 8 passages as well
  no LLM          extractive mode (quoted evidence), as a floor: same evidence, nothing generated

Every run answers the DEV questions (used to choose) and a fixed 20-question EVAL subset (reported):
3 questions per answerable category + 2 unanswerable, drawn with the project seed. One attempt per
question (no retries), so the numbers describe the model, not the retry loop. Each answer is checked
by the verifier and scored with eval/answer_metrics.py.

Rows are saved as they finish (results/llm_grid_per_query.csv), and a rerun skips the rows that are
already there, so a long run can be stopped and resumed. Use --fresh to start over.

Run:  python -m experiments.llm_grid                (about 1 h on the laptop; Ollama must run, app closed)
      python -m experiments.llm_grid --summary-only (tables and plot from the saved rows)
"""
from __future__ import annotations

import argparse
import json
import random
import time
from datetime import datetime, timezone

import pandas as pd

from eval.answer_metrics import answer_scores
from eval.run_retrieval import load_queries
from src.utils.config import load_config
from src.utils.logging_setup import get_logger
from src.utils.profiling import percentile, rss_mb

log = get_logger(__name__)
cfg = load_config()
G = cfg["experiments"]["llm_grid"]
L = cfg["llm"]
OUT = cfg.path("results_dir")
ROWS_FILE = OUT / "llm_grid_per_query.csv"
METRICS = ["numeric_recall", "numeric_em", "token_f1", "faithfulness", "citation_recall", "citation_precision"]
# fixed column order: rows are appended one by one, and an answer without claims (or an error)
# has fewer fields, so every row is written with exactly these columns (missing ones stay empty)
COLUMNS = ["run", "model", "context", "set", "id", "category", "answerable", "abstained", *METRICS,
           "n_claims", "generate_s", "verify_s", "llm_s", "prompt_tokens", "completion_tokens",
           "tokens_per_s", "context_overflow", "rss_mb", "error", "answer"]


def runs() -> list[dict]:
    """The grid: each model with the default context, the context values with the default model."""
    out = [{"run": f"{m['label']}_ctx{L['context_passages']}", "model": m["name"], "context": L["context_passages"]}
           for m in G["models"]]
    default = next(m for m in G["models"] if m["name"] == L["model"])
    out += [{"run": f"{default['label']}_ctx{c}", "model": default["name"], "context": c}
            for c in G["contexts"] if c != L["context_passages"]]
    if G["include_extractive"]:
        out.append({"run": f"extractive_ctx{L['context_passages']}", "model": "none", "context": L["context_passages"]})
    return out


def question_sets() -> dict[str, list[dict]]:
    """All dev questions, and the stratified 20-question eval subset (same subset every run)."""
    rng = random.Random(cfg["project"]["seed"])
    eval_q = load_queries(cfg["eval"]["queries"])
    subset = []
    for category in sorted({q["category"] for q in eval_q}):
        pool = [q for q in eval_q if q["category"] == category]
        n = G["eval_unanswerable"] if category == "unanswerable" else G["eval_per_category"]
        subset += rng.sample(pool, min(n, len(pool)))
    return {"dev": load_queries(cfg["eval"]["dev"]["queries"]), "eval": sorted(subset, key=lambda q: q["id"])}


def answer_rows(fresh: bool) -> None:
    from src.llm.generate import generate
    from src.llm.providers import get_provider
    from src.nlu.nli import NLI
    from src.retrieval.search import Retriever
    from src.verification import verifier as verifier_module
    from src.verification.verifier import verify

    done = set()
    if ROWS_FILE.exists() and not fresh:
        old = pd.read_csv(ROWS_FILE)
        done = set(zip(old["run"], old["set"], old["id"]))
    elif ROWS_FILE.exists():
        ROWS_FILE.unlink()
    retriever, nli = Retriever(), NLI()
    sets = question_sets()
    try:
        for r in runs():
            provider = None if r["model"] == "none" else get_provider("ollama", r["model"])
            if r["model"] != "none" and provider is None:
                raise RuntimeError("Ollama is not running: start it, then rerun (finished rows are kept)")
            if provider and not all((r["run"], s, q["id"]) in done for s, qs in sets.items() for q in qs):
                provider.reset()             # empty Ollama prompt cache: runs of the same model share prompt starts
            for set_name, questions in sets.items():
                for q in questions:
                    if (r["run"], set_name, q["id"]) in done:
                        continue
                    verifier_module._NLI_CACHE.clear()   # each answer pays its own NLI time
                    start = time.perf_counter()
                    try:
                        ans = generate(q["query"], retriever, provider, k=r["context"])
                        gen_s = time.perf_counter() - start
                        v_start = time.perf_counter()
                        v = verify(ans, nli, retriever.conn)
                        row = {**answer_scores(ans.text, v, q), "error": ""}
                        verify_s = time.perf_counter() - v_start
                    except Exception as err:                  # recorded, not hidden
                        log.exception("%s %s failed", r["run"], q["id"])
                        ans, gen_s, verify_s, row = None, time.perf_counter() - start, 0.0, {"error": repr(err)}
                    llm = ans.llm if ans else None
                    row.update({"run": r["run"], "model": r["model"], "context": r["context"], "set": set_name,
                                "id": q["id"], "category": q["category"], "answerable": q["answerable"],
                                "generate_s": round(gen_s, 2), "verify_s": round(verify_s, 2),
                                "llm_s": round(llm.seconds, 2) if llm else None,
                                "prompt_tokens": llm.prompt_tokens if llm else None,
                                "completion_tokens": llm.completion_tokens if llm else None,
                                "tokens_per_s": round(llm.tokens_per_second, 1) if llm else None,
                                "context_overflow": bool(llm and llm.prompt_tokens >= L["num_ctx"]),
                                "rss_mb": rss_mb(), "answer": ans.text if ans else ""})
                    pd.DataFrame([row]).reindex(columns=COLUMNS).to_csv(
                        ROWS_FILE, mode="a", header=not ROWS_FILE.exists(), index=False)
                    log.info("%s %s %s: %.1f s", r["run"], set_name, q["id"], gen_s + verify_s)
    finally:
        retriever.close()


def summarise() -> pd.DataFrame:
    rows = pd.read_csv(ROWS_FILE)
    order = [r["run"] for r in runs()]
    out = []
    for (run, set_name), g in rows.groupby(["run", "set"]):
        ans, unans = g[g["answerable"]], g[~g["answerable"]]
        total_s = g["generate_s"] + g["verify_s"]
        item = {"run": run, "set": set_name, "model": g["model"].iloc[0], "context": int(g["context"].iloc[0]),
                "n": len(g), "errors": int(g["error"].notna().sum())}   # an empty error cell is read back as NaN
        item.update({m: round(ans[m].mean(), 3) for m in METRICS if m in ans})
        item["abstained_answerable"] = int(ans["abstained"].astype(str).eq("True").sum())   # an empty cell is not True
        item["abstained_unanswerable"] = f"{int(unans['abstained'].astype(str).eq('True').sum())}/{len(unans)}"
        item.update({"answer_s_p50": round(percentile(list(total_s), 50), 1),
                     "answer_s_p95": round(percentile(list(total_s), 95), 1),
                     "llm_s_p50": round(g["llm_s"].median(), 1) if g["llm_s"].notna().any() else None,
                     "prompt_tokens_p50": g["prompt_tokens"].median() if g["prompt_tokens"].notna().any() else None,
                     "tokens_per_s_p50": round(g["tokens_per_s"].median(), 1) if g["tokens_per_s"].notna().any() else None,
                     "context_overflows": int(g["context_overflow"].sum()), "rss_mb_max": g["rss_mb"].max()})
        out.append(item)
    table = pd.DataFrame(out)
    table["order"] = table["run"].map({r: i for i, r in enumerate(order)})
    return table.sort_values(["set", "order"]).drop(columns="order")


def plot(table: pd.DataFrame) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, set_name in zip(axes, ("dev", "eval")):
        sub = table[table["set"] == set_name]
        ax.scatter(sub["answer_s_p50"], sub["numeric_recall"])
        for _, r in sub.iterrows():
            ax.annotate(r["run"], (r["answer_s_p50"], r["numeric_recall"]), fontsize=8,
                        xytext=(4, 4), textcoords="offset points")
        ax.set(title=f"LLM grid ({set_name})", xlabel="seconds per answer, p50 (generate + verify)")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("numeric recall (answerable questions)")
    fig.tight_layout()
    (OUT / "plots").mkdir(exist_ok=True)
    fig.savefig(OUT / "plots" / "llm_grid.png", dpi=120)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="LLM size and context-length grid")
    parser.add_argument("--summary-only", action="store_true")
    parser.add_argument("--fresh", action="store_true", help="delete the saved rows and start over")
    args = parser.parse_args()
    if not args.summary_only:
        answer_rows(args.fresh)
    table = summarise()
    table.to_csv(OUT / "llm_grid.csv", index=False)
    (OUT / "llm_grid.json").write_text(json.dumps({
        "generated": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", "config_hash": cfg.hash,
        "runs": runs(), "eval_subset": [q["id"] for q in question_sets()["eval"]],
        "summary": table.to_dict(orient="records")}, indent=2, default=str), encoding="utf-8")
    plot(table)
    cols = ["run", "set", "numeric_recall", "token_f1", "faithfulness", "citation_recall",
            "abstained_unanswerable", "answer_s_p50", "tokens_per_s_p50", "errors"]
    print(table[cols].to_string(index=False))


if __name__ == "__main__":
    main()

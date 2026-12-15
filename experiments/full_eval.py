"""Full evaluation (master prompt, Section 4): the full system against two baselines and three
ablations on ALL eval questions (60), with answer metrics and latency per stage.

Systems (experiments.full_eval.systems in the config):
  full              router + decomposition (XBRL lookups, Python arithmetic) + LLM + verifier with retries
  bm25_rag          baseline 1: BM25 top-5 passages -> LLM, single pass, no verification
  dense_rag         baseline 2: dense top-5 passages -> LLM, single pass, no verification
  no_router         ablation: fixed hybrid retrieval (also for the retries), rest as full
  no_decomposition  ablation: no plan, so no sub-questions, no XBRL lookups, no calculations
  no_verifier       ablation: the first generated answer is shown unchecked (no retries)

Scoring (eval/answer_metrics.py): the text a USER SEES is scored against the reference answer
(for the full system that is the verified text; "abstain" counts as abstaining). The verifier
also checks every unverified answer, only to MEASURE its faithfulness; nothing is removed.

Rows are saved as they finish (results/full_eval_per_query.csv); a rerun resumes. --fresh restarts.

Run:  python -m experiments.full_eval                 (3-4 h on the laptop; Ollama running, app closed)
      python -m experiments.full_eval --only full bm25_rag
      python -m experiments.full_eval --limit 3      (smoke test: 3 questions per system, separate file)
      python -m experiments.full_eval --summary-only
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone

import pandas as pd

from eval.answer_metrics import answer_scores
from eval.run_retrieval import load_queries
from src.utils.config import load_config
from src.utils.logging_setup import get_logger
from src.utils.profiling import Stopwatch, percentile, rss_mb

log = get_logger(__name__)
cfg = load_config()
F = cfg["experiments"]["full_eval"]
OUT = cfg.path("results_dir")
METRICS = ["numeric_recall", "numeric_em", "token_f1", "faithfulness", "citation_recall", "citation_precision"]
STAGES = ["decompose_lookup", "retrieve", "llm", "verify"]
COLUMNS = ["system", "id", "category", "answerable", "decision", "attempts", "abstained", *METRICS, "n_claims",
           "total_s", *[f"{s}_s" for s in STAGES], "prompt_tokens", "rss_mb", "error", "answer"]


def rows_file(limit: int | None):
    return OUT / ("full_eval_smoke_per_query.csv" if limit else "full_eval_per_query.csv")


def run_one(system: dict, q: dict, retriever, nli, provider) -> dict:
    from src.llm.generate import generate
    from src.verification import verifier
    from src.verification.verifier import answer_verified, verify

    verifier._NLI_CACHE.clear()          # every question pays its own NLI time (no carry-over between systems)

    sw = Stopwatch()
    start = time.perf_counter()
    if system["verify"]:
        final = answer_verified(q["query"], retriever, nli, provider, strategy=system["strategy"],
                                decompose=system["decompose"], stopwatch=sw)
        shown, v, n_attempts = final.text, final.chosen, len(final.attempts)
        decision = final.decision
        prompt_tokens = sum(a.answer.llm.prompt_tokens for a in final.attempts if a.answer.llm)
        row = answer_scores(shown, v, q)
        row["abstained"] = decision == "abstain"            # what the user sees
    else:
        ans = generate(q["query"], retriever, provider, k=system.get("k"), strategy=system["strategy"],
                       decompose=system["decompose"], stopwatch=sw)
        total_without_check = time.perf_counter() - start
        v = verify(ans, nli, retriever.conn)                 # measurement only: nothing is removed
        shown, n_attempts, decision = ans.text, 1, "unverified"
        prompt_tokens = ans.llm.prompt_tokens if ans.llm else None
        row = answer_scores(shown, v, q)
    total = time.perf_counter() - start
    if not system["verify"]:
        total = total_without_check                          # the user does not wait for the measurement
    times = {f"{s}_s": round(sum(sw.times.get(s, [])), 2) for s in STAGES}
    if not system["verify"]:
        times["verify_s"] = 0.0
    row.update({"decision": decision, "attempts": n_attempts, "total_s": round(total, 2), **times,
                "prompt_tokens": prompt_tokens, "answer": shown, "error": ""})
    return row


def drop_error_rows(path) -> int:
    """Remove the rows that failed (e.g. out of memory), so a resume runs those questions again."""
    rows = pd.read_csv(path)
    failed = rows["error"].notna()
    rows[~failed].reindex(columns=COLUMNS).to_csv(path, index=False)
    return int(failed.sum())


def answer_rows(only: list[str] | None, limit: int | None, fresh: bool) -> None:
    from src.llm.providers import get_provider
    from src.nlu.nli import NLI
    from src.retrieval.search import Retriever

    path = rows_file(limit)
    if fresh and path.exists():
        path.unlink()
    done = set()
    if path.exists():
        old = pd.read_csv(path)
        done = set(zip(old["system"], old["id"]))
    provider = get_provider()
    if provider is None:
        raise RuntimeError("Ollama is not running: start it, then rerun (finished rows are kept)")
    retriever, nli = Retriever(), NLI()
    questions = load_queries(cfg["eval"]["queries"])[:limit] if limit else load_queries(cfg["eval"]["queries"])
    try:
        for name, system in F["systems"].items():
            if only and name not in only:
                continue
            if all((name, q["id"]) in done for q in questions):
                continue
            provider.reset()                 # empty Ollama prompt cache: no system reuses another one's prompts
            for q in questions:
                if (name, q["id"]) in done:
                    continue
                try:
                    row = run_one(system, q, retriever, nli, provider)
                except Exception as err:                    # recorded, not hidden
                    log.exception("%s %s failed", name, q["id"])
                    row = {"error": repr(err)}
                row.update({"system": name, "id": q["id"], "category": q["category"],
                            "answerable": q["answerable"], "rss_mb": rss_mb()})
                pd.DataFrame([row]).reindex(columns=COLUMNS).to_csv(path, mode="a", header=not path.exists(),
                                                                    index=False)
                log.info("%s %s: %s, %.1f s", name, q["id"], row.get("decision"), row.get("total_s") or 0)
    finally:
        retriever.close()


def summarise(limit: int | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = pd.read_csv(rows_file(limit))
    rows["abstained"] = rows["abstained"].astype(str).eq("True")   # an empty cell is not True
    order = list(F["systems"])
    overall, by_cat = [], []
    for name, g in rows.groupby("system"):
        ans, unans = g[g["answerable"]], g[~g["answerable"]]
        item = {"system": name, "n": len(g), "errors": int(g["error"].notna().sum())}
        item.update({m: round(ans[m].mean(), 3) for m in METRICS})
        item["answered_answerable"] = f"{int((~ans['abstained']).sum())}/{len(ans)}"
        item["abstained_unanswerable"] = f"{int(unans['abstained'].sum())}/{len(unans)}"
        n_correct = int(unans["abstained"].sum()) + int((~ans["abstained"]).sum())
        item["abstention_accuracy"] = round(n_correct / len(g), 3)
        item["retried"] = int((g["attempts"] > 1).sum())
        for col in ["total_s", *[f"{s}_s" for s in STAGES]]:
            values = list(g[col].dropna())
            item[f"{col}_p50"] = round(percentile(values, 50), 2)
            item[f"{col}_p95"] = round(percentile(values, 95), 2)
        item["rss_mb_max"] = g["rss_mb"].max()
        overall.append(item)
        for cat, c in ans.groupby("category"):
            by_cat.append({"system": name, "category": cat, "n": len(c),
                           **{m: round(c[m].mean(), 3) for m in METRICS},
                           "abstained": int(c["abstained"].sum())})
    rank = {n: i for i, n in enumerate(order)}
    overall = pd.DataFrame(overall).sort_values("system", key=lambda s: s.map(rank))
    by_cat = pd.DataFrame(by_cat).sort_values(["category", "system"], key=lambda s: s.map(rank) if s.name == "system" else s)
    return overall, by_cat


def plot(overall: pd.DataFrame) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    metrics = ["numeric_recall", "token_f1", "faithfulness", "citation_recall"]
    # plot only systems that answered every question; a partial run (e.g. 6 of 60) is not comparable
    overall = overall[overall["n"] == overall["n"].max()]
    fig, ax = plt.subplots(figsize=(10, 4))
    width = 0.8 / len(overall)
    for i, (_, r) in enumerate(overall.iterrows()):
        ax.bar([m + i * width for m in range(len(metrics))], [r[m] for m in metrics], width, label=r["system"])
    ax.set_xticks([m + 0.4 - width / 2 for m in range(len(metrics))], metrics)
    ax.set(ylabel="mean over answerable eval questions", title="Full system vs baselines and ablations")
    ax.legend(fontsize=8, ncol=3)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    (OUT / "plots").mkdir(exist_ok=True)
    fig.savefig(OUT / "plots" / "full_eval.png", dpi=120)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Full system vs baselines and ablations")
    parser.add_argument("--only", nargs="*", help="run only these systems")
    parser.add_argument("--limit", type=int, help="first N questions only (smoke test, separate file)")
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--summary-only", action="store_true")
    parser.add_argument("--retry-errors", action="store_true", help="run the failed questions again")
    args = parser.parse_args()
    if args.retry_errors:
        log.info("dropped %d failed rows; they run again now", drop_error_rows(rows_file(args.limit)))
    if not args.summary_only:
        answer_rows(args.only, args.limit, args.fresh)
    overall, by_cat = summarise(args.limit)
    prefix = "full_eval_smoke" if args.limit else "full_eval"
    overall.to_csv(OUT / f"{prefix}.csv", index=False)
    by_cat.to_csv(OUT / f"{prefix}_by_category.csv", index=False)
    (OUT / f"{prefix}.json").write_text(json.dumps({
        "generated": f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC", "config_hash": cfg.hash,
        "llm": cfg["llm"]["model"], "systems": F["systems"], "summary": overall.to_dict(orient="records")},
        indent=2, default=str), encoding="utf-8")
    if not args.limit:
        plot(overall)
    cols = ["system", "numeric_recall", "token_f1", "faithfulness", "citation_recall", "answered_answerable",
            "abstained_unanswerable", "retried", "total_s_p50", "total_s_p95", "errors"]
    print(overall[cols].to_string(index=False))


if __name__ == "__main__":
    main()

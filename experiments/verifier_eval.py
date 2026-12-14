"""Evaluate the verifier on its own (master prompt, Section F), separately from the answers.

Part 1, claim-evidence pairs (eval/verifier_pairs*.jsonl, built by eval.build_verifier_pairs):
  every claim is checked against its gold evidence with verifier.check_claim (citation + numeric +
  NLI). The task is to DETECT UNSUPPORTED claims, so "unsupported" is the positive class:
    precision  of the claims the verifier rejects, how many really are unsupported
    recall     of the unsupported claims, how many the verifier rejects (per perturbation type too)
    F1, accuracy, and the share of supported claims wrongly rejected
  --set dev:  a small grid over the NLI thresholds on the DEV pairs (tuning)
  --set eval: the configured thresholds on the EVAL pairs, once (final numbers)

Part 2, abstention (--abstention): the full pipeline (generate + verify + retries) on the 5
  unanswerable eval questions, plus 5 answerable exact questions as a control.

Run: python -m experiments.verifier_eval --set dev
     python -m experiments.verifier_eval --set eval
     python -m experiments.verifier_eval --abstention
"""
from __future__ import annotations

import argparse
import itertools
import json
import time

import pandas as pd

from src.llm.generate import Evidence
from src.nlu.nli import NLI
from src.retrieval.search import Retriever
from src.storage.db import connect
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger
from src.verification import verifier
from src.verification.verifier import answer_verified, check_claim

log = get_logger(__name__)
cfg = load_config()
RESULTS = cfg.path("results_dir")
PAIR_FILES = {"dev": "verifier_pairs_dev.jsonl", "eval": "verifier_pairs.jsonl"}
GRID = {"nli_entail_threshold": [0.3, 0.5, 0.7], "nli_contradiction_threshold": [0.5, 0.9]}


def gold_evidence(conn, chunk_ids: list[int]) -> list[Evidence]:
    items = []
    for i, cid in enumerate(chunk_ids, start=1):
        row = conn.execute("SELECT text, ticker, form, fiscal_period FROM chunk_view WHERE chunk_id = ?",
                           (cid,)).fetchone()
        items.append(Evidence(i, "passage", " ".join(row["text"].split()),
                              f"chunk {cid}: {row['ticker']} {row['form']} {row['fiscal_period']}", chunk_id=cid))
    return items


def run_pairs(pairs, conn, nli) -> pd.DataFrame:
    rows = []
    for p in pairs:
        evidence = gold_evidence(conn, p["chunks"])
        c = check_claim(p["claim"], [e.id for e in evidence], evidence, nli, conn)
        rows.append({"id": p["id"], "type": p["type"], "label": p["label"], "status": c.status,
                     "predicted": "supported" if c.supported else "unsupported",
                     "entailment": round(c.entailment, 3), "contradiction": round(c.contradiction, 3),
                     "numbers_unmatched": "; ".join(c.unmatched_numbers), "claim": p["claim"]})
    return pd.DataFrame(rows)


def scores(df: pd.DataFrame) -> dict:
    tp = ((df.predicted == "unsupported") & (df.label == "unsupported")).sum()
    fp = ((df.predicted == "unsupported") & (df.label == "supported")).sum()
    fn = ((df.predicted == "supported") & (df.label == "unsupported")).sum()
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    out = {"n": len(df), "precision": round(precision, 3), "recall": round(recall, 3),
           "f1": round(2 * precision * recall / (precision + recall), 3) if precision + recall else 0.0,
           "accuracy": round((df.predicted == df.label).mean(), 3),
           "supported_rejected": round((df[df.label == "supported"].predicted == "unsupported").mean(), 3)}
    for t in sorted(set(df.type) - {"supported"}):
        out[f"recall_{t}"] = round((df[df.type == t].predicted == "unsupported").mean(), 3)
    return out


def pairs_mode(set_name: str) -> None:
    pairs = [json.loads(line) for line in
             (PROJECT_ROOT / "eval" / PAIR_FILES[set_name]).read_text(encoding="utf-8").splitlines()]
    conn, nli = connect(), NLI()
    try:
        if set_name == "dev":                        # tuning: every grid point on the dev pairs
            grid_rows, saved = [], dict(verifier.V)
            for entail, contra in itertools.product(*GRID.values()):
                verifier.V.update(nli_entail_threshold=entail, nli_contradiction_threshold=contra)
                grid_rows.append({"nli_entail_threshold": entail, "nli_contradiction_threshold": contra,
                                  **scores(run_pairs(pairs, conn, nli))})
            verifier.V.clear()
            verifier.V.update(saved)
            grid = pd.DataFrame(grid_rows)
            grid.to_csv(RESULTS / "verifier_grid_dev.csv", index=False)
            print(grid.to_string(index=False))
        start = time.perf_counter()
        df = run_pairs(pairs, conn, nli)             # the configured thresholds
        seconds = time.perf_counter() - start
    finally:
        conn.close()
    suffix = "" if set_name == "eval" else "_dev"
    df.to_csv(RESULTS / f"verifier_pairs_results{suffix}.csv", index=False)
    summary = {"set": set_name, "thresholds": {k: cfg["verification"][k] for k in GRID},
               "seconds_per_pair": round(seconds / len(df), 2), **scores(df)}
    (RESULTS / f"verifier_eval{suffix}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


def abstention_mode() -> None:
    entries = [json.loads(line) for line in
               (PROJECT_ROOT / "eval" / "queries.jsonl").read_text(encoding="utf-8").splitlines()]
    chosen = [e for e in entries if e["category"] == "unanswerable"] + \
             [e for e in entries if e["category"] == "exact"][:5]
    nli, r, rows = NLI(), Retriever(), []
    try:
        for e in chosen:
            start = time.perf_counter()
            try:
                final = answer_verified(e["query"], r, nli)
                decision, retries, shown = final.decision, final.retries, final.text
            except Exception as err:          # e.g. an Ollama time-out: recorded, not hidden
                log.exception("%s failed", e["id"])
                decision, retries, shown = "error", None, f"{type(err).__name__}: {err}"
            rows.append({"id": e["id"], "answerable": e["category"] != "unanswerable", "decision": decision,
                         "retries": retries, "seconds": round(time.perf_counter() - start, 1), "shown": shown})
            print(rows[-1])
    finally:
        r.close()
    df = pd.DataFrame(rows)
    df["correct"] = (df.decision == "abstain") != df.answerable
    df.to_csv(RESULTS / "verifier_abstention.csv", index=False)
    summary = {"unanswerable_abstained": int((~df.answerable & (df.decision == "abstain")).sum()),
               "unanswerable": int((~df.answerable).sum()),
               "answerable_not_abstained": int((df.answerable & (df.decision != "abstain")).sum()),
               "answerable": int(df.answerable.sum()), "abstention_accuracy": round(df.correct.mean(), 3)}
    (RESULTS / "verifier_abstention.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", choices=list(PAIR_FILES))
    parser.add_argument("--abstention", action="store_true")
    args = parser.parse_args()
    if args.abstention:
        abstention_mode()
    else:
        pairs_mode(args.set or "dev")

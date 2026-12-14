"""Draw the 20 verifier pairs the student spot-checks (master prompt, Section F).

The labels of eval/verifier_pairs.jsonl are known by construction, but the claims were drafted by
the AI and the wrong versions were made by code, so a person checks a random sample: is the label
right for the claim and the gold evidence? (Not: did the verifier get it right.)

Writes eval/verifier_spotcheck.csv with empty `label_correct` (y/n) and `note` columns. A file that
already has labels is never overwritten (a _new.csv is written instead).
Run: python -m eval.verifier_spotcheck
"""
from __future__ import annotations

import json
import random

import pandas as pd

from src.storage.db import connect
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
EVAL_DIR = PROJECT_ROOT / "eval"
N = 20


def main() -> None:
    pairs = [json.loads(line) for line in (EVAL_DIR / "verifier_pairs.jsonl").read_text(encoding="utf-8").splitlines()]
    queries = {q["id"]: q for q in (json.loads(line) for line in
                                    (EVAL_DIR / "queries.jsonl").read_text(encoding="utf-8").splitlines())}
    sample = random.Random(cfg["project"]["seed"]).sample(pairs, N)
    conn = connect()
    rows = []
    try:
        for p in sample:
            q = queries[p["query_id"]]
            where = []
            for cid in p["chunks"]:
                r = conn.execute("SELECT ticker, form, fiscal_period FROM chunk_view WHERE chunk_id = ?", (cid,)).fetchone()
                where.append(f"chunk {cid} ({r['ticker']} {r['form']} {r['fiscal_period']})")
            rows.append({"pair_id": p["id"], "label": p["label"], "type": p["type"], "claim": p["claim"],
                         "question": q["query"], "reference_answer": q["reference_answer"],
                         "gold_snippets": " || ".join(ev["snippet"] for ev in q["evidence"]),
                         "evidence_chunks": "; ".join(where), "label_correct": "", "note": ""})
    finally:
        conn.close()
    out = EVAL_DIR / "verifier_spotcheck.csv"
    if out.exists() and pd.read_csv(out, dtype=str, keep_default_na=False)["label_correct"].str.strip().any():
        out = out.with_name("verifier_spotcheck_new.csv")
        log.warning("verifier_spotcheck.csv already has labels; writing %s instead", out.name)
    pd.DataFrame(rows).to_csv(out, index=False, encoding="utf-8")
    log.info("wrote %s (%d pairs: %s)", out, N, pd.DataFrame(rows)["type"].value_counts().to_dict())


if __name__ == "__main__":
    main()

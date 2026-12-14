"""Extract all text and table claims (every company and key metric) and draw a random sample for a manual check.

Writes:
  results/claims_stats.json   counts per company/metric: periods resolved, scopes found
  results/claims_sample.csv   a random sample (seed from the config) with an empty `correct` column:
                              is the claim's period, scope and value right for its sentence?
Run: python -m experiments.claims_sample
A rerun never overwrites a sample that already has labels (writes claims_sample_new.csv instead).
"""
from __future__ import annotations

import json
import random
from collections import Counter

import pandas as pd

from src.reasoning.claims import claims_from_tables, claims_from_text
from src.storage.db import connect
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
SAMPLE_SIZE = 30


def main() -> None:
    conn = connect()
    try:
        claims = [c for co in cfg["companies"] for metric in cfg["xbrl"]["key_metrics"]
                  for c in claims_from_text(conn, co["ticker"], metric, kinds=("level",))
                  + claims_from_tables(conn, co["ticker"], metric)]
    finally:
        conn.close()
    stats = {
        "n_claims": len(claims),
        "n_table_claims": sum(1 for c in claims if "(table)" in c.source.ref),
        "per_company_metric": dict(Counter(f"{c.entity} {c.metric}" for c in claims)),
        "period_unknown": sum(1 for c in claims if not c.period),
        "scopes": dict(Counter(c.scope for c in claims).most_common()),
        "period_notes": dict(Counter(c.period_note.split(":")[0] for c in claims).most_common()),
        "config_hash": cfg.hash,
    }
    out = cfg.path("results_dir")
    (out / "claims_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    random.seed(cfg["project"]["seed"])
    sample = random.sample(claims, min(SAMPLE_SIZE, len(claims)))
    df = pd.DataFrame([{"entity": c.entity, "metric": c.metric, "period": c.period, "value": c.value,
                        "scope": c.scope, "source": c.source.cite(), "period_note": c.period_note,
                        "sentence": c.source.text[:400], "correct": "", "note": ""} for c in sample])
    path = out / "claims_sample.csv"
    if path.exists() and pd.read_csv(path, dtype=str).get("correct", pd.Series(dtype=str)).fillna("").str.strip().any():
        path = path.with_name("claims_sample_new.csv")
        log.warning("claims_sample.csv already has labels; writing %s instead", path.name)
    df.to_csv(path, index=False, encoding="utf-8")
    print(json.dumps({k: v for k, v in stats.items() if k != "per_company_metric"}, indent=2))
    log.info("wrote %s (%d claims)", path, len(df))


if __name__ == "__main__":
    main()

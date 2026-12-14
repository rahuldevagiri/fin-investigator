"""Decompose every multi-hop query of the eval and dev sets and write the plans for a manual check.

Automatic checks per query (no gold sub-questions exist, so these are necessary, not sufficient):
  - companies_ok: every company in the gold evidence is in the plan
  - multi_step:   the plan has at least 2 sub-questions
  - xbrl_ready:   every sub-question has a metric (so its number can come from XBRL)
The `correct` column is left empty for the student: is this the right set of sub-questions?

Run: python -m experiments.decomposition_check   -> results/decomposition_plans.csv
NOTE: the decomposition rules were written while the eval multi-hop questions were visible, so
the eval rows are optimistic; the dev rows (d-m01..d-m03) are the fairer test.
"""
from __future__ import annotations

import json

import pandas as pd

from src.reasoning.decompose import decompose
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
E = cfg["eval"]


def load(path: str) -> list[dict]:
    with (PROJECT_ROOT / path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> None:
    rows = []
    for set_name, path in (("eval", E["queries"]), ("dev", E["dev"]["queries"])):
        for q in load(path):
            if q["category"] != "multi_hop":
                continue
            plan = decompose(q["query"])
            gold_companies = {ev["ticker"] for ev in q["evidence"]}
            plan_companies = {s.ticker for s in plan.sub_questions}
            rows.append({
                "set": set_name, "id": q["id"], "query": q["query"],
                "operations": " + ".join(plan.operations) or "lookup",
                "ratio": " / ".join(plan.ratio) if plan.ratio else "",
                "n_sub": len(plan.sub_questions),
                "sub_questions": " | ".join(f"{s.ticker} {s.metric or '(text)'} {s.period.label()}"
                                            for s in plan.sub_questions),
                "notes": "; ".join(plan.notes),
                "companies_ok": gold_companies <= plan_companies,
                "multi_step": plan.is_multi_step,
                "xbrl_ready": bool(plan.sub_questions) and all(s.metric for s in plan.sub_questions),
                "correct": "", "student_note": "",
            })
    df = pd.DataFrame(rows)
    out = cfg.path("results_dir") / "decomposition_plans.csv"
    if out.exists() and pd.read_csv(out, dtype=str).get("correct", pd.Series(dtype=str)).fillna("").str.strip().any():
        out = out.with_name("decomposition_plans_new.csv")          # never overwrite the student's labels
        log.warning("decomposition_plans.csv already has labels; writing %s instead", out.name)
    df.to_csv(out, index=False, encoding="utf-8")
    summary = df.groupby("set")[["companies_ok", "multi_step", "xbrl_ready"]].sum()
    summary["n"] = df.groupby("set").size()
    print(summary.to_string())
    log.info("wrote %s", out)


if __name__ == "__main__":
    main()

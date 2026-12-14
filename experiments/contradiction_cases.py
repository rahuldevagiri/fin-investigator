"""Run the contradiction checks on the contradiction / trap questions of the eval and dev sets.

Each case states what the eval reference answer says the explanation is (`expected`), and the
script reports which labels the checks gave. Saved to results/contradiction_cases.json.

Run: python -m experiments.contradiction_cases
NOTE: the checks were written while these questions were visible (they are the reason the
checks exist), so this shows that the checks work on them, not how well they generalise.
"""
from __future__ import annotations

import json
from collections import Counter

from src.reasoning.claims import Claim, Source
from src.reasoning.contradictions import check_assertion, check_period, period_length_note, text_compare
from src.storage.db import connect
from src.utils.config import load_config

cfg = load_config()

# Two sentences about the Activision Blizzard price (eval c01), verbatim from the MSFT 10-K FY2023
# (doc 11) and the MSFT 10-K FY2024 (doc 21)
ACTIVISION_AGREEMENT = ('On January 18, 2022, we entered into a definitive agreement to acquire Activision Blizzard, '
                        'Inc. ("Activision Blizzard") for $95.00 per share in an all-cash transaction valued at '
                        "$68.7 billion, inclusive of Activision Blizzard's net cash.")
ACTIVISION_COMPLETION = ('On October 13, 2023, we completed our acquisition of Activision Blizzard, Inc. ("Activision '
                         'Blizzard") for a total purchase price of $75.4 billion, consisting primarily of cash.')

def summarise(comparisons) -> dict:
    return {"labels": dict(Counter(c.label for c in comparisons)),
            "pairs": [{"label": c.label, "a": c.a.describe(), "b": c.b.describe(), "why": c.explanation}
                      for c in comparisons]}


def main() -> None:
    conn = connect()
    results = {}
    try:
        ref, comps = check_period(conn, "NVDA", "eps_diluted", "FY2024")
        results["c02 NVIDIA diluted EPS FY2024"] = {
            "expected": "scope (non-GAAP $12.96) and restatement ($1.19 after the stock split)",
            "reference": ref.describe(), **summarise(comps)}

        ref, comps = check_period(conn, "AAPL", "revenue", "FY2023")
        results["c03 Apple revenue FY2023"] = {
            "expected": "consistent; terminology (net sales = revenue)", "reference": ref.describe(),
            **summarise(comps)}

        asserted = Claim("MSFT", "revenue", "FY2024", 105.4e9, "USD", "consolidated", "level", 0.1e9,
                         Source("question", "MSFT", "", "", "", "question c04",
                                "Was Microsoft's revenue $105.4 billion in fiscal 2024?"))
        ref, comps = check_assertion(conn, asserted)
        results["c04 Microsoft revenue $105.4 billion FY2024?"] = {
            "expected": "entity: $105.4 billion is the Intelligent Cloud segment", "reference": ref.describe(),
            **summarise(comps)}

        results["c05 Apple FY2023 vs FY2022 like-for-like?"] = {
            "expected": "period: FY2023 had 53 weeks, FY2022 52",
            "period_note": period_length_note("AAPL", "FY2023", "FY2022")}

        ref, comps = check_period(conn, "MSFT", "revenue", "FY2022")
        results["extra: Microsoft segment revenue FY2022 (recast)"] = {
            "expected": "restatement: segment revenue recast in the FY2023 10-K", "reference": ref.describe(),
            **summarise(comps)}
    finally:
        conn.close()

    # corpus-wide scan: every company x key metric x fiscal year, all claims vs the reference
    conn = connect()
    scan, genuine = Counter(), []
    try:
        for co in cfg["companies"]:
            for metric in cfg["xbrl"]["key_metrics"]:
                for fy in cfg["fiscal_years"]:
                    _, comps = check_period(conn, co["ticker"], metric, f"FY{fy}")
                    scan.update(c.label for c in comps)
                    genuine += [{"a": c.a.describe(), "b": c.b.describe(), "text": c.b.source.text[:200]}
                                for c in comps if c.label == "genuine"]
    finally:
        conn.close()
    results["scan: all companies x key metrics x FY2022-FY2024"] = {
        "expected": "mostly consistent / explained; genuine = to be inspected", "labels": dict(scan),
        "genuine_pairs": genuine}

    from src.nlu.nli import NLI
    tc = text_compare(NLI(), ACTIVISION_AGREEMENT, ACTIVISION_COMPLETION)
    results["c01 Activision Blizzard price (NLI on the two sentences)"] = {
        "expected": "not a contradiction: announcement value ($68.7B, Jan 2022) vs purchase price at completion "
                    "($75.4B, Oct 2023): different measure and date",
        "label": tc.label, "p_contradiction": round(tc.p_contradiction, 4), "explanation": tc.explanation}

    out = cfg.path("results_dir") / "contradiction_cases.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for name, r in results.items():
        print(f"\n=== {name}\n  expected: {r['expected']}")
        for k in ("reference", "labels", "period_note", "label", "p_contradiction", "explanation"):
            if k in r:
                print(f"  {k}: {r[k]}")
        for pair in r.get("pairs", []):
            print(f"   [{pair['label']}] {pair['b']}\n        {pair['why']}")


if __name__ == "__main__":
    main()

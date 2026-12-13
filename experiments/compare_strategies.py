"""Side-by-side comparison of retrieval strategies on a few example queries.

For each query: the top-5 chunks of bm25, dense, hybrid (fixed equal-weight RRF) and router, with
ticker, form, period, the chunk's ranks in each retriever and the start of its text, plus the
router's reasons. Output: results/strategy_comparison.md (readable; used in VIVA_NOTES).

This is a qualitative illustration, not an evaluation: the metrics on 60 verified queries come
in Phase 5/9.

Run:  python -m experiments.compare_strategies
"""
from __future__ import annotations

from datetime import datetime, timezone

from src.retrieval.search import Retriever
from src.utils.config import load_config

cfg = load_config()
QUERIES = [
    "Apple total net sales FY2023",                                     # exact line item + period
    "how much did Microsoft pay for Activision Blizzard",              # names, paraphrased wording
    "What risks does NVIDIA see from export controls to China?",      # explanatory
]
STRATEGIES = ["bm25", "dense", "hybrid", "router"]
TOP = 5


def main() -> None:
    retriever = Retriever()
    lines = ["# Retrieval strategy comparison", "",
             f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC, config {cfg.hash}. "
             f"Top {TOP} per strategy; `ranks` = position in each retriever's candidate list.", ""]
    try:
        for query in QUERIES:
            lines += [f"## {query}", ""]
            for strategy in STRATEGIES:
                res = retriever.search(query, strategy, k=TOP)
                lines += [f"**{strategy}** ({res.seconds * 1000:.0f} ms)", ""]
                if res.decision:
                    lines += [f"- why: {r.strip()}" for r in res.decision.reasons] + [""]
                lines += ["| # | chunk | doc | ranks | text |", "|---|---|---|---|---|"]
                for i, h in enumerate(res.hits, start=1):
                    text = " ".join(h.text.split())[:90].replace("|", "/")
                    boost = " (boost)" if h.boosted else ""
                    lines.append(f"| {i} | {h.chunk_id} | {h.ticker} {h.form} {h.fiscal_period}{boost} | "
                                 f"{h.ranks} | {text} |")
                lines.append("")
    finally:
        retriever.close()
    out = cfg.path("results_dir") / "strategy_comparison.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"written {out}")


if __name__ == "__main__":
    main()

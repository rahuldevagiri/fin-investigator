"""Does the order of the evidence in the prompt matter for the small LLM? (dev set only)

Two orders: numbers_first (XBRL + calculations, then passages) and numbers_last (passages, then
the numbers, nearest to the question). For the 6 dev exact and multi-hop questions, two simple
measures of the generated answer:
  - cited:     share of sentences that end with a citation [n]
  - grounded:  share of the numbers in the answer that appear in the evidence text
These are rough proxies, not the verifier (step 8.2). Run on DEV questions only, so the choice does
not use the eval set. Saved to results/prompt_order_dev.csv.

Run: python -m experiments.prompt_order_dev
"""
from __future__ import annotations

import json
import re

import pandas as pd

from src.llm import generate as G
from src.llm.providers import get_provider
from src.retrieval.search import Retriever
from src.utils.config import PROJECT_ROOT, load_config

cfg = load_config()
NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
CITE_RE = re.compile(r"\[\d+\]\W*$")


def measures(text: str, evidence) -> tuple[float, float]:
    sentences = [s for s in re.split(r"(?<=[.!?\]])\s+(?=[A-Z])|\n+", text) if s.strip()]
    cited = sum(bool(CITE_RE.search(s.strip())) for s in sentences) / max(len(sentences), 1)
    pool = " ".join(e.text for e in evidence).replace(",", "")
    without_citations = re.sub(r"\[\d+\]", "", text)
    numbers = [n.replace(",", "").rstrip(".") for n in NUMBER_RE.findall(without_citations)]
    numbers = [n for n in numbers if not re.fullmatch(r"20\d\d", n)]          # years are not checked
    grounded = sum(n in pool for n in numbers) / len(numbers) if numbers else 1.0
    return round(cited, 2), round(grounded, 2)


def main() -> None:
    dev = [json.loads(line) for line in (PROJECT_ROOT / "eval" / "dev_queries.jsonl").read_text(encoding="utf-8").splitlines()]
    questions = [(q["id"], q["query"]) for q in dev if q["category"] in ("exact", "multi_hop")]
    provider = get_provider()
    rows = []
    r = Retriever()
    try:
        for order in ("numbers_first", "numbers_last"):
            G.L["evidence_order"] = order
            for qid, q in questions:
                ans = G.generate(q, r, provider)
                cited, grounded = measures(ans.text, ans.evidence)
                rows.append({"order": order, "id": qid, "cited": cited, "grounded": grounded,
                             "seconds": round(ans.llm.seconds, 1), "answer": ans.text})
    finally:
        r.close()
    df = pd.DataFrame(rows)
    df.to_csv(cfg.path("results_dir") / "prompt_order_dev.csv", index=False)
    print(df.groupby("order")[["cited", "grounded", "seconds"]].mean().round(2))
    for row in rows:
        print(f"\n[{row['order']}] {row['id']} cited={row['cited']} grounded={row['grounded']}\n  {row['answer'][:300]}")


if __name__ == "__main__":
    main()

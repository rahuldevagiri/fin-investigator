"""Keep training data and evaluation queries disjoint (master prompt C.1).

Every generated training query is embedded (bge-small, the retrieval model) together with all
evaluation queries. A training query whose cosine similarity to ANY evaluation query is above
nlu.overlap_threshold (0.85) is a near-paraphrase of a test question; it is dropped, so the
classifier is never trained on (a paraphrase of) a question it is evaluated on.

Run alone to re-check existing files:  python -m src.nlu.overlap
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.retrieval.dense import embed
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
N = cfg["nlu"]


def eval_queries() -> list[str]:
    with (PROJECT_ROOT / cfg["eval"]["queries"]).open(encoding="utf-8") as f:
        return [json.loads(line)["query"] for line in f if line.strip()]


def max_similarity(texts: list[str], others: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """For each text: the highest cosine similarity to `others`, and the index of that one."""
    a, b = embed(texts), embed(others)            # normalised, so a @ b.T is the cosine
    sims = a @ b.T
    return sims.max(axis=1), sims.argmax(axis=1)


def drop_overlaps(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split df (column 'text') into (kept, dropped); dropped rows show the eval query they resemble."""
    queries = eval_queries()
    best, which = max_similarity(df["text"].tolist(), queries)
    df = df.assign(max_eval_similarity=best.round(3), closest_eval_query=[queries[i] for i in which])
    too_close = df["max_eval_similarity"] > N["overlap_threshold"]
    # an exact (case-insensitive) copy is dropped whatever the similarity says
    too_close |= df["text"].str.lower().isin({q.lower() for q in queries})
    return df[~too_close].reset_index(drop=True), df[too_close].reset_index(drop=True)


def main() -> None:
    """Re-check the saved splits: nothing in them may be above the threshold."""
    data = PROJECT_ROOT / N["intent_data_dir"]
    for name in ("train", "val", "test"):
        df = pd.read_csv(data / f"intent_{name}.csv")
        kept, dropped = drop_overlaps(df[["text", "label"]])
        print(f"{name}: {len(df)} queries, {len(dropped)} above {N['overlap_threshold']}, "
              f"max similarity {kept['max_eval_similarity'].max() if len(kept) else 0:.3f}")


if __name__ == "__main__":
    main()

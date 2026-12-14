"""Shared data loading and scoring for the intent classifiers (baseline and DistilBERT).

Two test sets, reported separately:
  template_test   generated queries from templates never seen in training (data/nlu/intent_test.csv)
  eval_queries    the 55 verified evaluation queries whose category is an intent label
                  (written independently of the templates; the more realistic test)

Main metric: macro-F1 = the unweighted mean of the per-label F1 scores, so a rare label counts as
much as a frequent one.
"""
from __future__ import annotations

import json

import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix, f1_score

from src.utils.config import PROJECT_ROOT, load_config

cfg = load_config()
N = cfg["nlu"]
LABELS = N["intent_labels"]


def load_split(name: str) -> pd.DataFrame:
    """train / val / test from data/nlu/intent_<name>.csv (columns text, label)."""
    return pd.read_csv(PROJECT_ROOT / N["intent_data_dir"] / f"intent_{name}.csv")[["text", "label"]]


def load_eval_queries() -> pd.DataFrame:
    """The evaluation queries with an intent label (category mapped by config)."""
    mapping = N["eval_category_to_intent"]
    with (PROJECT_ROOT / cfg["eval"]["queries"]).open(encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return pd.DataFrame([{"id": r["id"], "text": r["query"], "label": mapping[r["category"]]}
                         for r in rows if r["category"] in mapping])


def test_sets() -> dict[str, pd.DataFrame]:
    return {"template_test": load_split("test"), "eval_queries": load_eval_queries()}


def score(gold: list[str], predicted: list[str]) -> dict:
    """Macro-F1, accuracy, per-label report and confusion matrix (rows = gold, columns = predicted)."""
    report = classification_report(gold, predicted, labels=LABELS, output_dict=True, zero_division=0)
    matrix = confusion_matrix(gold, predicted, labels=LABELS)
    return {"macro_f1": round(f1_score(gold, predicted, labels=LABELS, average="macro", zero_division=0), 4),
            "accuracy": round(report["accuracy"] if "accuracy" in report else
                              sum(g == p for g, p in zip(gold, predicted)) / len(gold), 4),
            "per_label_f1": {label: round(report[label]["f1-score"], 3) for label in LABELS},
            "confusion": pd.DataFrame(matrix, index=LABELS, columns=LABELS).to_dict(orient="index"),
            "n": len(gold)}


def errors(df: pd.DataFrame, predicted: list[str]) -> list[dict]:
    """The misclassified rows (for the failure analysis)."""
    return [{"text": t, "gold": g, "predicted": p}
            for t, g, p in zip(df["text"], df["label"], predicted) if g != p]

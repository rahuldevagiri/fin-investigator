"""Shared data loading and scoring for the intent classifiers (baseline and DistilBERT).

Two test sets, reported separately:
  template_test   generated queries from templates never seen in training (data/nlu/intent_test.csv)
  eval_queries    the 55 verified evaluation queries whose category is an intent label
                  (written independently of the templates; the more realistic test)

Two system variants:
  six_labels   the classifier predicts all 6 labels, unanswerable included
  scope_rule   the scope rule (src/nlu/scope.py) decides "unanswerable"; the classifier is trained
               on the other 5 labels and only answers for in-scope questions
Both are scored on all 6 gold labels, so the numbers are comparable.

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
CLASSIFIER_LABELS = {"six_labels": LABELS,
                     "scope_rule": [label for label in LABELS if label not in N["rule_labels"]]}
RULE_LABEL = N["rule_labels"][0]


def load_split(name: str, labels: list[str] = LABELS) -> pd.DataFrame:
    """train / val / test from data/nlu/intent_<name>.csv (columns text, label), only the given labels."""
    df = pd.read_csv(PROJECT_ROOT / N["intent_data_dir"] / f"intent_{name}.csv")[["text", "label"]]
    return df[df.label.isin(labels)].reset_index(drop=True)


def load_eval_queries() -> pd.DataFrame:
    """The evaluation queries with an intent label (category mapped by config)."""
    mapping = N["eval_category_to_intent"]
    with (PROJECT_ROOT / cfg["eval"]["queries"]).open(encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return pd.DataFrame([{"id": r["id"], "text": r["query"], "label": mapping[r["category"]]}
                         for r in rows if r["category"] in mapping])


def test_sets() -> dict[str, pd.DataFrame]:
    """Always all 6 gold labels: the full system is tested, whatever the variant."""
    return {"template_test": load_split("test"), "eval_queries": load_eval_queries()}


def apply_scope_rule(texts: list[str], predicted: list[str]) -> tuple[list[str], dict]:
    """Out-of-scope questions get the rule label; the others keep the classifier's label."""
    from src.nlu import scope            # imported here: needs spaCy, which the Colab training run does not
    checks = [scope.check(t) for t in texts]
    final = [RULE_LABEL if not c.in_scope else p for c, p in zip(checks, predicted)]
    return final, {"n_out_of_scope": sum(not c.in_scope for c in checks)}


def rule_quality(df: pd.DataFrame) -> dict:
    """How well the scope rule alone finds the unanswerable questions (precision and recall)."""
    from src.nlu import scope
    flagged = [not scope.check(t).in_scope for t in df.text]
    gold = [label == RULE_LABEL for label in df.label]
    tp = sum(f and g for f, g in zip(flagged, gold))
    return {"flagged": sum(flagged), "gold_unanswerable": sum(gold), "correct": tp,
            "precision": round(tp / sum(flagged), 3) if sum(flagged) else None,
            "recall": round(tp / sum(gold), 3) if sum(gold) else None,
            "missed": [t for t, f, g in zip(df.text, flagged, gold) if g and not f],
            "false_alarms": [t for t, f, g in zip(df.text, flagged, gold) if f and not g]}


def score(gold: list[str], predicted: list[str]) -> dict:
    """Macro-F1, accuracy, per-label report and confusion matrix (rows = gold, columns = predicted)."""
    report = classification_report(gold, predicted, labels=LABELS, output_dict=True, zero_division=0)
    matrix = confusion_matrix(gold, predicted, labels=LABELS)
    return {"macro_f1": round(f1_score(gold, predicted, labels=LABELS, average="macro", zero_division=0), 4),
            "accuracy": round(sum(g == p for g, p in zip(gold, predicted)) / len(gold), 4),
            "per_label_f1": {label: round(report[label]["f1-score"], 3) for label in LABELS},
            "confusion": pd.DataFrame(matrix, index=LABELS, columns=LABELS).to_dict(orient="index"),
            "n": len(gold)}


def errors(df: pd.DataFrame, predicted: list[str]) -> list[dict]:
    """The misclassified rows (for the failure analysis)."""
    return [{"text": t, "gold": g, "predicted": p}
            for t, g, p in zip(df["text"], df["label"], predicted) if g != p]


def evaluate(predict, variant: str) -> dict:
    """Score a predict(texts) -> labels function on both test sets, with the scope rule if the variant uses it."""
    results = {}
    for name, df in test_sets().items():
        predicted = predict(df.text.tolist())
        if variant == "scope_rule":
            predicted, info = apply_scope_rule(df.text.tolist(), predicted)
        results[name] = score(df.label.tolist(), predicted)
        results[name]["errors"] = errors(df, predicted)
        if variant == "scope_rule":
            results[name].update(info)
            results[name]["scope_rule_alone"] = rule_quality(df)
    return results

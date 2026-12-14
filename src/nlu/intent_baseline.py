"""Baseline intent classifier: TF-IDF features + logistic regression.

TF-IDF turns a query into a sparse vector of word and word-pair weights (frequent in this query,
rare in the training set = high weight). Logistic regression learns one weight per feature and
label; the label with the highest score wins. Fast, CPU-only, and fully inspectable (the top
features per label show what the model relies on), but it knows nothing about meaning: a word
never seen in training contributes nothing.

Trained twice (see src/nlu/intent_eval.py): six_labels, and scope_rule (5 labels; the scope rule
decides "unanswerable"). C (inverse regularisation strength) is chosen on the VALIDATION split;
the test sets are only used once, at the end.

Run:  python -m src.nlu.intent_baseline
Output: results/intent_baseline.json, models/intent_baseline_<variant>.joblib (gitignored)
"""
from __future__ import annotations

import json

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline

from src.nlu.intent_eval import CLASSIFIER_LABELS, evaluate, load_split
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
B = cfg["nlu"]["baseline"]


def make_model(c: float) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=tuple(B["ngram_range"]), min_df=B["min_df"],
                                  lowercase=True, sublinear_tf=True)),
        ("lr", LogisticRegression(C=c, max_iter=B["max_iter"], random_state=cfg["project"]["seed"])),
    ])


def top_features(model: Pipeline, n: int = 8) -> dict[str, list[str]]:
    """The n features with the largest weight for each label: what the model has learned."""
    names = np.array(model.named_steps["tfidf"].get_feature_names_out())
    lr = model.named_steps["lr"]
    return {label: names[np.argsort(lr.coef_[i])[-n:][::-1]].tolist() for i, label in enumerate(lr.classes_)}


def train_variant(variant: str) -> dict:
    labels = CLASSIFIER_LABELS[variant]
    train, val = load_split("train", labels), load_split("val", labels)
    val_f1 = {}
    for c in B["c_grid"]:
        model = make_model(c).fit(train.text, train.label)
        val_f1[c] = round(f1_score(val.label, model.predict(val.text), labels=labels, average="macro"), 4)
    best_c = max(val_f1, key=val_f1.get)
    log.info("%s: validation macro-F1 per C: %s -> C=%s", variant, val_f1, best_c)

    model = make_model(best_c).fit(train.text, train.label)
    joblib.dump(model, cfg.path("models_dir") / f"intent_baseline_{variant}.joblib")
    results = {"classifier_labels": labels, "best_c": best_c, "val_macro_f1_per_c": val_f1,
               "n_train": len(train), "top_features": top_features(model)}
    results.update(evaluate(lambda texts: model.predict(texts).tolist(), variant))
    for name in ("template_test", "eval_queries"):
        log.info("%s %s: macro-F1 %.3f, accuracy %.3f (n=%d)", variant, name, results[name]["macro_f1"],
                 results[name]["accuracy"], results[name]["n"])
    return results


def main() -> None:
    cfg.path("models_dir").mkdir(parents=True, exist_ok=True)
    results = {"model": "tfidf+logreg", "config_hash": cfg.hash,
               "variants": {variant: train_variant(variant) for variant in CLASSIFIER_LABELS}}
    (cfg.path("results_dir") / "intent_baseline.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

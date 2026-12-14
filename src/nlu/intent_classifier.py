"""Load the fine-tuned DistilBERT intent models and evaluate them on THIS laptop.

The models may be trained on Colab, but all reported numbers come from this script running
locally on the downloaded models, so they are reproducible on the exam machine.
Evaluates every variant whose model folder exists (six_labels, scope_rule).

Run:  python -m src.nlu.intent_classifier
Output: results/intent_distilbert.json, results/intent_comparison.csv (baseline vs DistilBERT, both variants)
"""
from __future__ import annotations

import json
import statistics
import time

import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from src.nlu.intent_eval import evaluate, test_sets
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
F = cfg["nlu"]["finetune"]
MODEL_DIRS = {"six_labels": PROJECT_ROOT / F["output_dir"], "scope_rule": PROJECT_ROOT / F["output_dir_scope_rule"]}


class IntentClassifier:
    """predict(["Who is Apple's CFO?"]) -> [("relational", 0.98)]"""

    def __init__(self, model_dir=None):
        model_dir = model_dir or MODEL_DIRS["scope_rule"]
        if not (model_dir / "config.json").exists():
            raise FileNotFoundError(f"No fine-tuned model in {model_dir}: run the Colab notebook "
                                    "(notebooks/finetune_colab.ipynb) or python -m src.nlu.intent_finetune")
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_dir).eval()
        self.labels = json.loads((model_dir / "labels.json").read_text(encoding="utf-8"))

    @torch.no_grad()
    def predict(self, texts: list[str]) -> list[tuple[str, float]]:
        enc = self.tokenizer(texts, padding=True, truncation=True, max_length=F["max_length"], return_tensors="pt")
        probs = self.model(**enc).logits.softmax(dim=-1)
        best = probs.max(dim=-1)
        return [(self.labels[i], round(float(p), 4)) for p, i in zip(best.values, best.indices)]


def latency_ms(clf: IntentClassifier) -> dict:
    """Time for one query on this CPU (what the router pays per question)."""
    clf.predict(["warm up"])
    times = []
    for text in test_sets()["eval_queries"].text:
        t = time.perf_counter()
        clf.predict([text])
        times.append((time.perf_counter() - t) * 1000)
    return {"p50": round(statistics.median(times), 1), "p95": round(sorted(times)[int(0.95 * len(times)) - 1], 1)}


def main() -> None:
    results = {"model": cfg["nlu"]["intent_model_base"] + " (fine-tuned)", "config_hash": cfg.hash, "variants": {}}
    for variant, model_dir in MODEL_DIRS.items():
        if not (model_dir / "config.json").exists():
            log.warning("%s: no model in %s, skipped", variant, model_dir)
            continue
        clf = IntentClassifier(model_dir)
        r = {"training": json.loads((model_dir / "training_log.json").read_text(encoding="utf-8"))}
        r.update(evaluate(lambda texts: [label for label, _ in clf.predict(texts)], variant))
        r["cpu_ms_per_query"] = latency_ms(clf)
        results["variants"][variant] = r
        for name in ("template_test", "eval_queries"):
            log.info("%s %s: macro-F1 %.3f, accuracy %.3f (n=%d)", variant, name, r[name]["macro_f1"],
                     r[name]["accuracy"], r[name]["n"])

    out = cfg.path("results_dir")
    (out / "intent_distilbert.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    baseline = json.loads((out / "intent_baseline.json").read_text(encoding="utf-8"))
    rows = [{"model": model, "variant": variant, "test_set": s, "macro_f1": r[s]["macro_f1"],
             "accuracy": r[s]["accuracy"], "n": r[s]["n"], **{f"f1_{k}": v for k, v in r[s]["per_label_f1"].items()}}
            for model, res in (("tfidf+logreg", baseline), ("distilbert", results))
            for variant, r in res["variants"].items() for s in ("template_test", "eval_queries")]
    table = pd.DataFrame(rows)
    table.to_csv(out / "intent_comparison.csv", index=False)
    print(table[["model", "variant", "test_set", "macro_f1", "accuracy", "n"]].to_string(index=False))


if __name__ == "__main__":
    main()

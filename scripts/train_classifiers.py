"""Train and evaluate the section and document-type classifiers; save the final models.

Evaluation (all numbers go to results/classification_report.json):
- Section classifier: train on older filings, test on the newest (config:
  section_test_periods). Whole documents stay on one side. Reported on all test chunks AND on
  "novel" test chunks only (not repeated boilerplate from a training document, MinHash check).
- Document-type classifier: leave-one-document-out. For each of the 27 documents, train on the
  other 26 and predict its type by majority vote of its chunks.
- Baseline for both: always predict the most frequent training class.
The final models are then trained on ALL documents and saved to models/ (gitignored).

Run:  python -m scripts.train_classifiers
"""
from __future__ import annotations

import csv
import json
import time
from collections import Counter

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from src.ingest.chunker import chunk_document
from src.ingest.classify import DOCTYPE_MODEL, SECTION_MODEL, make_pipeline, top_terms
from src.ingest.dedup import MinHasher, shingles
from src.ingest.loader import load_document
from src.ingest.section_labels import section_label
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger("train_classifiers")
cfg = load_config()
C = cfg["classification"]


def load_corpus() -> list[dict]:
    """One row per chunk with its document, form, period and weak section label."""
    with cfg.path("manifest").open(encoding="utf-8") as f:
        manifest = list(csv.DictReader(f))
    rows = []
    for doc_row in manifest:
        doc = load_document(doc_row["local_path"])
        for chunk in chunk_document(doc):
            if chunk.n_tokens < C["min_tokens"]:
                continue
            rows.append({"doc": doc_row["local_path"], "form": doc_row["form"],
                         "period": doc_row["fiscal_period"], "text": chunk.text,
                         "label": section_label(doc_row["form"], chunk.part, chunk.item)})
    return rows


def scores(y_true, y_pred) -> dict:
    return {"n": len(y_true), "accuracy": round(accuracy_score(y_true, y_pred), 4),
            "macro_f1": round(f1_score(y_true, y_pred, average="macro", zero_division=0), 4)}


def evaluate_sections(rows: list[dict]) -> dict:
    data = [r for r in rows if r["form"] in ("10-K", "10-Q")]
    train = [r for r in data if r["period"] not in C["section_test_periods"]]
    test = [r for r in data if r["period"] in C["section_test_periods"]]

    model = make_pipeline().fit([r["text"] for r in train], [r["label"] for r in train])
    y_true = [r["label"] for r in test]
    y_pred = list(model.predict([r["text"] for r in test]))
    majority = Counter(r["label"] for r in train).most_common(1)[0][0]

    # "Novel" test chunks: max estimated Jaccard to every training chunk below the threshold
    hasher = MinHasher()
    train_sigs = np.array([hasher.signature(shingles(r["text"])) for r in train])
    novel = []
    for r in test:
        sig = hasher.signature(shingles(r["text"]))
        novel.append(float((train_sigs == sig).mean(axis=1).max()) < C["novelty_jaccard"])
    nv_true = [t for t, n in zip(y_true, novel) if n]
    nv_pred = [p for p, n in zip(y_pred, novel) if n]

    labels = sorted(set(y_true) | set(y_pred))
    with (cfg.path("results_dir") / "section_confusion_matrix.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["true \\ predicted", *labels])
        for label, row in zip(labels, confusion_matrix(y_true, y_pred, labels=labels)):
            writer.writerow([label, *row])

    return {
        "split": f"train = all other periods ({len(train)} chunks), test = {C['section_test_periods']} ({len(test)} chunks)",
        "tfidf_logreg_all_test": scores(y_true, y_pred),
        "tfidf_logreg_novel_test_only": scores(nv_true, nv_pred),
        "majority_baseline_all_test": scores(y_true, [majority] * len(y_true)),
        "majority_class": majority,
        "per_class": classification_report(y_true, y_pred, output_dict=True, zero_division=0),
        "top_terms": top_terms(model),
    }


def evaluate_doc_types(rows: list[dict]) -> dict:
    docs = sorted({r["doc"] for r in rows})
    results = []
    for held_out in docs:
        train = [r for r in rows if r["doc"] != held_out]
        test = [r for r in rows if r["doc"] == held_out]
        model = make_pipeline().fit([r["text"] for r in train], [r["form"] for r in train])
        votes = Counter(model.predict([r["text"] for r in test]))
        predicted, n_votes = votes.most_common(1)[0]
        results.append({"doc": held_out, "true": test[0]["form"], "predicted": predicted,
                        "vote_share": round(n_votes / len(test), 3)})
    majority = Counter(r["true"] for r in results).most_common(1)[0][0]
    return {
        "method": "leave-one-document-out, majority vote of chunk predictions",
        "tfidf_logreg": scores([r["true"] for r in results], [r["predicted"] for r in results]),
        "majority_baseline": scores([r["true"] for r in results], [majority] * len(results)),
        "per_document": results,
    }


def main() -> None:
    start = time.monotonic()
    rows = load_corpus()
    log.info("%d chunks (>= %d tokens) from the manifest documents", len(rows), C["min_tokens"])
    cfg.path("results_dir").mkdir(exist_ok=True)

    report = {"label_note": "section labels are WEAK labels from SEC item headings (see src/ingest/section_labels.py)",
              "section_classifier": evaluate_sections(rows),
              "doc_type_classifier": evaluate_doc_types(rows),
              "config_hash": cfg.hash}

    # Final models: trained on everything, used by the pipeline and the Upload tab
    models_dir = cfg.path("models_dir")
    models_dir.mkdir(exist_ok=True)
    sec_rows = [r for r in rows if r["form"] in ("10-K", "10-Q")]
    joblib.dump(make_pipeline().fit([r["text"] for r in sec_rows], [r["label"] for r in sec_rows]),
                models_dir / SECTION_MODEL)
    joblib.dump(make_pipeline().fit([r["text"] for r in rows], [r["form"] for r in rows]),
                models_dir / DOCTYPE_MODEL)

    (cfg.path("results_dir") / "classification_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    s, d = report["section_classifier"], report["doc_type_classifier"]
    log.info("Section: TF-IDF+LR %s | novel only %s | majority baseline %s",
             s["tfidf_logreg_all_test"], s["tfidf_logreg_novel_test_only"], s["majority_baseline_all_test"])
    log.info("Doc type: TF-IDF+LR %s | majority baseline %s", d["tfidf_logreg"], d["majority_baseline"])
    log.info("Done in %.0f s; models saved to %s", time.monotonic() - start, models_dir)


if __name__ == "__main__":
    main()

"""Two classifiers, both TF-IDF + Logistic Regression:

1. Section classifier (chunk -> 'risk_factors', 'mdna', 'financial_statements', ...), trained on
   weak labels from the SEC item headings (src/ingest/section_labels.py).
2. Document-type classifier (chunk -> '10-K', '10-Q', '8-K', 'XBRL-FACTS'); a document's type is
   the majority vote of its chunks. Needed for uploads, which have no manifest metadata.

Why TF-IDF + Logistic Regression:
- TF-IDF turns a chunk into a sparse vector: each word (and word pair) gets weight
  tf (how often in this chunk, log-scaled) x idf (how rare across chunks). Section types have
  very distinctive vocabularies ("material weakness", "could adversely affect", "net sales").
- Logistic Regression learns one weight per term and class; it trains in seconds on a CPU and
  its weights are inspectable (we can show the top words per class in the viva).
- A transformer would be slower and is not needed for this vocabulary-driven task; the
  transformer component of the project is the fine-tuned query-intent classifier (Phase 6).
"""
from __future__ import annotations

from collections import Counter
from functools import lru_cache

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from src.utils.config import load_config

cfg = load_config()
C = cfg["classification"]

SECTION_MODEL = "section_clf.joblib"
DOCTYPE_MODEL = "doctype_clf.joblib"


def make_pipeline() -> Pipeline:
    """TF-IDF features -> Logistic Regression (class_weight balanced: rare classes count equally)."""
    return Pipeline([
        ("tfidf", TfidfVectorizer(lowercase=True, sublinear_tf=True, ngram_range=tuple(C["ngram_range"]),
                                  min_df=C["min_df"], max_features=C["max_features"])),
        ("logreg", LogisticRegression(max_iter=2000, class_weight="balanced",
                                      random_state=cfg["project"]["seed"])),
    ])


def top_terms(pipeline: Pipeline, n: int = 8) -> dict[str, list[str]]:
    """The n terms with the largest weight per class (what the model 'looks at')."""
    vocab = pipeline.named_steps["tfidf"].get_feature_names_out()
    model = pipeline.named_steps["logreg"]
    return {label: [vocab[i] for i in model.coef_[k].argsort()[::-1][:n]]
            for k, label in enumerate(model.classes_)}


@lru_cache(maxsize=2)
def load_model(name: str) -> Pipeline:
    return joblib.load(cfg.path("models_dir") / name)


def predict_sections(texts: list[str]) -> list[str]:
    """Predicted section label per chunk text."""
    return list(load_model(SECTION_MODEL).predict(texts)) if texts else []


def predict_doc_type(texts: list[str]) -> tuple[str, float]:
    """Document type by majority vote over its chunks; returns (type, share of votes)."""
    if not texts:
        return "", 0.0
    votes = Counter(load_model(DOCTYPE_MODEL).predict(texts))
    label, count = votes.most_common(1)[0]
    return label, count / len(texts)

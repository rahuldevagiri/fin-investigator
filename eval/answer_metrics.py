"""Answer-quality metrics (master prompt, Section 4), used by the LLM grid and the full evaluation.

For one answer and its eval entry:
  numeric_recall   share of the reference answer's numbers that appear in the answer (same value,
                   0.5% tolerance, "$383.3 billion" = "383,285 million"); None if the reference has none
  numeric_em       1 if every reference number appears, else 0 (None if the reference has none)
  token_f1         word overlap with the reference answer (SQuAD-style F1, citations removed)
  citation_recall  share of claims supported BY THEIR OWN citations (verifier status "supported")
  citation_precision  among claims that carry a citation, the share their citations support
  faithfulness     share of claims the verifier supports at all (cited or not)
  abstained        the model said INSUFFICIENT EVIDENCE or wrote no checkable claim

Limits: token F1 punishes correct answers worded differently from the reference, and the numeric
check only looks for the reference's numbers (an extra wrong number is caught by faithfulness).
"""
from __future__ import annotations

import re
import string
from collections import Counter

from src.verification.verifier import Verification, number_matches, numbers_in

CITATION_RE = re.compile(r"\[\d+(?:\s*,\s*\d+)*\]")
ARTICLES = {"a", "an", "the"}


def normalise(text: str) -> list[str]:
    """Lower case, citations and punctuation removed, articles dropped (as in SQuAD)."""
    text = CITATION_RE.sub(" ", text.lower())
    text = text.translate(str.maketrans({c: " " for c in string.punctuation if c not in ".,"}))
    text = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", text)        # keep "383,285" and "6.13" whole
    return [w for w in text.split() if w not in ARTICLES]


def token_f1(answer: str, reference: str) -> float:
    a, r = normalise(answer), normalise(reference)
    common = sum((Counter(a) & Counter(r)).values())
    if not a or not r or not common:
        return 0.0
    precision, recall = common / len(a), common / len(r)
    return 2 * precision * recall / (precision + recall)


def reference_numbers(reference: str):
    """The reference's numbers, one per value ("$383,285 million (about $383.3 billion)" is one)."""
    distinct = []
    for n in numbers_in(reference):
        if not number_matches(n, distinct):
            distinct.append(n)
    return distinct


def numeric_scores(answer: str, reference: str) -> tuple[float | None, int | None]:
    wanted = reference_numbers(reference)
    if not wanted:
        return None, None
    found = numbers_in(answer)
    hits = sum(number_matches(n, found) for n in wanted)
    return hits / len(wanted), int(hits == len(wanted))


def answer_scores(answer_text: str, verification: Verification | None, entry: dict) -> dict:
    """All metrics for one answer. `answer_text` is what is scored against the reference (the
    generated text, or the verified text a user sees)."""
    claims = verification.claims if verification else []
    abstained = bool(verification and (verification.abstained_by_model or not claims))
    row = {"abstained": abstained}
    if entry["answerable"]:
        row["numeric_recall"], row["numeric_em"] = numeric_scores(answer_text, entry["reference_answer"])
        row["token_f1"] = round(token_f1(answer_text, entry["reference_answer"]), 4)
    if claims:
        cited = [c for c in claims if c.cited]
        row["n_claims"] = len(claims)
        row["faithfulness"] = round(sum(c.supported for c in claims) / len(claims), 4)
        row["citation_recall"] = round(sum(c.status == "supported" for c in claims) / len(claims), 4)
        row["citation_precision"] = (round(sum(c.status == "supported" for c in cited) / len(cited), 4)
                                     if cited else None)
    return row


def _self_test() -> None:
    ref = "$383,285 million (about $383.3 billion) for fiscal year 2023, which ended September 30, 2023."
    assert len(reference_numbers(ref)) == 1, reference_numbers(ref)
    assert numeric_scores("Apple's net sales were $383.3 billion [2].", ref) == (1.0, 1)
    assert numeric_scores("Apple's net sales were $394,328 million [2].", ref) == (0.0, 0)
    assert token_f1("the cat sat [1]", "The cat sat.") == 1.0
    print("answer_metrics self-test passed")


if __name__ == "__main__":
    _self_test()

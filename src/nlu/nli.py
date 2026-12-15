"""Natural language inference (NLI): does a PREMISE (evidence text) support a HYPOTHESIS (a claim)?

Three answers: entailment (the premise supports the claim), contradiction (it says the opposite),
neutral (it says neither). Used by the contradiction checks (Phase 7) and the verifier (Phase 8).

Model: cross-encoder/nli-deberta-v3-small (config nlu.nli_model), DeBERTa-v3-small fine-tuned on
SNLI and MultiNLI. A CROSS-ENCODER reads premise and hypothesis together in one input
("[CLS] premise [SEP] hypothesis [SEP]"), so attention can compare every word of the claim with
every word of the evidence. A bi-encoder (our dense retriever) encodes each text alone and only
compares two vectors: fast for search over thousands of chunks, too coarse to see "increased" vs
"decreased". We only run NLI on a few pairs per answer, so the slower cross-encoder is affordable.

The label order is read from the model's own config (id2label), never hard-coded.
Known weakness (see the test pairs in __main__): NLI models are trained on everyday sentences
and are unreliable with numbers ("$383.3 billion" vs "383,285 million"). Numbers are therefore
checked separately by the verifier's numeric rule (config verification.numeric_rel_tolerance).

Run:  python -m src.nlu.nli                 (hand-written financial test pairs)
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
N = cfg["nlu"]
COMPANY_NAMES = {c["ticker"]: c["name"] for c in cfg["companies"]}


FORM_WORDS = {"10-K": "annual report", "10-Q": "quarterly report", "8-K": "earnings release"}
QUARTER_WORDS = {"Q1": "first quarter", "Q2": "second quarter", "Q3": "third quarter", "Q4": "fourth quarter"}


def period_words(fiscal_period: str) -> str:
    """'FY2023' -> 'fiscal 2023'; 'Q2 FY2024' -> 'the second quarter of fiscal 2024'."""
    words = fiscal_period.replace("FY", "fiscal ").split()
    if words and words[0] in QUARTER_WORDS:
        return f"the {QUARTER_WORDS[words[0]]} of {' '.join(words[1:])}"
    return " ".join(words)


def with_context(text: str, ticker: str, form: str = "", fiscal_period: str = "") -> str:
    """Put the source in front of an evidence sentence, in plain words:
    'Apple Inc., annual report for fiscal 2023: Total net sales decreased ...'.

    Filings write "we" and "the Company" and rarely repeat their own name, so without this the
    model correctly answers "neutral" to a claim about Apple: nothing in the sentence says it is
    Apple. Plain words, because the model was trained on everyday English: "fiscal 2023" matches
    the claim's wording, "FY2023" does not.
    """
    source = COMPANY_NAMES.get(ticker, ticker)
    if form or fiscal_period:
        source += ", " + " for ".join(s for s in (FORM_WORDS.get(form, form), period_words(fiscal_period)) if s)
    return f"{source}: {text}"


@dataclass
class NLIResult:
    label: str                      # entailment / neutral / contradiction (highest probability)
    probs: dict[str, float]         # probability of each label (they sum to 1)

    @property
    def entailment(self) -> float:
        return self.probs["entailment"]


class NLI:
    """nli.predict([(premise, hypothesis), ...]) -> [NLIResult, ...]"""

    def __init__(self, model_name: str = N["nli_model"]):
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).eval()
        self.labels = [self.model.config.id2label[i].lower() for i in range(self.model.config.num_labels)]
        log.info("NLI model %s, labels %s", model_name, self.labels)

    @torch.no_grad()
    def predict(self, pairs: list[tuple[str, str]]) -> list[NLIResult]:
        results = []
        for start in range(0, len(pairs), N["nli_batch_size"]):
            batch = pairs[start:start + N["nli_batch_size"]]
            premises, hypotheses = [p for p, _ in batch], [h for _, h in batch]
            try:
                enc = self.tokenizer(premises, hypotheses, padding=True,
                                     truncation="only_first",      # shorten the evidence, never the claim
                                     max_length=N["nli_max_length"], return_tensors="pt")
            except Exception:
                # a claim longer than the whole limit (a small LLM can write one 300-token sentence):
                # then both sides are shortened. The numeric check still sees the whole claim.
                log.warning("claim longer than %d tokens: NLI reads only its start", N["nli_max_length"])
                enc = self.tokenizer(premises, hypotheses, padding=True, truncation="longest_first",
                                     max_length=N["nli_max_length"], return_tensors="pt")
            probs = self.model(**enc).logits.softmax(dim=-1)
            for row in probs.tolist():
                p = {label: round(v, 4) for label, v in zip(self.labels, row)}
                results.append(NLIResult(max(p, key=p.get), p))
        return results


# Hand-written sanity pairs (written by the AI, wording close to the filings):
# (ticker, form, period, premise, hypothesis, what a careful human would say).
# Not an evaluation set; the verifier test set of ~150 pairs comes in Phase 8.
TEST_PAIRS = [
    ("AAPL", "10-K", "FY2023", "Total net sales decreased 3% or $11.0 billion during 2023 compared to 2022.",
     "Apple's net sales fell in fiscal 2023.", "entailment"),
    ("AAPL", "10-K", "FY2023", "Total net sales decreased 3% or $11.0 billion during 2023 compared to 2022.",
     "Apple's net sales grew in fiscal 2023.", "contradiction"),
    ("AAPL", "10-K", "FY2023", "Total net sales decreased 3% or $11.0 billion during 2023 compared to 2022.",
     "Apple's iPhone sales grew in fiscal 2023.", "neutral"),
    ("NVDA", "10-K", "FY2024", "Revenue for fiscal year 2024 was $60.9 billion, up 126% from a year ago.",
     "NVIDIA's revenue more than doubled in fiscal 2024.", "entailment"),
    ("NVDA", "10-K", "FY2024", "Revenue for fiscal year 2024 was $60.9 billion, up 126% from a year ago.",
     "NVIDIA's revenue in fiscal 2024 was $26.97 billion.", "contradiction"),
    ("AAPL", "10-K", "FY2023", "Total net sales were $383,285 million in 2023.",
     "Total net sales were $383.3 billion in 2023.", "entailment"),
    ("MSFT", "10-K", "FY2024", "On October 13, 2023, we completed our acquisition of Activision Blizzard, Inc.",
     "Microsoft completed the Activision Blizzard acquisition in October 2023.", "entailment"),
    ("MSFT", "10-K", "FY2024", "On October 13, 2023, we completed our acquisition of Activision Blizzard, Inc.",
     "Microsoft cancelled the Activision Blizzard acquisition.", "contradiction"),
]


if __name__ == "__main__":
    import json

    nli = NLI()
    report = {"model": N["nli_model"], "labels": nli.labels, "note": "8 hand-written sanity pairs, not an evaluation"}
    for name, make_premise in (("without_context", lambda t, f, p, text: text),
                               ("with_context", lambda t, f, p, text: with_context(text, t, f, p))):
        pairs = [(make_premise(t, f, p, text), h) for t, f, p, text, h, _ in TEST_PAIRS]
        rows = []
        print(f"--- premise {name}")
        for (premise, hypothesis), expected, r in zip(pairs, [e for *_, e in TEST_PAIRS], nli.predict(pairs)):
            rows.append({"premise": premise, "hypothesis": hypothesis, "expected": expected,
                         "predicted": r.label, "probs": r.probs})
            mark = "ok " if r.label == expected else "XX "
            print(f"{mark}expected {expected:13} got {r.label:13} {r.probs} | {hypothesis}")
        agree = sum(row["expected"] == row["predicted"] for row in rows)
        print(f"{agree}/{len(TEST_PAIRS)} as expected")
        report[name] = {"as_expected": agree, "n": len(rows), "pairs": rows}
    (cfg.path("results_dir") / "nli_sanity.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

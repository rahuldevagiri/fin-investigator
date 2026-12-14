"""Build the verifier test set: labelled claim-evidence pairs (master prompt, Section F).

For every answerable eval/dev entry:
  - the gold evidence = the chunks that contain the entry's evidence snippets (found again in the
    indexed documents, like eval/build_queries.py does)
  - 1 SUPPORTED pair: the claim from eval/verifier_claims_draft.yaml (it restates the verified
    reference answer) with the gold evidence
  - 2 UNSUPPORTED pairs, made by changing the claim (labels known by construction), taking the
    perturbation types in turn so that every type appears about equally often:
      wrong_number   the first amount is changed (x 1.15, same format)
      wrong_period   the first fiscal year (or date year) is moved back one year
      wrong_company  the company name is replaced by another of the three companies
      unsupported    the claim of another entry about the same company whose gold evidence is
                     different (a true statement that THIS evidence does not support)

Output: eval/verifier_pairs.jsonl (from the eval set: final numbers only) and
eval/verifier_pairs_dev.jsonl (from the dev set: for tuning).
Run: python -m eval.build_verifier_pairs
"""
from __future__ import annotations

import json
import random
import re

import yaml

from eval.evidence import Corpus
from src.storage.db import connect
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
EVAL_DIR = PROJECT_ROOT / "eval"
COMPANY = {"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA"}
TYPES = ["wrong_number", "wrong_period", "wrong_company", "unsupported"]
# an amount, a percentage or a count; not a year and not part of a name
AMOUNT_RE = re.compile(r"(?<![\w.])(\$?)(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?=\s*(?:million|billion|%|weeks|jobs|people|full-time)|\b)")
YEAR_RE = re.compile(r"\b(20\d\d)\b")
MONTH_BEFORE_RE = re.compile(r"(?:January|February|March|April|May|June|July|August|September|October|"
                             r"November|December)\s*$")


# ----------------------------------------------------------------------------- perturbations

def wrong_number(claim: str) -> str | None:
    for m in AMOUNT_RE.finditer(claim):
        digits = m.group(2)
        if YEAR_RE.fullmatch(digits) or not m.group(1) and float(digits.replace(",", "")) < 2:
            continue                       # a year, or "1" in "10-for-1"
        if MONTH_BEFORE_RE.search(claim[:m.start()]):
            continue                       # the day of a date ("March 30"): not an amount
        value = float(digits.replace(",", "")) * 1.15
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        new = f"{value:,.{decimals}f}" if "," in digits else f"{value:.{decimals}f}"
        return claim[:m.start(2)] + new + claim[m.end(2):]
    return None


def wrong_period(claim: str) -> str | None:
    m = YEAR_RE.search(claim)
    if not m:
        return None
    return claim[:m.start()] + str(int(m.group(1)) - 1) + claim[m.end():]


def wrong_company(claim: str, ticker: str, rng: random.Random) -> str | None:
    name = COMPANY[ticker]
    others = [n for n in COMPANY.values() if n != name and n not in claim]
    if name not in claim or not others:
        return None
    return claim.replace(name, rng.choice(others))


# ----------------------------------------------------------------------------- gold evidence

def gold_chunks(conn, corpus: Corpus, entry: dict) -> list[int]:
    """The chunk(s) that contain each evidence snippet of the entry."""
    chunks = []
    for ev in entry["evidence"]:
        for m in corpus.find(ev["snippet"]):
            if m.doc_id != ev["doc_id"]:
                continue
            rows = conn.execute("SELECT chunk_id FROM chunks WHERE doc_id = ? AND start_char < ? AND end_char > ?",
                                (m.doc_id, m.start + len(m.text), m.start)).fetchall()
            chunks += [r["chunk_id"] for r in rows]
            break
    return list(dict.fromkeys(chunks))


def ticker_of(entry: dict, claim: str) -> str:
    """The company the claim is about: named in the claim, else in the question."""
    for text in (claim, entry["query"]):
        for t, name in COMPANY.items():
            if name in text:
                return t
    return ""


def build(entries: list[dict], claims: dict[str, str], conn, corpus: Corpus, rng: random.Random) -> list[dict]:
    usable = []
    for e in entries:
        if e["id"] not in claims:
            continue
        chunks = gold_chunks(conn, corpus, e)
        if not chunks:
            log.warning("%s: gold evidence not found, skipped", e["id"])
            continue
        usable.append((e, claims[e["id"]], chunks))

    pairs, turn = [], 0
    for e, claim, chunks in usable:
        ticker = ticker_of(e, claim)
        base = {"query_id": e["id"], "category": e["category"], "chunks": chunks}
        pairs.append({**base, "id": f"{e['id']}-supported", "claim": claim, "label": "supported",
                      "type": "supported"})
        made = 0
        for attempt in range(len(TYPES)):
            if made == 2:
                break
            kind = TYPES[(turn + attempt) % len(TYPES)]
            if kind == "wrong_number":
                new = wrong_number(claim)
            elif kind == "wrong_period":
                new = wrong_period(claim)
            elif kind == "wrong_company":
                new = wrong_company(claim, ticker, rng)
            else:                          # a claim about the same company with other gold evidence
                others = [c for o, c, ch in usable
                          if o["id"] != e["id"] and ticker_of(o, c) == ticker and not set(ch) & set(chunks)]
                new = rng.choice(others) if others else None
            if new and new != claim:
                pairs.append({**base, "id": f"{e['id']}-{kind}", "claim": new, "label": "unsupported",
                              "type": kind})
                made += 1
        turn += 1
    return pairs


def main() -> None:
    claims = yaml.safe_load((EVAL_DIR / "verifier_claims_draft.yaml").read_text(encoding="utf-8"))
    conn = connect()
    corpus = Corpus(conn)
    try:
        for source, out_name in (("queries.jsonl", "verifier_pairs.jsonl"), ("dev_queries.jsonl", "verifier_pairs_dev.jsonl")):
            entries = [json.loads(line) for line in (EVAL_DIR / source).read_text(encoding="utf-8").splitlines()]
            pairs = build(entries, claims, conn, corpus, random.Random(cfg["project"]["seed"]))
            with open(EVAL_DIR / out_name, "w", encoding="utf-8") as f:
                for p in pairs:
                    f.write(json.dumps(p, ensure_ascii=False) + "\n")
            counts = {t: sum(p["type"] == t for p in pairs) for t in ["supported"] + TYPES}
            log.info("%s: %d pairs %s", out_name, len(pairs), counts)
    finally:
        conn.close()


if __name__ == "__main__":
    main()

"""Named entities and relations from chunk text: spaCy NER + transparent rules.

ENTITIES
- spaCy en_core_web_sm (a small CNN pipeline trained on OntoNotes): ORG, PERSON, GPE, PRODUCT,
  DATE, MONEY, PERCENT.
- A rule adds FISCAL_PERIOD ("fiscal 2024", "fourth quarter of fiscal 2024", "year ended
  September 28, 2024"), which spaCy does not know as a type.

RELATIONS (triples, stored with the sentence they come from as evidence)
- (company, reports_metric, metric, value, period)   "For fiscal 2024, revenue was ... $60.9 billion"
- (company, reports_change, metric, value, period)   "Total net sales increased ... $7.7 billion"
    A money amount right after "to" is a LEVEL ("up 126% to $60.9 billion"); after a change word
    ("increased", "decreased", "or", "by") it is a CHANGE. Confusing the two is a classic error.
- (company, has_segment, segment)                    "reportable segments consist of the Americas, ..."
- (company, acquired, organisation)                  "completed our acquisition of Activision Blizzard"
- (person, holds_role, company, role)                "Jensen Huang, founder and CEO of NVIDIA"
The subject company of metric/segment/acquisition relations is the document's company (filings
say "we" / "the Company"). Table rows are skipped for metric relations: their numbers are
covered exactly by the XBRL facts table.
"""
from __future__ import annotations

import re
from functools import lru_cache

import spacy

from src.utils.config import load_config

cfg = load_config()
E = cfg["extraction"]

FISCAL_PERIOD_RE = re.compile(
    r"\b(?:(?:first|second|third|fourth)\s+(?:fiscal\s+)?quarter(?:\s+of\s+(?:fiscal\s+(?:year\s+)?)?20\d{2})?"
    r"|(?:three|six|nine|twelve)\s+months\s+ended\s+[A-Z][a-z]+\s+\d{1,2},\s+20\d{2}"
    r"|(?:fiscal\s+)?years?\s+ended\s+[A-Z][a-z]+\s+\d{1,2},\s+20\d{2}"
    r"|fiscal\s+(?:year\s+)?20\d{2}"
    r"|FY\s?20\d{2}"
    r"|(?:Q[1-4])\s+(?:fiscal\s+)?(?:FY)?\s?20\d{2})\b",
    re.IGNORECASE)
MONEY_RE = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:billion|million|thousand))?", re.IGNORECASE)
CHANGE_WORDS = {"increased", "decreased", "increase", "decrease", "grew", "declined", "rose",
                "fell", "or", "by", "up", "down", "higher", "lower"}
ROLE_RE = re.compile(r"\b(Chief Executive Officer|Chief Financial Officer|Chief Operating Officer|"
                     r"Chief Accounting Officer|CEO|CFO|COO|President|Chairman|Chair|Director|"
                     r"Executive Vice President|Senior Vice President|General Counsel|Founder)\b")
SEGMENT_RE = re.compile(r"\bsegments?\b[^.]*?\b(?:are|consist(?:s)?\s+of|include[sd]?|comprise[sd]?)\s*:?\s+(.+)",
                        re.IGNORECASE)
ACQUIRE_RE = re.compile(r"\b(?:acquired|acquisition\s+of|acquire)\b", re.IGNORECASE)

# metric name -> regex matching any of its synonyms (longest first, whole words)
METRIC_PATTERNS = {
    metric: re.compile(r"\b(" + "|".join(re.escape(s) for s in sorted(words, key=len, reverse=True)) + r")\b",
                       re.IGNORECASE)
    for metric, words in cfg["terminology"].items()
}


@lru_cache(maxsize=1)
def get_nlp():
    """spaCy pipeline without the lemmatizer (not needed; saves time)."""
    return spacy.load("en_core_web_sm", disable=["lemmatizer"])


def _is_table_line(sentence: str) -> bool:
    return " | " in sentence


def _money_kind(sentence: str, money_start: int) -> str:
    """'level' or 'change', judged from the up to 3 words before the amount."""
    before = re.findall(r"[a-z]+", sentence[:money_start].lower())[-3:]
    if before and before[-1] == "to":
        return "level"
    return "change" if CHANGE_WORDS & set(before) else "level"


def metric_relations(sentence: str, company: str) -> list[dict]:
    """reports_metric / reports_change triples for every metric mentioned with a $ amount."""
    if _is_table_line(sentence):
        return []
    period = FISCAL_PERIOD_RE.search(sentence)
    relations = []
    for metric, pattern in METRIC_PATTERNS.items():
        mention = pattern.search(sentence)
        if not mention:
            continue
        # the first $ amount AFTER the metric mention belongs to it
        money = next((m for m in MONEY_RE.finditer(sentence) if m.start() > mention.end()), None)
        if money is None:
            continue
        kind = _money_kind(sentence, money.start())
        relations.append({"subject": company,
                          "predicate": "reports_metric" if kind == "level" else "reports_change",
                          "object": metric, "value": money.group(0).replace(" ", ""), "unit": "USD",
                          "period": period.group(0) if period else "", "evidence": sentence})
    return relations


def segment_relations(sentence: str, company: str) -> list[dict]:
    match = SEGMENT_RE.search(sentence)
    if not match or _is_table_line(sentence):
        return []
    items = re.split(r",\s*(?:and\s+)?|\s+and\s+", match.group(1).rstrip(". "))
    relations = []
    for item in items:
        name = re.sub(r"^(?:the|our)\s+", "", item.strip(), flags=re.IGNORECASE)
        if name and name[0].isupper() and len(name.split()) <= E["max_words_segment_name"]:
            relations.append({"subject": company, "predicate": "has_segment", "object": name,
                              "value": "", "unit": "", "period": "", "evidence": sentence})
    return relations


def acquisition_relations(sent, company: str) -> list[dict]:
    """ORG named right after 'acquired' / 'acquisition of' in the sentence."""
    match = ACQUIRE_RE.search(sent.text)
    if not match:
        return []
    for ent in sent.ents:
        if ent.label_ == "ORG" and 0 <= ent.start_char - sent.start_char - match.end() <= 30 \
                and ent.text.lower() not in company.lower():
            return [{"subject": company, "predicate": "acquired", "object": ent.text,
                     "value": "", "unit": "", "period": "", "evidence": sent.text}]
    return []


def role_relations(sent, company: str) -> list[dict]:
    """PERSON + role title in the same sentence/table row -> (person, holds_role, company)."""
    role = ROLE_RE.search(sent.text)
    if not role:
        return []
    return [{"subject": ent.text, "predicate": "holds_role", "object": company, "value": role.group(0),
             "unit": "", "period": "", "evidence": sent.text}
            for ent in sent.ents if ent.label_ == "PERSON" and len(ent.text.split()) >= 2]


def extract(texts: list[str], company: str) -> list[tuple[list[dict], list[dict]]]:
    """For each chunk text: (entities, relations). Entity offsets are relative to the chunk."""
    out = []
    for doc in get_nlp().pipe(texts, batch_size=E["spacy_batch_size"]):
        entities = [{"text": e.text, "label": e.label_, "start_char": e.start_char, "end_char": e.end_char}
                    for e in doc.ents if e.label_ in E["entity_labels"]]
        entities += [{"text": m.group(0), "label": "FISCAL_PERIOD", "start_char": m.start(), "end_char": m.end()}
                     for m in FISCAL_PERIOD_RE.finditer(doc.text)]
        relations = []
        for sent in doc.sents:
            text = sent.text.strip()
            relations += metric_relations(text, company)
            relations += segment_relations(text, company)
            relations += acquisition_relations(sent, company)
            relations += role_relations(sent, company)
        out.append((entities, relations))
    return out


if __name__ == "__main__":
    from collections import Counter

    from src.ingest.chunker import chunk_document
    from src.ingest.loader import load_document
    from src.ingest.metadata import metadata_for

    for path in ["data/raw/AAPL/10-K_FY2024_0000320193-24-000123.htm",
                 "data/raw/MSFT/10-K_FY2024_0000950170-24-087843.htm",
                 "data/raw/NVDA/8-K_Q4_FY2024_0001045810-24-000028.txt"]:
        meta = metadata_for(path)
        chunks = chunk_document(load_document(path))
        results = extract([c.text for c in chunks], meta["company"])
        ents = Counter(e["label"] for es, _ in results for e in es)
        rels = [r for _, rs in results for r in rs]
        print(f"\n=== {meta['ticker']} {meta['form']} {meta['fiscal_period']}: {len(chunks)} chunks")
        print("entities:", dict(ents.most_common()))
        print("relations:", dict(Counter(r["predicate"] for r in rels)))
        shown = Counter()
        for r in rels:
            if shown[r["predicate"]] < 3:
                shown[r["predicate"]] += 1
                print(f"  ({r['subject']}, {r['predicate']}, {r['object']}, {r['value']}, {r['period']})"
                      f"  <- {r['evidence'][:110]!r}")

"""Named entities and relations from chunk text: spaCy NER + transparent rules.

ENTITIES
- spaCy en_core_web_sm (a small CNN pipeline trained on OntoNotes): ORG, PERSON, GPE, PRODUCT,
  DATE, MONEY, PERCENT.
- A rule adds FISCAL_PERIOD ("fiscal 2024", "fourth quarter of fiscal 2024", "year ended
  September 28, 2024"), which spaCy does not know as a type.

RELATIONS (triples, stored with the sentence they come from as evidence)
- (company, reports_metric, metric, value, period, scope)  "Data Center revenue was $18.4 billion"
- (company, reports_change, metric, value, period, scope)  "Revenue increased $33.2 billion"
    A money amount right after "to" is a LEVEL ("up 126% to $60.9 billion"); after a change word
    ("increased", "decreased", "or", "by") it is a CHANGE. Confusing the two is a classic error.
    SCOPE records what the number is about: "Microsoft Cloud" revenue is not total revenue,
    and "GAAP" vs "non-GAAP" EPS are different numbers (needed for contradiction checks later).
- (company, has_segment, segment)                    "reportable segments consist of the Americas, ..."
- (company, acquired, organisation)                  "completed our acquisition of Activision Blizzard"
- (person, holds_role, company, role)                "Jensen Huang, founder and CEO of NVIDIA"
The subject company of metric/segment/acquisition relations is the document's company (filings
say "we" / "the Company"). Table rows are skipped for metric relations: their numbers are
covered exactly by the XBRL facts table.

Precision over recall: every rule below was added after looking at a wrong extraction
(examples in the comments). Missing a relation is acceptable; a wrong number is not.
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
# "Compared with Fiscal Year 2023": that period is the comparison base, not the reported one
COMPARISON_BASE_RE = re.compile(r"(?:compared\s+(?:with|to)|from|versus|vs\.?)\s*$", re.IGNORECASE)
MONEY_RE = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:billion|million|thousand))?", re.IGNORECASE)
WORD_RE = re.compile(r"[A-Za-z0-9]+")
CHANGE_WORDS = {"increased", "decreased", "increase", "decrease", "grew", "declined", "rose",
                "fell", "or", "by", "up", "down", "higher", "lower"}
# "Total net sales include $7.7 billion of revenue recognized ..." -> a PART of the metric
PART_OF_WORDS = {"include", "includes", "included", "including"}
# capitalised words before a metric that are not a scope ("Our revenue", "Total revenue")
NOT_SCOPE = {"the", "our", "its", "total", "for", "in", "and", "fiscal", "record", "net"}
ROLE_RE = re.compile(r"\b(Chief Executive Officer|Chief Financial Officer|Chief Operating Officer|"
                     r"Chief Accounting Officer|CEO|CFO|COO|President|Chairman|Chair|Director|"
                     r"Executive Vice President|Senior Vice President|General Counsel|Founder)\b")
# table-of-contents row: "| Certain Relationships ... and Director Independence | 52"
TOC_LINE_RE = re.compile(r"\|\s*\d{1,3}\s*$|^\s*item\s+\d", re.IGNORECASE)
# exhibit index row: "10.6* | Form of Restricted Stock Unit Award Agreement under ... Director ..."
# (spaCy tags "Award Agreement" as a PERSON there)
EXHIBIT_LINE_RE = re.compile(r"^\s*[\d.]+[*#†]*\s*\||\bForm of\b")
# only "reportable/operating segments ... are/consist of/include ..." (not "This segment comprises
# Office 365, Exchange, ..." which lists PRODUCTS of a segment)
SEGMENT_RE = re.compile(
    r"\b(?:reportable|operating|following|two|three|four|five)\s+(?:reportable\s+|operating\s+)?segments\b"
    r"[^.:]*?(?:\b(?:are|consist(?:s)?\s+of|include[sd]?|comprise[sd]?)\b\s*:?|:)\s+(.+)",
    re.IGNORECASE)
ACQUIRE_RE = re.compile(r"\b(?:acquired|acquisition\s+of|acquire)\b", re.IGNORECASE)
NEGATED_DEAL_RE = re.compile(r"\b(?:terminat\w*|abandon\w*|cancel\w*|not\s+(?:to\s+)?(?:proceed|complete))\b",
                             re.IGNORECASE)

# metric name -> regex matching any of its synonyms (longest first, whole words)
METRIC_PATTERNS = {
    metric: re.compile(r"\b(" + "|".join(re.escape(s) for s in sorted(words, key=len, reverse=True)) + r")\b",
                       re.IGNORECASE)
    for metric, words in cfg["terminology"].items()
}
# "cost of revenue", "deferred revenue": contain a metric word but are different metrics
EXCLUDE_RE = re.compile(r"\b(" + "|".join(re.escape(s) for s in cfg["terminology_exclude"]) + r")\b",
                        re.IGNORECASE)


@lru_cache(maxsize=1)
def get_nlp():
    """spaCy pipeline without the lemmatizer (not needed; saves time)."""
    return spacy.load("en_core_web_sm", disable=["lemmatizer"])


def _relation(subject, predicate, obj, evidence, value="", unit="", period="", scope="") -> dict:
    return {"subject": subject, "predicate": predicate, "object": obj, "scope": scope,
            "value": value, "unit": unit, "period": period, "evidence": evidence}


def _is_table_line(sentence: str) -> bool:
    return " | " in sentence


def _money_kind(sentence: str, money_start: int) -> str:
    """'level', 'change' or 'part', judged from the up to 3 words before the amount."""
    before = [w.lower() for w in WORD_RE.findall(sentence[:money_start])][-3:]
    if PART_OF_WORDS & set(before):
        return "part"
    if before and before[-1] == "to":
        return "level"
    return "change" if CHANGE_WORDS & set(before) else "level"


def _reported_period(sentence: str) -> str:
    """First fiscal period in the sentence that is not a comparison base."""
    for match in FISCAL_PERIOD_RE.finditer(sentence):
        if not COMPARISON_BASE_RE.search(sentence[:match.start()]):
            return match.group(0)
    return ""


def _scope(sentence: str, mention_start: int) -> str:
    """Capitalised words right before the metric ("Data Center revenue") + GAAP / non-GAAP.

    "and" is allowed between capitalised words: "Productivity and Business Processes".
    """
    # Only the metric's own line. If the metric starts its line, a short line just above it is
    # a heading that names the scope ("Intelligent Cloud\nRevenue increased $8.3 billion").
    lines = sentence[:mention_start].split("\n")
    prefix = lines[-1]
    if not prefix.strip() and len(lines) > 1 and len(lines[-2].split()) <= E["max_words_segment_name"]:
        prefix = lines[-2]
    words = prefix.split()[-5:]
    scope_words = []
    for word in reversed(words):                       # walk backwards from the metric
        word = word.strip("-•(\"'")
        if word == "and" and scope_words:
            scope_words.insert(0, word)
            continue
        # "iPhone" counts (an uppercase letter anywhere); "Full-year", "Fourth-quarter" are periods
        if (not word or not any(c.isupper() for c in word) or word.lower() in NOT_SCOPE
                or re.search(r"quarter|year", word, re.IGNORECASE)):
            break
        scope_words.insert(0, word)
    while scope_words and scope_words[0] == "and":     # "and" must connect two capitalised words
        scope_words.pop(0)
    # GAAP / non-GAAP are added once, in a fixed spelling
    scope_words = [w for w in scope_words if w.lower() not in ("gaap", "non-gaap")]
    parts = [" ".join(scope_words)] if scope_words else []
    if re.search(r"non-GAAP", sentence, re.IGNORECASE):
        parts.append("non-GAAP")
    elif re.search(r"\bGAAP\b", sentence):
        parts.append("GAAP")
    return ", ".join(parts)


def metric_relations(sentence: str, company: str) -> list[dict]:
    """reports_metric / reports_change triples for every metric mentioned with a $ amount."""
    if _is_table_line(sentence):
        return []
    # blank out excluded phrases with spaces (same length, so character positions stay valid)
    masked = EXCLUDE_RE.sub(lambda m: " " * len(m.group(0)), sentence)
    period = _reported_period(sentence)
    relations = []
    for metric, pattern in METRIC_PATTERNS.items():
        mention = pattern.search(masked)
        if not mention:
            continue
        # the first $ amount AFTER the metric mention belongs to it, if it is close enough
        money = next((m for m in MONEY_RE.finditer(sentence) if m.start() > mention.end()), None)
        if money is None or len(WORD_RE.findall(sentence[mention.end():money.start()])) > E["max_words_metric_to_value"]:
            continue
        kind = _money_kind(sentence, money.start())
        if kind == "part":
            continue
        relations.append(_relation(company, "reports_metric" if kind == "level" else "reports_change",
                                   metric, sentence, value=money.group(0).replace(" ", ""), unit="USD",
                                   period=period, scope=_scope(sentence, mention.start())))
    return relations


def segment_relations(sentence: str, company: str) -> list[dict]:
    match = SEGMENT_RE.search(sentence)
    if not match or _is_table_line(sentence):
        return []
    # Split on commas only: "and" can be part of a name ("Productivity and Business Processes").
    # The last item: "and More Personal Computing" (Oxford comma) -> drop the "and";
    # "Japan and Rest of Asia Pacific" (no Oxford comma) -> two items.
    listed = match.group(1)
    quoted = re.findall(r'"([^"]+?),?"', listed)
    if quoted:                                      # NVIDIA: "Compute & Networking" and "Graphics,"
        items = quoted
    else:
        items = re.split(r",\s*", listed.rstrip(". "))
        if items[-1].lower().startswith("and "):
            items[-1] = items[-1][4:]
        elif len(items) > 1 and " and " in items[-1]:
            items[-1:] = items[-1].split(" and ", 1)
    relations = []
    for item in items:
        name = re.sub(r"^(?:the|our)\s+", "", item.strip().strip("\"'"), flags=re.IGNORECASE).strip("\"'")
        if name and name[0].isupper() and "(" not in name and len(name.split()) <= E["max_words_segment_name"]:
            relations.append(_relation(company, "has_segment", name, sentence))
    return relations


def acquisition_relations(sent, company: str) -> list[dict]:
    """ORG named right after 'acquired' / 'acquisition of' in the sentence."""
    match = ACQUIRE_RE.search(sent.text)
    # negation: "termination of the Share Purchase Agreement ... to acquire Arm" is NOT an acquisition
    if not match or NEGATED_DEAL_RE.search(sent.text):
        return []
    for ent in sent.ents:
        if ent.label_ == "ORG" and 0 <= ent.start_char - sent.start_char - match.end() <= 30 \
                and ent.text.lower() not in company.lower():
            return [_relation(company, "acquired", ent.text, sent.text)]
    return []


def role_relations(sent, company: str) -> list[dict]:
    """PERSON + role title on the SAME LINE -> (person, holds_role, company, role).

    Per line, because a sentence can span several table rows ("Satya Nadella | 56 | Chairman
    and CEO" / "Amy Hood | 52 | CFO"): each person must get the role from their own row.
    """
    relations = []
    line_start = sent.start_char
    for line in sent.text.split("\n"):
        line_end = line_start + len(line)
        role_matches = list(ROLE_RE.finditer(line))
        roles = list(dict.fromkeys(m.group(0) for m in role_matches))  # unique, in order
        # right after a role comes its department, not a person: "Vice President, Cloud Marketing"
        role_ends = {line_start + m.end() for m in role_matches}
        if roles and not TOC_LINE_RE.search(line) and not EXHIBIT_LINE_RE.search(line):
            for ent in sent.ents:
                if (ent.label_ == "PERSON" and line_start <= ent.start_char < line_end
                        and len(ent.text.split()) >= 2 and "|" not in ent.text
                        and not any(0 <= ent.start_char - end <= 2 for end in role_ends)):
                    relations.append(_relation(ent.text, "holds_role", company, line.strip(),
                                               value=", ".join(roles)))
        line_start = line_end + 1                                     # +1 for the "\n"
    return relations


def dedupe_relations(relations: list[dict]) -> list[dict]:
    """Chunks overlap by 64 tokens, so a sentence in the overlap is extracted twice."""
    seen, unique = set(), []
    for r in relations:
        key = tuple(r[k] for k in ("subject", "predicate", "object", "scope", "value", "period", "evidence"))
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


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
        rels = dedupe_relations([r for _, rs in results for r in rs])
        print(f"\n=== {meta['ticker']} {meta['form']} {meta['fiscal_period']}: {len(chunks)} chunks")
        print("entities:", dict(ents.most_common()))
        print("relations:", dict(Counter(r["predicate"] for r in rels)))
        shown = Counter()
        for r in rels:
            if shown[r["predicate"]] < 4:
                shown[r["predicate"]] += 1
                print(f"  ({r['subject']}, {r['predicate']}, {r['object']}, value={r['value']}, "
                      f"period={r['period']}, scope={r['scope']})  <- {r['evidence'][:90]!r}")

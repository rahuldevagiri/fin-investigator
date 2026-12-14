"""Scope rule: is a question about something the corpus cannot contain?

The corpus covers exactly three companies (Apple, Microsoft, NVIDIA) and fiscal years 2022-2024
(configs/default.yaml: companies, fiscal_years). Whether a question falls outside that is a fact
about the corpus, not about the wording, so it is decided by a rule instead of the classifier
(Phase 6: both classifiers learned "plain question = unanswerable" from the training data).

Two checks:
  1. period:  a fiscal year AFTER the corpus years ("fiscal 2025", "2030"). Earlier years are not
              out of scope: filings repeat the two prior years and describe history (4,739 XBRL
              facts end in 2021; 16 chunks mention the 2020 Mellanox acquisition).
  2. company: a company other than the three is the OWNER of what is asked
              ("Tesla's net income", "the CFO of Oracle"). spaCy's parse finds the owner:
              the word before "'s", or the word after "of" when no corpus company is named.
              A company that is only the OBJECT ("Microsoft's relationship with OpenAI",
              "Who acquired Activision Blizzard?") is fine: the filings talk about it.

What it cannot catch: in-scope company and years but information no filing discloses
("employees in Germany", "the CEO's home address"). Those are left to the verifier (Phase 8),
which abstains when no evidence supports an answer.

Run:  python -m src.nlu.scope "What was Tesla's net income in 2023?"
"""
from __future__ import annotations

import sys
from dataclasses import dataclass

from src.ingest.extract import get_nlp
from src.retrieval.router import COMPANY_ALIASES, find_companies
from src.retrieval.temporal import parse
from src.utils.config import load_config

cfg = load_config()
LAST_YEAR = max(cfg["fiscal_years"])
_nlp = None


def nlp():
    """spaCy en_core_web_sm, loaded on first use (about 1 s)."""
    global _nlp
    if _nlp is None:
        _nlp = get_nlp()
    return _nlp


@dataclass
class ScopeResult:
    in_scope: bool
    reason: str = ""


def _name_of(token) -> str:
    """The token plus the name words before it: 'Activision Blizzard', 'apple inc.'."""
    words = [token.text]
    for t in reversed(list(token.doc[:token.i])):
        if not _is_name(t) and t.dep_ != "compound":
            break
        words.insert(0, t.text)
    return " ".join(words)


def _is_name(token) -> bool:
    """A proper noun or a named entity (lowercase queries still often get an entity tag)."""
    return token.pos_ == "PROPN" or token.ent_type_ in ("ORG", "PERSON", "GPE", "PRODUCT")


def _covered(name: str) -> bool:
    """True if the name contains one of the corpus companies' aliases (apple, msft, nvidia ...)."""
    return bool(find_companies(name)) or name.lower() in COMPANY_ALIASES


def owners(query: str) -> list[str]:
    """Names that own what is asked: possessive owners, and 'of X' when no corpus company is named."""
    doc = nlp()(query)
    found = []
    for token in doc:
        if token.dep_ == "case" and token.text in ("'s", "’s", "'") and _is_name(token.head):
            found.append(_name_of(token.head))                       # Tesla 's net income
    if not find_companies(query):
        for token in doc:
            if token.dep_ == "pobj" and token.head.text.lower() == "of" and _is_name(token):
                found.append(_name_of(token))                       # the CFO of Oracle
    return found


def check(query: str) -> ScopeResult:
    years = {p.fiscal_year for p in parse(query).periods if p.fiscal_year}
    future = sorted(y for y in years if y > LAST_YEAR)
    if future:
        return ScopeResult(False, f"fiscal year {future} is after the last corpus year {LAST_YEAR}")
    foreign = [name for name in owners(query) if not _covered(name)]
    if foreign:
        return ScopeResult(False, f"asks about {foreign}, not one of the corpus companies")
    return ScopeResult(True)


if __name__ == "__main__":
    for q in sys.argv[1:]:
        print(q, "->", check(q))

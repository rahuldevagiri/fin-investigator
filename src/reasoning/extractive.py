"""Extractive answering (no LLM): the answer IS the evidence.

1. Exact numbers from the XBRL facts table, if the query names a metric (with company/period
   from the router; restatements shown, see src/reasoning/facts.py).
2. The most relevant SENTENCES (and table rows) from the retrieved chunks: every chunk is split
   into sentences/rows, the sentences are ranked with BM25 against the query (our own BM25 class,
   built on the fly over these few hundred sentences), and the top ones are shown with their
   citation (chunk id, company, form, period, section).

Nothing is generated, so nothing can be hallucinated; the price is that the user must read and
combine the evidence. The LLM mode (Phase 7/8) writes a fluent answer from the same evidence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.reasoning.facts import FactAnswer, find_metrics, lookup
from src.retrieval.bm25 import BM25, tokenize
from src.retrieval.search import Hit
from src.retrieval.router import RouteDecision

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"$-])|\n+")
FRAGMENT_START_RE = re.compile(r"[a-z0-9,;)]")      # a sentence does not start like this
COMPLETE_END_RE = re.compile(r"[.!?:)%\"]$|\|\s*\S+$")  # sentence end, or a table row with a last cell
MIN_SENTENCE_TOKENS = 5
TOP_SENTENCES = 5


@dataclass
class Sentence:
    text: str
    score: float
    hit: Hit                                   # where it comes from (for the citation)


@dataclass
class ExtractiveAnswer:
    facts: list[FactAnswer] = field(default_factory=list)
    sentences: list[Sentence] = field(default_factory=list)
    metrics: list[str] = field(default_factory=list)


def split_sentences(text: str) -> list[str]:
    """Sentences / table rows of a chunk, without the pieces cut by the chunk boundaries.

    Chunks are token windows, so a chunk usually starts and ends in the middle of a sentence
    ("... (XBRL us"). Such fragments are short, and BM25's length normalisation would rank them
    first. The chunks overlap (64 tokens), so the complete sentence is in the neighbouring chunk.
    """
    pieces = [p.strip() for p in SENTENCE_SPLIT_RE.split(text) if p.strip()]
    if pieces and FRAGMENT_START_RE.match(pieces[0]):          # starts mid-sentence
        pieces = pieces[1:]
    if pieces and not COMPLETE_END_RE.search(pieces[-1]):      # ends mid-sentence
        pieces = pieces[:-1]
    return [p.strip(" -") for p in pieces if len(tokenize(p)) >= MIN_SENTENCE_TOKENS]


def answer(conn, query: str, hits: list[Hit], decision: RouteDecision | None) -> ExtractiveAnswer:
    result = ExtractiveAnswer(metrics=find_metrics(query))
    if result.metrics:
        companies = decision.companies if decision else []
        periods = decision.periods if decision else []
        result.facts = lookup(conn, companies, result.metrics, periods)

    index, sentences = BM25(), []
    for hit in hits:
        for s in split_sentences(hit.text):
            index.add(len(sentences), s)
            sentences.append((s, hit))
    seen = set()
    lexical = decision.lexical_query if decision and decision.lexical_query else query
    for sid, score in index.search(lexical, k=TOP_SENTENCES * 3):
        text, hit = sentences[sid]
        if text not in seen:                      # overlapping chunks repeat sentences
            seen.add(text)
            result.sentences.append(Sentence(text, score, hit))
        if len(result.sentences) == TOP_SENTENCES:
            break
    return result

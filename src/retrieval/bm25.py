"""BM25 (Okapi BM25), implemented from scratch with an inverted index and incremental updates.

SCORE of a document D for a query Q = q1 ... qn:

    score(D, Q) = sum over query terms q of
                  IDF(q) * tf(q, D) * (k1 + 1) / ( tf(q, D) + k1 * (1 - b + b * |D| / avgdl) )

    IDF(q) = ln( 1 + (N - n(q) + 0.5) / (n(q) + 0.5) )

  tf(q, D)  how often q occurs in D: more mentions -> more relevant.
  k1        term-frequency SATURATION (1.5): the tf part grows with tf but never exceeds k1 + 1,
            so the 10th "revenue" adds much less than the 1st (a document cannot win by repetition).
  |D|/avgdl document length relative to the average length.
  b         LENGTH NORMALISATION strength (0.75): long documents contain any word by chance more
            often, so their tf counts for less. b = 0: no penalty; b = 1: full normalisation.
  N         number of indexed documents (here: chunks).
  n(q)      number of documents that contain q. Rare words ("Activision") identify a document
            better than common ones ("revenue"), so they get a higher IDF.
  +0.5      smoothing: no division by zero, extreme values damped.
  1 + ...   inside the ln keeps IDF positive. The classic Robertson IDF ln((N - n + 0.5)/(n + 0.5))
            becomes NEGATIVE for words in more than half of the documents, which would make a
            match lower the score.

INVERTED INDEX: postings[term] = {position: tf} for the documents that contain the term. A query
only touches the postings of its own terms; documents without any query word are never scored.

INCREMENTAL UPDATE: the index stores COUNTS (postings, document lengths, total length), never
scores. add() only appends; N, n(q) = len(postings[q]) and avgdl = total_len / N are computed at
query time from the current counts. Adding a chunk therefore never requires a rebuild.

Worked example (also the self-test below; redo it on paper):
  D1 "apple revenue grew" (3 tokens), D2 "revenue revenue fell" (3), D3 "microsoft revenue rose in
  fiscal year" (6); N = 3, avgdl = 4, k1 = 1.5, b = 0.75, query "apple revenue".
  IDF(apple) = ln(1 + 2.5/1.5) = 0.981, IDF(revenue) = ln(1 + 0.5/3.5) = 0.134
  K = k1 * (1 - b + b * |D|/avgdl): 1.219 for D1 and D2, 2.063 for D3
  D1 = 0.981 * 2.5/2.219 + 0.134 * 2.5/2.219 = 1.256
  D2 = 0.134 * (2 * 2.5)/(2 + 1.219)        = 0.207   (tf 2, but less than twice tf 1: saturation)
  D3 = 0.134 * 2.5/(1 + 2.063)              = 0.109   (longer document: length penalty)
"""
from __future__ import annotations

import math
import pickle
import re
from collections import Counter, defaultdict
from pathlib import Path

from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
BM25_CFG = cfg["retrieval"]["bm25"]

# Words, and numbers with separators kept as ONE token ("391,035", "4.93"): exact numbers and
# line-item names are what lexical search is good at.
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Lowercase word/number tokens. No stemming and no stop-word list: IDF already gives very
    common words ("the", "and") a weight close to zero."""
    return TOKEN_RE.findall(text.lower())


class BM25:
    def __init__(self, k1: float = BM25_CFG["k1"], b: float = BM25_CFG["b"]):
        self.k1, self.b = k1, b
        self.doc_ids: list[int] = []                                     # position -> chunk_id
        self.doc_len: list[int] = []                                     # position -> number of tokens
        self.total_len = 0                                               # sum of all lengths (for avgdl)
        self.postings: dict[str, dict[int, int]] = defaultdict(dict)     # term -> {position: tf}

    @property
    def n_docs(self) -> int:
        return len(self.doc_ids)

    def add(self, doc_id: int, text: str) -> None:
        """Index one chunk. Incremental: only counts are appended, nothing is recomputed."""
        tokens = tokenize(text)
        position = len(self.doc_ids)              # internal position of this document
        self.doc_ids.append(doc_id)
        self.doc_len.append(len(tokens))
        self.total_len += len(tokens)
        for term, tf in Counter(tokens).items():  # tf = how often the term occurs in this chunk
            self.postings[term][position] = tf

    def idf(self, term: str) -> float:
        """ln(1 + (N - n + 0.5) / (n + 0.5)); n = number of documents containing the term."""
        n = len(self.postings.get(term, {}))      # .get: do not create empty postings for unknown words
        return math.log(1 + (self.n_docs - n + 0.5) / (n + 0.5))

    def search(self, query: str, k: int = cfg["retrieval"]["top_k"]) -> list[tuple[int, float]]:
        """Top-k (chunk_id, score), best first. Documents without any query term are not returned."""
        if self.n_docs == 0:
            return []
        avgdl = self.total_len / self.n_docs
        scores: dict[int, float] = defaultdict(float)
        for term in set(tokenize(query)):         # set: a word repeated in the query counts once
            postings = self.postings.get(term)
            if not postings:
                continue                          # word not in the corpus: contributes nothing
            idf = self.idf(term)
            for position, tf in postings.items():
                length_norm = 1 - self.b + self.b * self.doc_len[position] / avgdl
                scores[position] += idf * tf * (self.k1 + 1) / (tf + self.k1 * length_norm)
        best = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:k]
        return [(self.doc_ids[position], score) for position, score in best]

    # ------------------------------------------------------------------ persistence
    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")                   # write fully, then rename (no half files)
        with tmp.open("wb") as f:
            pickle.dump({"k1": self.k1, "b": self.b, "doc_ids": self.doc_ids, "doc_len": self.doc_len,
                         "total_len": self.total_len, "postings": dict(self.postings)}, f)
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path) -> "BM25":
        with path.open("rb") as f:
            state = pickle.load(f)
        bm = cls(state["k1"], state["b"])
        bm.doc_ids, bm.doc_len, bm.total_len = state["doc_ids"], state["doc_len"], state["total_len"]
        bm.postings = defaultdict(dict, state["postings"])
        return bm


INDEX_PATH = cfg.path("index_dir") / "bm25.pkl"


def update_from_db(conn) -> tuple[BM25, int]:
    """Load the saved index and add every ORIGINAL chunk it does not contain yet; returns
    (index, number of chunks added). Near-duplicates (near_duplicate_of not NULL) are left out:
    they would inflate n(q) and fill the top-k with copies of the same text.

    Chunk ids only grow, so "not indexed yet" = chunk_id > the largest indexed id. If the saved
    index knows ids the database does not have (database rebuilt), start from an empty index.
    """
    bm = BM25.load(INDEX_PATH) if INDEX_PATH.exists() else BM25()
    max_db_id = conn.execute("SELECT COALESCE(MAX(chunk_id), -1) FROM chunks").fetchone()[0]
    last_indexed = max(bm.doc_ids, default=-1)
    if last_indexed > max_db_id or (bm.k1, bm.b) != (BM25_CFG["k1"], BM25_CFG["b"]):
        log.info("BM25 index does not match the database or the config: rebuilding")
        bm, last_indexed = BM25(), -1
    rows = conn.execute("SELECT chunk_id, text FROM chunks WHERE chunk_id > ? AND near_duplicate_of IS NULL "
                        "ORDER BY chunk_id", (last_indexed,)).fetchall()
    for row in rows:
        bm.add(row["chunk_id"], row["text"])
    if rows:
        bm.save(INDEX_PATH)
    log.info("BM25: %d chunks added, %d indexed, %d distinct terms", len(rows), bm.n_docs, len(bm.postings))
    return bm, len(rows)


if __name__ == "__main__":
    # Self-test = the worked example in the docstring
    bm = BM25(k1=1.5, b=0.75)
    bm.add(1, "apple revenue grew")
    bm.add(2, "revenue revenue fell")
    bm.add(3, "microsoft revenue rose in fiscal year")
    results = bm.search("apple revenue")
    for doc_id, score in results:
        print(doc_id, round(score, 3))
    assert [(d, round(s, 3)) for d, s in results] == [(1, 1.256), (2, 0.207), (3, 0.109)], results
    assert bm.search("nvidia") == []                       # unknown word: no results
    print("self-test passed")

    # Real corpus: python -m src.retrieval.bm25 "your query"
    import sys

    from src.storage.db import connect
    if len(sys.argv) > 1:
        conn = connect()
        try:
            index, _ = update_from_db(conn)
            for chunk_id, score in index.search(sys.argv[1], k=5):
                row = conn.execute("SELECT ticker, form, fiscal_period, section_title, text FROM chunk_view "
                                   "WHERE chunk_id = ?", (chunk_id,)).fetchone()
                print(f"\n{score:6.2f}  #{chunk_id} {row['ticker']} {row['form']} {row['fiscal_period']} | "
                      f"{row['section_title'][:50]}\n        {row['text'][:160]!r}")
        finally:
            conn.close()

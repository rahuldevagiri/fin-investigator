"""Dense (semantic) retrieval: sentence-transformers embeddings + a FAISS index.

HOW IT WORKS
- An encoder (BAAI/bge-small-en-v1.5, 384 dimensions, max. 512 tokens) turns each chunk into a
  vector. Texts with similar MEANING get vectors that point in similar directions, even without
  shared words ("how much did Microsoft pay for the game company" ~ "purchase price of
  Activision Blizzard").
- Vectors are L2-normalised, so the inner product equals the cosine similarity.
- FAISS stores the vectors and finds the k vectors with the highest inner product to the query.
    flat: IndexFlatIP compares the query with EVERY vector: exact, O(N) per query.
    hnsw: IndexHNSWFlat builds a navigable small-world graph and searches it greedily:
          approximate (may miss a neighbour), much faster for large N. Compared in Phase 9 (G).
- IndexIDMap2 stores our chunk_id with every vector (add_with_ids), so a FAISS result is
  directly a chunk_id in SQLite.

CONTEXTUAL HEADER: a chunk is embedded as "Apple 10-K FY2024 | Item 1A. Risk Factors\n<text>".
Many chunks never name the company or the section ("We face intense competition ..."); the
header puts that context into the vector.

QUERY PREFIX: bge v1.5 is trained with an instruction in front of short queries (config); the
passages are embedded without it.

INCREMENTAL: like BM25, only original chunks with a chunk_id above the largest indexed id are
embedded and added. One index file per model and index type.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import faiss
import numpy as np

from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
DENSE = cfg["retrieval"]["dense"]


@lru_cache(maxsize=2)
def get_model(model_name: str = DENSE["model_name"]):
    from sentence_transformers import SentenceTransformer   # slow import: only when needed
    return SentenceTransformer(model_name, device="cpu")


def index_path(model_name: str = DENSE["model_name"], index_type: str = DENSE["index_type"]) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", model_name.lower()).strip("-")
    return cfg.path("index_dir") / f"dense_{slug}_{index_type}.faiss"


def passage_text(row) -> str:
    """Text that is embedded for a chunk (with or without the contextual header)."""
    if not DENSE["contextual_header"]:
        return row["text"]
    header = f"{row['company'] or row['ticker']} {row['form']} {row['fiscal_period']} | {row['section_title'] or ''}"
    return f"{header.strip()}\n{row['text']}"


def embed(texts: list[str], model_name: str = DENSE["model_name"], show_progress: bool = False) -> np.ndarray:
    """L2-normalised float32 vectors, one row per text."""
    vectors = get_model(model_name).encode(texts, batch_size=DENSE["batch_size"], normalize_embeddings=True,
                                           convert_to_numpy=True, show_progress_bar=show_progress)
    return vectors.astype(np.float32)


def new_index(dim: int, index_type: str = DENSE["index_type"]) -> faiss.Index:
    if index_type == "flat":
        base = faiss.IndexFlatIP(dim)
    elif index_type == "hnsw":
        base = faiss.IndexHNSWFlat(dim, DENSE["hnsw_m"], faiss.METRIC_INNER_PRODUCT)
        base.hnsw.efSearch = DENSE["hnsw_ef_search"]
    else:
        raise ValueError(f"unknown index_type {index_type!r} (flat | hnsw)")
    return faiss.IndexIDMap2(base)


def indexed_ids(index: faiss.Index) -> np.ndarray:
    return faiss.vector_to_array(index.id_map)


def update_from_db(conn, model_name: str = DENSE["model_name"],
                   index_type: str = DENSE["index_type"]) -> tuple[faiss.Index, int]:
    """Load the saved index and embed + add every original chunk it does not contain yet."""
    path = index_path(model_name, index_type)
    index = faiss.read_index(str(path)) if path.exists() else None
    max_db_id = conn.execute("SELECT COALESCE(MAX(chunk_id), -1) FROM chunks").fetchone()[0]
    last_indexed = int(indexed_ids(index).max()) if index is not None and index.ntotal else -1
    if last_indexed > max_db_id:
        log.info("Dense index has ids the database does not have: rebuilding")
        index, last_indexed = None, -1
    rows = conn.execute("""SELECT chunk_id, text, company, ticker, form, fiscal_period, section_title
                           FROM chunk_view WHERE chunk_id > ? AND near_duplicate_of IS NULL
                           ORDER BY chunk_id""", (last_indexed,)).fetchall()
    if rows:
        vectors = embed([passage_text(r) for r in rows], model_name, show_progress=len(rows) > 100)
        if index is None:
            index = new_index(vectors.shape[1], index_type)
        index.add_with_ids(vectors, np.array([r["chunk_id"] for r in rows], dtype=np.int64))
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        faiss.write_index(index, str(tmp))
        tmp.replace(path)
    log.info("Dense (%s, %s): %d chunks added, %d indexed", model_name, index_type, len(rows),
             index.ntotal if index is not None else 0)
    return index, len(rows)


def search(index: faiss.Index, query: str, k: int = cfg["retrieval"]["top_k"],
           model_name: str = DENSE["model_name"]) -> list[tuple[int, float]]:
    """Top-k (chunk_id, cosine similarity), best first."""
    prefix = DENSE["query_prefix"] if model_name == DENSE["model_name"] else ""
    scores, ids = index.search(embed([prefix + query], model_name), k)
    return [(int(i), float(s)) for i, s in zip(ids[0], scores[0]) if i != -1]


if __name__ == "__main__":
    # python -m src.retrieval.dense "your query"   (builds/updates the index first)
    import sys

    from src.storage.db import connect
    conn = connect()
    try:
        index, _ = update_from_db(conn)
        if len(sys.argv) > 1:
            for chunk_id, score in search(index, sys.argv[1], k=5):
                row = conn.execute("SELECT ticker, form, fiscal_period, section_title, text FROM chunk_view "
                                   "WHERE chunk_id = ?", (chunk_id,)).fetchone()
                print(f"\n{score:6.3f}  #{chunk_id} {row['ticker']} {row['form']} {row['fiscal_period']} | "
                      f"{row['section_title'][:50]}\n        {row['text'][:160]!r}")
    finally:
        conn.close()

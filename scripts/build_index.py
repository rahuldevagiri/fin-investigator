"""Incremental ingestion pipeline: every document -> SQLite, with per-stage timings.

For each document (manifest order: oldest filing first):
  1. hash     SHA-256 of the file; already in the DB -> skip (exact duplicate / already indexed)
  2. parse    load_document (HTML / TXT / PDF / JSON)
  3. chunk    512-token windows with 64-token overlap
  4. classify document type (majority vote) + section type per chunk (TF-IDF + LR)
  5. dedup    MinHash + LSH against every chunk stored so far; a duplicate is linked to its
              original (chunks.near_duplicate_of) - only within the same company and only for
              chunks with >= dedup.min_tokens tokens (step 2.6 policy)
  6. extract  spaCy entities + rule-based relations (not for XBRL JSON: already structured)
  7. store    one transaction per document
  8. bm25     add the new original chunks to the BM25 index (incremental)
  9. embed    embed the new original chunks and add them to the FAISS index (incremental)
Indexes live in data/processed/index/. A later phase adds the entity graph.

"Incremental": a second run only processes files whose hash is new. The LSH index is rebuilt
from the stored chunks at start-up, so new documents are compared with everything indexed.

Run:
  python -m scripts.build_index                       all manifest documents
  python -m scripts.build_index --files path1 path2   extra files (e.g. uploads)
  python -m scripts.build_index --rebuild             delete the database first
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

from src.ingest.chunker import chunk_document
from src.ingest.classify import predict_doc_type, predict_sections
from src.ingest.dedup import LSHIndex, MinHasher, shingles
from src.ingest.extract import dedupe_relations, extract
from src.ingest.loader import load_document
from src.ingest.metadata import metadata_for
from src.ingest.section_labels import section_label
from src.retrieval.bm25 import INDEX_PATH as BM25_PATH
from src.retrieval.bm25 import update_from_db as update_bm25
from src.retrieval.dense import index_path as dense_index_path
from src.retrieval.dense import update_from_db as update_dense
from src.storage.db import connect, find_document_by_sha, insert_document, next_chunk_id
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger("build_index")
cfg = load_config()
D = cfg["dedup"]
STAGES = ["hash", "parse", "chunk", "classify", "dedup", "extract", "store", "bm25", "embed"]


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class DedupIndex:
    """LSH index over stored chunks, remembering which company each chunk belongs to."""

    def __init__(self, conn):
        self.hasher = MinHasher()
        self.lsh = LSHIndex()
        self.company_of: dict[int, str] = {}
        rows = conn.execute("""SELECT c.chunk_id, c.text, d.ticker FROM chunks c JOIN documents d USING (doc_id)
                               WHERE c.n_tokens >= ? AND d.form != 'XBRL-FACTS'""", (D["min_tokens"],)).fetchall()
        for row in rows:
            self.add(row["chunk_id"], row["text"], row["ticker"])
        log.info("Dedup index rebuilt from %d stored chunks", len(rows))

    def add(self, chunk_id: int, text: str, ticker: str, signature=None) -> None:
        sig = signature if signature is not None else self.hasher.signature(shingles(text))
        self.lsh.add(chunk_id, sig)
        self.company_of[chunk_id] = ticker

    def check_and_add(self, chunk_id: int, text: str, ticker: str) -> int | None:
        """Return the id of the original if this chunk is a near-duplicate, then index it."""
        sig = self.hasher.signature(shingles(text))
        best = None
        for cand in self.lsh.candidates(sig):
            if D["same_company_only"] and self.company_of[cand] != ticker:
                continue
            sim = float((sig == self.lsh.signatures[cand]).mean())
            if sim >= D["jaccard_threshold"] and (best is None or sim > best[1]):
                best = (cand, sim)
        self.add(chunk_id, text, ticker, sig)
        return best[0] if best else None


def guess_company(text: str) -> tuple[str, int]:
    """For uploads without a manifest row: the configured company named most often in the text
    (ticker, number of mentions), or ("", 0) if none reaches upload.min_company_mentions."""
    counts = {c["ticker"]: len(re.findall(r"\b" + re.escape(c["name"].split()[0]) + r"\b", text, re.IGNORECASE))
              for c in cfg["companies"]}
    ticker, n = max(counts.items(), key=lambda item: item[1])
    return (ticker, n) if n >= cfg["upload"]["min_company_mentions"] else ("", n)


def process(path: Path, conn, dedup: DedupIndex, timings: dict) -> dict:
    """Run all stages for one file; returns a summary dict (status "added" or "skipped")."""
    t = time.perf_counter()

    def lap(stage):                       # add the time since the last lap to this stage
        nonlocal t
        now = time.perf_counter()
        timings[stage] += now - t
        t = now

    sha = sha256_of(path)
    existing = find_document_by_sha(conn, sha)
    lap("hash")
    if existing:
        log.info("SKIP %s (already indexed as doc_id %d)", path.name, existing["doc_id"])
        return {"status": "skipped", "doc_id": existing["doc_id"], "file": path.name,
                "reason": f"exact duplicate: same SHA-256 as doc_id {existing['doc_id']} ({existing['source_path']})"}

    rel_path = path.relative_to(PROJECT_ROOT).as_posix() if path.is_relative_to(PROJECT_ROOT) else str(path)
    meta = metadata_for(rel_path)
    parsed = load_document(path)
    company_source = "manifest" if meta["in_manifest"] else "unknown"
    if not meta["ticker"]:
        ticker, mentions = guess_company(parsed.text)
        if ticker:
            company = next(c for c in cfg["companies"] if c["ticker"] == ticker)
            meta.update(ticker=ticker, cik=company["cik"], company=company["name"])
            company_source = f"guessed from text ({mentions} mentions of {company['name'].split()[0]})"
    lap("parse")
    chunks = chunk_document(parsed)
    lap("chunk")

    is_xbrl = parsed.format == "json"
    texts = [c.text for c in chunks]
    predicted_type, vote_share = ("XBRL-FACTS", 1.0) if is_xbrl else predict_doc_type(texts)
    if not meta["form"]:                  # uploads have no manifest row: use the prediction
        meta["form"] = predicted_type
    predicted_sections = [""] * len(chunks) if is_xbrl else predict_sections(texts)
    lap("classify")

    first_id = next_chunk_id(conn)
    chunk_ids = list(range(first_id, first_id + len(chunks)))
    chunk_info = []
    for cid, c, pred in zip(chunk_ids, chunks, predicted_sections):
        dup_of = None
        if not is_xbrl and c.n_tokens >= D["min_tokens"]:
            dup_of = dedup.check_and_add(cid, c.text, meta["ticker"])
        chunk_info.append({"section_label": section_label(meta["form"], c.part, c.item),
                           "predicted_section": pred, "near_duplicate_of": dup_of})
    lap("dedup")

    if is_xbrl:
        entities, relations = [[] for _ in chunks], [[] for _ in chunks]
    else:
        results = extract(texts, meta["company"] or meta["ticker"] or "the company")
        entities = [ents for ents, _ in results]
        # chunks overlap: keep each (relation, evidence) only at its first chunk
        seen, relations = set(), []
        for _, rels in results:
            kept = [r for r in dedupe_relations(rels)
                    if (key := tuple(r.values())) not in seen and not seen.add(key)]
            relations.append(kept)
    lap("extract")

    doc_id = insert_document(conn, parsed, chunks, meta, sha, chunk_ids=chunk_ids, chunk_info=chunk_info,
                             section_labels=[section_label(meta["form"], s.part, s.item) for s in parsed.sections],
                             predicted_doc_type=predicted_type, entities=entities, relations=relations)
    lap("store")

    summary = {"status": "added", "doc_id": doc_id, "file": path.name, "ticker": meta["ticker"],
               "company_source": company_source, "form": meta["form"], "predicted_type": predicted_type,
               "vote_share": round(vote_share, 2), "chunks": len(chunks),
               "near_duplicates": sum(i["near_duplicate_of"] is not None for i in chunk_info),
               "entities": sum(map(len, entities)), "relations": sum(map(len, relations)), "facts": len(parsed.facts)}
    log.info("ADD  %s", summary)
    return summary


def index_files(paths: list[Path]) -> dict:
    """Index the given files incrementally (all stages + BM25 + FAISS); returns the build report
    with one summary per file under "documents". Used by main() and by the app's Upload tab."""
    start = time.perf_counter()
    conn = connect()
    try:
        dedup = DedupIndex(conn)
        timings = defaultdict(float)
        documents = [process(p, conn, dedup, timings) for p in paths]
        t = time.perf_counter()
        update_bm25(conn)                 # adds only chunks the BM25 index does not have yet
        timings["bm25"] += time.perf_counter() - t
        t = time.perf_counter()
        update_dense(conn)                # embeds only chunks the FAISS index does not have yet
        timings["embed"] += time.perf_counter() - t
    finally:
        conn.close()
    added = [d for d in documents if d["status"] == "added"]
    return {"files_seen": len(paths), "files_added": len(added), "files_skipped": len(paths) - len(added),
            "total_seconds": round(time.perf_counter() - start, 1),
            "seconds_per_stage": {s: round(timings[s], 2) for s in STAGES},
            "doc_type_errors": [a for a in added if a["form"] != a["predicted_type"]],
            "totals": dict(sum((Counter({k: a[k] for k in ("chunks", "near_duplicates", "entities",
                                                             "relations", "facts")}) for a in added), Counter())),
            "documents": documents,
            "config_hash": cfg.hash}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--files", nargs="*", help="extra files to index (default: the manifest)")
    parser.add_argument("--rebuild", action="store_true", help="delete the database first")
    args = parser.parse_args()

    db_path = cfg.path("db")
    if args.rebuild:
        for path in (db_path, BM25_PATH, dense_index_path()):   # indexes are derived from the database
            if path.exists():
                path.unlink()
                log.info("Deleted %s", path)

    if args.files:
        paths = [Path(p).resolve() for p in args.files]
    else:
        with cfg.path("manifest").open(encoding="utf-8") as f:
            rows = sorted(csv.DictReader(f), key=lambda r: (r["filing_date"] or "9999", r["local_path"]))
        paths = [PROJECT_ROOT / r["local_path"] for r in rows]

    report = index_files(paths)
    log.info("Build report: %s", json.dumps({k: v for k, v in report.items() if k != "documents"}, indent=2))
    if report["files_added"]:             # keep the report of the last run that changed something
        out = cfg.path("results_dir") / "build_index_report.json"
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

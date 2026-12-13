"""SQLite storage for documents, sections, chunks, XBRL facts, entities and relations.

Why SQLite: one file, no server, part of Python's standard library, SQL queries for metadata
filters (company, form, period, section). Vectors live in FAISS and raw files on disk; SQLite
holds everything else and the IDs that connect them (chunk_id = FAISS vector id, step P3).

Design: each fact is stored once ("normalised"). A chunk stores its doc_id, and its company,
form and period are read from the documents table with a JOIN (see the chunk_view view).

Inspect the database from PowerShell:
    python -m src.storage.db "SELECT ticker, form, fiscal_period, n_chunks FROM document_summary"
"""
from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    doc_id          INTEGER PRIMARY KEY,
    sha256          TEXT NOT NULL UNIQUE,     -- exact-duplicate check: same bytes = same hash
    source_path     TEXT NOT NULL,
    format          TEXT NOT NULL,            -- html | txt | pdf | json
    ticker          TEXT, cik TEXT, company TEXT,
    form            TEXT,                     -- 10-K | 10-Q | 8-K | XBRL-FACTS | (upload: predicted)
    fiscal_period   TEXT,                     -- e.g. FY2024, Q1 FY2024, Q4 FY2024
    report_date     TEXT,                     -- end of the period the document reports on
    event_date      TEXT,                     -- 8-K release day
    filing_date     TEXT,
    accession       TEXT,
    url             TEXT,
    in_manifest     INTEGER NOT NULL DEFAULT 0,
    n_chars         INTEGER, n_tables INTEGER,
    predicted_doc_type TEXT,                  -- filled by the classifier (step 2.7)
    added_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sections (
    section_id      INTEGER PRIMARY KEY,
    doc_id          INTEGER NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    section_index   INTEGER NOT NULL,
    title TEXT, part TEXT, item TEXT,
    start_char      INTEGER, end_char INTEGER,
    section_label   TEXT                      -- canonical label, e.g. "risk_factors" (step 2.7)
);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id        INTEGER PRIMARY KEY,      -- also the vector id in FAISS (P3)
    doc_id          INTEGER NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    chunk_index     INTEGER NOT NULL,
    section_title TEXT, part TEXT, item TEXT,
    text            TEXT NOT NULL,
    start_char      INTEGER NOT NULL,         -- exact position in the document text (citations)
    end_char        INTEGER NOT NULL,
    n_tokens        INTEGER NOT NULL,
    section_label   TEXT,                     -- weak label from the SEC item heading (step 2.7)
    predicted_section TEXT,                   -- TF-IDF + LR prediction (the only label for uploads)
    near_duplicate_of INTEGER REFERENCES chunks(chunk_id)   -- step 2.6 (NULL = original)
);

CREATE TABLE IF NOT EXISTS facts (
    fact_id         INTEGER PRIMARY KEY,
    doc_id          INTEGER NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    ticker TEXT, taxonomy TEXT, concept TEXT, metric TEXT, label TEXT, unit TEXT,
    start TEXT, "end" TEXT, period_type TEXT,
    value           REAL,
    form TEXT, accession TEXT, filed TEXT, filing_fy INTEGER, filing_fp TEXT
);

CREATE TABLE IF NOT EXISTS entities (           -- step 2.8
    entity_id       INTEGER PRIMARY KEY,
    chunk_id        INTEGER NOT NULL REFERENCES chunks(chunk_id) ON DELETE CASCADE,
    text TEXT, label TEXT, start_char INTEGER, end_char INTEGER
);

CREATE TABLE IF NOT EXISTS relations (          -- step 2.8
    relation_id     INTEGER PRIMARY KEY,
    chunk_id        INTEGER NOT NULL REFERENCES chunks(chunk_id) ON DELETE CASCADE,
    subject TEXT, predicate TEXT, object TEXT,
    scope TEXT,                               -- qualifier: "Data Center", "GAAP", "Microsoft Cloud" ...
    value TEXT, unit TEXT, period TEXT,
    evidence        TEXT                      -- the sentence the relation was extracted from
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc   ON chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_facts_lookup ON facts(ticker, metric, "end");
CREATE INDEX IF NOT EXISTS idx_rel_subject  ON relations(subject, predicate);

-- Convenience views: chunk + its document's metadata, and one summary row per document
CREATE VIEW IF NOT EXISTS chunk_view AS
    SELECT c.*, d.ticker, d.company, d.form, d.fiscal_period, d.report_date, d.filing_date,
           d.format, d.source_path
    FROM chunks c JOIN documents d USING (doc_id);

CREATE VIEW IF NOT EXISTS document_summary AS
    SELECT d.doc_id, d.ticker, d.form, d.fiscal_period, d.format,
           (SELECT COUNT(*) FROM sections s WHERE s.doc_id = d.doc_id) AS n_sections,
           (SELECT COUNT(*) FROM chunks c WHERE c.doc_id = d.doc_id)   AS n_chunks,
           (SELECT COUNT(*) FROM facts f WHERE f.doc_id = d.doc_id)    AS n_facts,
           (SELECT COUNT(*) FROM chunks c WHERE c.doc_id = d.doc_id
                AND c.near_duplicate_of IS NOT NULL)                   AS n_dup_chunks,
           (SELECT COUNT(*) FROM relations r JOIN chunks c USING (chunk_id)
                WHERE c.doc_id = d.doc_id)                             AS n_relations,
           d.predicted_doc_type, d.n_chars, d.added_at
    FROM documents d;
"""


def connect(db_path: str | Path | None = None, check_same_thread: bool = True) -> sqlite3.Connection:
    """Open (and if needed create) the database; rows can be read like dicts: row["ticker"].

    check_same_thread=False lets the Streamlit app reuse one connection across its script
    threads (one user, so no concurrent writes)."""
    path = Path(db_path) if db_path else cfg.path("db")
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")     # SQLite enforces REFERENCES only when asked
    conn.executescript(SCHEMA)
    return conn


def find_document_by_sha(conn: sqlite3.Connection, sha256: str) -> sqlite3.Row | None:
    """Return the stored document with exactly these bytes, or None (exact-duplicate check)."""
    return conn.execute("SELECT * FROM documents WHERE sha256 = ?", (sha256,)).fetchone()


def next_chunk_id(conn: sqlite3.Connection) -> int:
    """The id the next stored chunk will get. The pipeline assigns chunk ids BEFORE storing, so a
    near-duplicate can point to an earlier chunk of the same document in the same transaction."""
    return conn.execute("SELECT COALESCE(MAX(chunk_id), -1) + 1 FROM chunks").fetchone()[0]


def insert_document(conn: sqlite3.Connection, parsed, chunks, meta: dict, sha256: str,
                    chunk_ids: list[int] | None = None, chunk_info: list[dict] | None = None,
                    section_labels: list[str] | None = None, predicted_doc_type: str = "",
                    entities: list[list[dict]] | None = None,
                    relations: list[list[dict]] | None = None) -> int:
    """Store one document with everything derived from it in ONE transaction.

    chunk_info[i]: {"section_label", "predicted_section", "near_duplicate_of"} for chunks[i];
    entities[i] / relations[i]: what step 2.8 extracted from chunks[i].
    If anything fails, nothing is stored (no half-indexed documents). Returns the new doc_id.
    """
    n = len(chunks)
    chunk_ids = chunk_ids if chunk_ids is not None else list(range(next_chunk_id(conn), next_chunk_id(conn) + n))
    chunk_info = chunk_info or [{} for _ in range(n)]
    section_labels = section_labels or [None] * len(parsed.sections)
    entities = entities or [[] for _ in range(n)]
    relations = relations or [[] for _ in range(n)]

    with conn:                                   # commits on success, rolls back on an exception
        cur = conn.execute(
            """INSERT INTO documents (sha256, source_path, format, ticker, cik, company, form,
                   fiscal_period, report_date, event_date, filing_date, accession, url,
                   in_manifest, n_chars, n_tables, predicted_doc_type, added_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (sha256, parsed.source_path, parsed.format, meta["ticker"], meta["cik"],
             meta["company"], meta["form"], meta["fiscal_period"], meta["report_date"],
             meta["event_date"], meta["filing_date"], meta["accession"], meta["url"],
             int(meta["in_manifest"]), len(parsed.text), parsed.n_tables, predicted_doc_type,
             datetime.now(timezone.utc).isoformat(timespec="seconds")))
        doc_id = cur.lastrowid

        conn.executemany(
            """INSERT INTO sections (doc_id, section_index, title, part, item, start_char, end_char,
                   section_label) VALUES (?,?,?,?,?,?,?,?)""",
            [(doc_id, i, s.title, s.part, s.item, s.start_char, s.start_char + len(s.text), label)
             for i, (s, label) in enumerate(zip(parsed.sections, section_labels))])

        conn.executemany(
            """INSERT INTO chunks (chunk_id, doc_id, chunk_index, section_title, part, item, text,
                   start_char, end_char, n_tokens, section_label, predicted_section, near_duplicate_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(cid, doc_id, c.chunk_index, c.section_title, c.part, c.item, c.text,
              c.start_char, c.end_char, c.n_tokens, info.get("section_label"),
              info.get("predicted_section"), info.get("near_duplicate_of"))
             for cid, c, info in zip(chunk_ids, chunks, chunk_info)])

        conn.executemany(
            "INSERT INTO entities (chunk_id, text, label, start_char, end_char) VALUES (?,?,?,?,?)",
            [(cid, e["text"], e["label"], e["start_char"], e["end_char"])
             for cid, ents in zip(chunk_ids, entities) for e in ents])

        conn.executemany(
            """INSERT INTO relations (chunk_id, subject, predicate, object, scope, value, unit, period,
                   evidence) VALUES (?,?,?,?,?,?,?,?,?)""",
            [(cid, r["subject"], r["predicate"], r["object"], r["scope"], r["value"], r["unit"],
              r["period"], r["evidence"]) for cid, rels in zip(chunk_ids, relations) for r in rels])

        conn.executemany(
            """INSERT INTO facts (doc_id, ticker, taxonomy, concept, metric, label, unit, start,
                   "end", period_type, value, form, accession, filed, filing_fy, filing_fp)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(doc_id, meta["ticker"], f["taxonomy"], f["concept"], f["metric"], f["label"],
              f["unit"], f["start"], f["end"], f["period_type"], f["value"], f["form"],
              f["accession"], f["filed"], f["filing_fy"], f["filing_fp"]) for f in parsed.facts])
    return doc_id


def print_query(sql: str, db_path: str | Path | None = None, max_rows: int = 50) -> None:
    """Run a SELECT and print the rows as a simple table (for inspection from the terminal)."""
    conn = connect(db_path)
    try:
        rows = conn.execute(sql).fetchmany(max_rows)
    finally:
        conn.close()            # Windows keeps the file locked while a connection is open
    if not rows:
        print("(no rows)")
        return
    columns = rows[0].keys()
    widths = [max(len(str(c)), *(len(str(r[c])[:60]) for r in rows)) for c in columns]
    print(" | ".join(str(c).ljust(w) for c, w in zip(columns, widths)))
    print("-+-".join("-" * w for w in widths))
    for r in rows:
        print(" | ".join(str(r[c])[:60].ljust(w) for c, w in zip(columns, widths)))


if __name__ == "__main__":
    print_query(sys.argv[1] if len(sys.argv) > 1 else "SELECT * FROM document_summary")

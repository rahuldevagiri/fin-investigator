"""Load .txt files: EDGAR complete-submission files (SGML) and ordinary plain-text files.

An EDGAR submission .txt is a container (SGML format) holding every document of a filing:

    <DOCUMENT>
    <TYPE>EX-99.1          <- which document this is
    ...
    <TEXT>
    ...content (here: the press release, written in HTML)...
    </TEXT>
    </DOCUMENT>
    <DOCUMENT>
    <TYPE>EX-101.SCH       <- XBRL schema, images, ZIP ... (not prose, skipped)
    ...

We keep only the document types listed in the config (EX-99.1 = the earnings press release).
If its content is HTML we reuse the HTML loader's cleaning (one parser, one set of rules).
A .txt without <DOCUMENT> blocks (e.g. an uploaded note) is treated as plain text.

Try it:  python -m src.ingest.txt_loader data/raw/AAPL/8-K_Q4_FY2024_0000320193-24-000120.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from src.ingest.html_loader import TABLE_END, TABLE_START, html_to_lines
from src.ingest.models import ParsedDocument, Section
from src.ingest.normalize import normalize_text
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()

KEEP_TYPES = set(cfg["ingest"]["txt_exhibit_types"])

DOCUMENT_RE = re.compile(r"<DOCUMENT>(.*?)</DOCUMENT>", re.DOTALL | re.IGNORECASE)
TYPE_RE = re.compile(r"<TYPE>\s*([^\s<]+)", re.IGNORECASE)
TEXT_RE = re.compile(r"<TEXT>(.*?)</TEXT>", re.DOTALL | re.IGNORECASE)
LOOKS_LIKE_HTML = re.compile(r"<(html|body|table|p|div)\b", re.IGNORECASE)


def split_submission(raw_text: str) -> list[tuple[str, str]]:
    """Return (type, content) for every <DOCUMENT> block of an EDGAR submission file."""
    documents = []
    for block in DOCUMENT_RE.findall(raw_text):
        doc_type = TYPE_RE.search(block)
        content = TEXT_RE.search(block)
        documents.append((doc_type.group(1).upper() if doc_type else "UNKNOWN",
                          content.group(1) if content else ""))
    return documents


def content_to_text(content: str) -> str:
    """Clean one document's content: HTML -> lines via the HTML loader, else plain normalisation."""
    if LOOKS_LIKE_HTML.search(content):
        lines, _ = html_to_lines(content.encode("utf-8"))
        # table markers are only needed for heading detection; drop them here
        return "\n".join(line for line in lines if line not in (TABLE_START, TABLE_END))
    return normalize_text(content)


def load_txt(path: str | Path) -> ParsedDocument:
    """Load a .txt file as a ParsedDocument (one section per kept exhibit, or one for plain text)."""
    path = Path(path)
    raw_text = path.read_bytes().decode("utf-8", errors="replace")
    documents = split_submission(raw_text)

    if not documents:
        # Ordinary text file (e.g. an upload): one untitled section
        sections = [Section(title="", text=normalize_text(raw_text))]
    else:
        kept = [(t, c) for t, c in documents if t in KEEP_TYPES]
        if not kept:
            log.warning("%s: no document of type %s; keeping the first document instead",
                        path.name, sorted(KEEP_TYPES))
            kept = documents[:1]
        sections = [Section(title=f"Exhibit {t.removeprefix('EX-')}" if t.startswith("EX-") else t,
                            text=content_to_text(c))
                    for t, c in kept]

    doc = ParsedDocument(source_path=str(path), format="txt", sections=sections)
    log.info("Loaded %s: %d of %d embedded documents kept, %d chars",
             path.name, len(sections), len(documents), len(doc.finalize().text))
    return doc


if __name__ == "__main__":
    document = load_txt(sys.argv[1])
    for s in document.sections:
        print(f"--- {s.title or '(plain text)'}: {len(s.text)} chars")
        print(s.text[:1500])

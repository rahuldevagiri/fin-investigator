"""Load a PDF with pypdf: one section per page, so citations can name the page.

Limitation (documented in VIVA_NOTES): PDF stores positioned characters, not structure. Text
extraction loses headings and table cells, so tables come out as loose numbers. That is why the
corpus uses the SEC's HTML versions; PDF support exists for uploads.

Try it:  python -m src.ingest.pdf_loader <some file>.pdf
"""
from __future__ import annotations

import sys
from pathlib import Path

from pypdf import PdfReader

from src.ingest.models import ParsedDocument, Section
from src.ingest.normalize import normalize_text
from src.utils.logging_setup import get_logger

log = get_logger(__name__)


def load_pdf(path: str | Path) -> ParsedDocument:
    """Load a PDF as a ParsedDocument with one section per non-empty page."""
    path = Path(path)
    reader = PdfReader(path)
    sections = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = normalize_text(page.extract_text() or "")
        if text:
            sections.append(Section(title=f"Page {page_number}", text=text))
    if not sections:
        log.warning("%s: no extractable text (scanned PDF? OCR is out of scope)", path.name)

    doc = ParsedDocument(source_path=str(path), format="pdf", sections=sections)
    log.info("Loaded %s: %d pages with text of %d, %d chars",
             path.name, len(sections), len(reader.pages), len(doc.finalize().text))
    return doc


if __name__ == "__main__":
    document = load_pdf(sys.argv[1])
    for s in document.sections:
        print(f"--- {s.title}: {len(s.text)} chars | {s.text[:200]!r}")

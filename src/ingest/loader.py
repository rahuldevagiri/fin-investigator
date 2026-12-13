"""One entry point for every supported file format.

The pipeline and the Upload tab only ever call load_document(path); the file extension decides
which loader runs. Adding a format = writing one loader + one line in LOADERS.
"""
from __future__ import annotations

from pathlib import Path

from src.ingest.html_loader import load_html
from src.ingest.models import ParsedDocument
from src.ingest.pdf_loader import load_pdf
from src.ingest.txt_loader import load_txt
from src.ingest.xbrl_loader import load_xbrl_json

# file extension -> loader function
LOADERS = {
    ".htm": load_html,
    ".html": load_html,
    ".txt": load_txt,
    ".pdf": load_pdf,
    ".json": load_xbrl_json,      # SEC XBRL company-facts format
}


def load_document(path: str | Path) -> ParsedDocument:
    """Load any supported file; raise ValueError for unsupported extensions."""
    extension = Path(path).suffix.lower()
    if extension not in LOADERS:
        raise ValueError(f"Unsupported file type '{extension}'. Supported: {', '.join(sorted(LOADERS))}")
    return LOADERS[extension](path)

"""Load an SEC HTML filing (10-K, 10-Q, or an 8-K exhibit) into clean text split into sections.

The five rules (each one fixes a problem we saw in the raw files, see VIVA_NOTES Phase 2):
1. Delete hidden elements (style="display:none"): they hold machine-readable XBRL metadata,
   not prose, e.g. "false2024FY0000320193P1Y...".
2. A section heading is a line that starts with "Item N." (e.g. "Item 7.", "ITEM 1A."), is short,
   and is NOT inside a table. The table of contents is a table, so its "Item 7." is skipped.
3. Track "Part I" / "Part II": in a 10-Q, Item 1 of Part I (Financial Statements) and Item 1 of
   Part II (Legal Proceedings) are different sections.
4. Each table row becomes one line "cell | cell | cell", so numbers stay next to their labels
   ("Total net sales | $391,035 | $383,285") instead of becoming a column of loose numbers.
5. Unicode normalisation (normalize.py), e.g. non-breaking spaces -> normal spaces.
6. Drop page furniture left over from the printed layout: page numbers, running footers
   ("Apple Inc. | 2024 Form 10-K | 21") and "Table of Contents" links.

Try it:  python -m src.ingest.html_loader data/raw/AAPL/10-K_FY2024_0000320193-24-000123.htm
"""
from __future__ import annotations

import re
import sys
import warnings
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, XMLParsedAsHTMLWarning

from src.ingest.models import ParsedDocument, Section
from src.ingest.normalize import normalize_line
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()

# Inline-XBRL files start with an XML header; parsing them with the HTML parser is intended.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

MAX_HEADING_CHARS = cfg["ingest"]["max_heading_chars"]

# Tags after which a line break belongs (block-level elements)
BLOCK_TAGS = ["p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr"]

# Markers we put around table text so that heading detection can skip table lines (rule 2)
TABLE_START, TABLE_END = "[[TABLE]]", "[[/TABLE]]"

# "Item 7.", "ITEM 1A. RISK FACTORS", "Item 7A - Quantitative ..." -> item number + rest of line
ITEM_RE = re.compile(r"^item\s+(\d{1,2}[a-c]?)\b\s*[.:\-]?\s*(.*)$", re.IGNORECASE)
# "PART I", "PART II - OTHER INFORMATION", "Part II Item 7" (running page header)
PART_RE = re.compile(r"^part\s+(iv|i{1,3})\b\s*[.:\-]?\s*(.*)$", re.IGNORECASE)

# Rule 6 (page furniture): lines that come from page breaks of the printed layout, not content.
PAGE_FURNITURE_RE = re.compile(
    r"^\d{1,3}$"                                          # page number alone (Microsoft, NVIDIA)
    r"|^table of contents$"                               # link back to the TOC (NVIDIA)
    r"|^.{0,40}\|\s*(19|20)\d{2} form 10-[kq]\s*\|\s*\d{1,3}$",   # "Apple Inc. | 2024 Form 10-K | 21"
    re.IGNORECASE)


# ----------------------------------------------------------------------------- tables

def _merge_symbol_cells(cells: list[str]) -> list[str]:
    """Glue '$' to the next cell and ')' or '%' to the previous one.

    Filings put symbols in their own cells: ["Total", "$", "391,035"] -> ["Total", "$391,035"].
    """
    merged: list[str] = []
    carry = ""
    for cell in cells:
        if cell == "$":
            carry = "$"
        elif cell in {")", "%", ")%"} and merged:
            merged[-1] += cell
        else:
            merged.append(carry + cell)
            carry = ""
    return merged


def table_to_lines(table) -> list[str]:
    """Rule 4: one line per table row, cells joined with ' | ', empty cells dropped."""
    lines = []
    for row in table.find_all("tr"):
        cells = [normalize_line(cell.get_text(" ")) for cell in row.find_all(["td", "th"])]
        cells = _merge_symbol_cells([c for c in cells if c])
        if cells:
            lines.append(" | ".join(cells))
    return lines


# ----------------------------------------------------------------------------- text lines

def html_to_lines(raw: bytes) -> tuple[list[str], int]:
    """Clean the HTML and return its text as a list of normalised lines (+ number of tables)."""
    soup = BeautifulSoup(raw, "lxml")

    # Remove things that are not visible document text
    for tag in soup(["script", "style", "head"]):
        tag.decompose()
    # Rule 1: hidden XBRL metadata
    for tag in soup.find_all(style=re.compile(r"display\s*:\s*none", re.IGNORECASE)):
        tag.decompose()

    # Rule 4: replace every table by its row-lines, wrapped in markers (innermost tables first)
    tables = soup.find_all("table")
    for table in reversed(tables):
        if table.parent is None:        # already removed as part of an outer table
            continue
        rows = table_to_lines(table)
        table.replace_with(NavigableString(
            "\n" + "\n".join([TABLE_START, *rows, TABLE_END]) + "\n") if rows else "\n")

    # Line breaks after block elements; inline tags (e.g. XBRL number tags) stay in their sentence
    for tag in soup.find_all(BLOCK_TAGS):
        tag.append("\n")

    lines = [normalize_line(line) for line in soup.get_text("").splitlines()]
    return [line for line in lines if line], len(tables)


# ----------------------------------------------------------------------------- sections

def _is_heading_candidate(line: str) -> bool:
    return len(line) <= MAX_HEADING_CHARS and not line.endswith((",", ";"))


def lines_to_sections(lines: list[str]) -> list[Section]:
    """Rules 2 and 3: split the lines into sections at 'Item N.' headings outside tables."""
    sections = [Section(title="")]          # text before the first heading = preamble
    part = ""
    in_table = False

    for i, line in enumerate(lines):
        if line == TABLE_START:
            in_table = True
            continue
        if line == TABLE_END:
            in_table = False
            continue
        if PAGE_FURNITURE_RE.match(line):
            continue                    # rule 6: page numbers, footers, "Table of Contents" links

        if not in_table and _is_heading_candidate(line):
            # "PART II" (possibly followed by "Item 7" on the same line, as in page headers)
            part_match = PART_RE.match(line)
            if part_match:
                part = part_match.group(1).upper()
                rest = part_match.group(2)
                if not ITEM_RE.match(rest):
                    continue            # a pure part heading; it is not section text
                line = rest

            item_match = ITEM_RE.match(line)
            if item_match:
                item = item_match.group(1).upper()
                title = line
                if not item_match.group(2) and i + 1 < len(lines) and len(lines[i + 1]) <= MAX_HEADING_CHARS:
                    title = f"{line} {lines[i + 1]}"   # "Item 7." with the title on the next line
                current = sections[-1]
                if (current.part, current.item) == (part, item):
                    continue            # repeated running header for the same section: ignore
                sections.append(Section(title=title, part=part, item=item))
                continue

        sections[-1].text += line + "\n"

    for section in sections:
        section.text = section.text.strip()
    return [s for s in sections if s.text or s.item]


def load_html(path: str | Path) -> ParsedDocument:
    """Load one HTML filing as a ParsedDocument (text with sections and row-text tables)."""
    path = Path(path)
    lines, n_tables = html_to_lines(path.read_bytes())
    doc = ParsedDocument(source_path=str(path), format="html",
                         sections=lines_to_sections(lines), n_tables=n_tables)
    log.info("Loaded %s: %d sections, %d tables, %d chars",
             path.name, len(doc.sections), n_tables, len(doc.finalize().text))
    return doc


if __name__ == "__main__":
    # Print the section outline of the given file
    document = load_html(sys.argv[1])
    for s in document.sections:
        print(f"{('Part ' + s.part) if s.part else '':8} {('Item ' + s.item) if s.item else 'preamble':9} "
              f"{len(s.text):>8} chars | {s.title[:70]}")

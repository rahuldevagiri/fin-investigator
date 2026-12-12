"""Text normalisation shared by all loaders.

Why each step (see also docs/VIVA_NOTES.md, Phase 2):
- Unicode NFKC turns look-alike characters into their plain form, e.g. the non-breaking space
  (\\xa0) that filings use between "Item 7." and its title becomes a normal space. Without it,
  "Item 7 Management" would not match the text.
- Curly quotes and dashes become ASCII, so "Apple’s" and "Apple's" are the same token for BM25.
- Runs of spaces/tabs collapse to one space; empty lines are dropped.
We do NOT lowercase, remove stop words or stem here: the stored text must stay readable for
citations. Each retriever applies its own tokenisation later.
"""
from __future__ import annotations

import re
import unicodedata

# Typographic characters -> plain ASCII equivalents
_CHAR_MAP = str.maketrans({
    "‘": "'", "’": "'",   # ‘ ’
    "“": '"', "”": '"',   # “ ”
    "–": "-", "—": "-",   # – —
    "―": "-",                  # ― horizontal bar (seen in NVIDIA press releases)
    "−": "-",                  # minus sign
    "•": "-",                  # bullet
    "​": "",                   # zero-width space
})
_SPACES = re.compile(r"[ \t\f\v]+")


def normalize_line(line: str) -> str:
    """Normalise one line of text (no newlines inside)."""
    line = unicodedata.normalize("NFKC", line)
    line = line.translate(_CHAR_MAP)
    return _SPACES.sub(" ", line).strip()


def normalize_text(text: str) -> str:
    """Normalise a multi-line text: every line cleaned, empty lines removed."""
    lines = (normalize_line(line) for line in text.splitlines())
    return "\n".join(line for line in lines if line)

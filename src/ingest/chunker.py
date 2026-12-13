"""Section-aware chunking with overlap, measured in the embedding model's tokens.

Rules:
- A chunk never crosses a section boundary (each section is chunked on its own).
- Windows of chunk_size_tokens tokens, overlapping by chunk_overlap_tokens (from the config).
- Every chunk records the exact character range it covers in ParsedDocument.text.

Try it:  python -m src.ingest.chunker
"""
from __future__ import annotations

from dataclasses import dataclass

from transformers import AutoTokenizer

from src.ingest.models import ParsedDocument, Section
from src.utils.config import load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()


@dataclass
class Chunk:
    chunk_index: int        # 0, 1, 2 ... within the document
    section_title: str
    part: str
    item: str
    text: str
    start_char: int         # position in ParsedDocument.text (inclusive)
    end_char: int           # position in ParsedDocument.text (exclusive)
    n_tokens: int


_tokenizer = None


def get_tokenizer():
    """Load the embedding model's tokenizer once (same unit as the model's 512-token limit)."""
    global _tokenizer
    if _tokenizer is None:
        _tokenizer = AutoTokenizer.from_pretrained(cfg["retrieval"]["dense"]["model_name"])
        # We tokenize whole sections only to COUNT tokens, never to feed the model,
        # so raise the length limit to silence the "sequence too long" warning.
        _tokenizer.model_max_length = 10**9
    return _tokenizer


def window_starts(n_tokens: int, size: int, overlap: int) -> list[int]:
    """Start positions of overlapping windows over n_tokens tokens.

    Example: n_tokens=10, size=4, overlap=1 -> step 3 -> [0, 3, 6]
             (window 6 covers tokens 6..9 and reaches the end, so we stop)
    n_tokens=0 -> []      n_tokens=3, size=4 -> [0]   (one short window)
    """
    if n_tokens == 0:
        return []
    step = size - overlap                       # how far each new window moves forward
    starts = [0]
    while starts[-1] + size < n_tokens:         # last window ends before the last token?
        starts.append(starts[-1] + step)        # then add another window
    return starts


def chunk_section(section: Section, size: int, overlap: int) -> list[tuple[int, int, int]]:
    """Split one section into windows. Returns (start_char, end_char, n_tokens) per window,
    with character positions RELATIVE TO section.text."""
    encoding = get_tokenizer()(section.text, add_special_tokens=False, return_offsets_mapping=True)
    offsets = encoding["offset_mapping"]          # offsets[i] = (start_char, end_char) of token i
    windows = []
    for start in window_starts(len(offsets), size, overlap):
        end = min(start + size, len(offsets))     # token index just AFTER the window
        char_start = offsets[start][0]            # where the window's first token begins
        char_end = offsets[end - 1][1]            # where the window's last token ends
        windows.append((char_start, char_end, end - start))
    return windows


def chunk_document(doc: ParsedDocument, size: int | None = None, overlap: int | None = None) -> list[Chunk]:
    """Chunk every section of a document; offsets are converted to document positions."""
    size = size or cfg["chunking"]["chunk_size_tokens"]
    overlap = overlap if overlap is not None else cfg["chunking"]["chunk_overlap_tokens"]
    chunks = []
    for section in doc.sections:
        for char_start, char_end, n_tokens in chunk_section(section, size, overlap):
            start = section.start_char + char_start     # section-relative -> document-relative
            end = section.start_char + char_end
            chunks.append(Chunk(chunk_index=len(chunks), section_title=section.title,
                                part=section.part, item=section.item,
                                text=doc.text[start:end], start_char=start, end_char=end,
                                n_tokens=n_tokens))
    return chunks


if __name__ == "__main__":
    # Sanity checks for window_starts (the examples from its docstring)
    assert window_starts(10, 4, 1) == [0, 3, 6]
    assert window_starts(0, 4, 1) == []
    assert window_starts(3, 4, 1) == [0]
    assert window_starts(8, 4, 0) == [0, 4]
    log.info("window_starts: all sanity checks passed")

    from src.ingest.loader import load_document
    document = load_document("data/raw/AAPL/10-K_FY2024_0000320193-24-000123.htm")
    chunks = chunk_document(document)
    tokens = [c.n_tokens for c in chunks]
    log.info("%d chunks, tokens per chunk: min %d, max %d, mean %.0f",
             len(chunks), min(tokens), max(tokens), sum(tokens) / len(tokens))
    # Offsets must point exactly at the chunk text (needed for citations)
    assert all(document.text[c.start_char:c.end_char] == c.text for c in chunks)
    c = next(c for c in chunks if c.item == "7")
    log.info("First MD&A chunk (%s, %d tokens, chars %d-%d):\n%s",
             c.section_title, c.n_tokens, c.start_char, c.end_char, c.text[:400])

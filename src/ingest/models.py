"""Data classes shared by all loaders.

Every loader (HTML, TXT, PDF, JSON) returns the same ParsedDocument, so the rest of the pipeline
(chunking, dedup, classification, NER) never needs to know which format a document came from.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Section:
    """One section of a document, e.g. 'Part II, Item 7. Management's Discussion and Analysis'."""

    title: str              # heading as it appears in the document ("" for the preamble)
    part: str = ""          # "I", "II", ... ("" if the document has no parts)
    item: str = ""          # "7", "1A", ... ("" if the section is not an SEC item)
    text: str = ""          # clean text of the section; tables appear as "cell | cell | cell" lines
    start_char: int = 0     # offset of this section's text inside ParsedDocument.text


@dataclass
class ParsedDocument:
    """A loaded and cleaned document, split into sections."""

    source_path: str
    format: str                                   # html | txt | pdf | json
    sections: list[Section] = field(default_factory=list)
    n_tables: int = 0
    text: str = ""                                # all section texts joined (set by finalize())
    facts: list[dict] = field(default_factory=list)   # structured XBRL facts (JSON loader only)

    def finalize(self, separator: str = "\n\n") -> "ParsedDocument":
        """Join the sections into one text and record where each section starts.

        The offsets let every chunk point back to an exact character range of the document
        (needed for citations and the evidence inspector).
        """
        parts, position = [], 0
        for section in self.sections:
            section.start_char = position
            parts.append(section.text)
            position += len(section.text) + len(separator)
        self.text = separator.join(parts)
        return self

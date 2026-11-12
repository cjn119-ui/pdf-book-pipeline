"""
textcheck.py - prove the typesetter did not drop or alter words.

A greedy line breaker silently dropping a word, or a paragraph merge eating a
sentence, ships a hole in the book that nobody sees until it is printed. This
compares every text element of the manuscript (book.json) with the text of the
finished PDF, ignoring whitespace (letter-spaced labels extract with gaps) and
the running furniture bands at the top and bottom of each page.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf as fitz

BAND = 44.0       # pt clipped from top and bottom: running head and folio


def _norm(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", "", s)


def manuscript_items(book: dict) -> list[str]:
    """Every string the book is supposed to print, excluding the generated contents page."""
    out: list[str] = []
    for page in book["pages"]:
        if page.get("consumed"):
            continue
        for e in page["elements"]:
            if e["type"] == "toc":
                continue
            for key in ("text", "left", "right", "term"):
                v = e.get(key)
                if isinstance(v, str) and v.strip():
                    out.append(v.strip())
    return out


def pdf_text(pdf: Path | str, band: float = BAND) -> str:
    doc = fitz.open(pdf)
    try:
        parts = []
        for page in doc:
            r = page.rect
            parts.append(page.get_text("text", clip=fitz.Rect(r.x0, r.y0 + band, r.x1, r.y1 - band)))
        return _norm(" ".join(parts))
    finally:
        doc.close()


def missing_text(pdf: Path | str, book_path: Path | str) -> list[str]:
    book = json.loads(Path(book_path).read_text())
    blob = pdf_text(pdf)
    return [item for item in manuscript_items(book) if _norm(item) not in blob]

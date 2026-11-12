"""
readability.py - measure how readable the typeset pages are.

PDF side (measured from the rendered file): smallest type size, and the
longest line in characters. Manuscript side: Flesch reading ease and mean
sentence length of the prose. Thresholds are defaults, not law; pass your own.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz

PROSE_TYPES = {"body", "italic", "bullet", "prompt", "callout"}


@dataclass(frozen=True)
class Readability:
    min_font_pt: float
    max_line_chars: int
    flesch_reading_ease: float
    mean_sentence_words: float


def _syllables(word: str) -> int:
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups)
    if word.endswith("e") and not word.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def prose_stats(text: str) -> tuple[float, float]:
    """(Flesch reading ease, mean words per sentence). Returns (0, 0) for empty text."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    words = re.findall(r"[A-Za-z']+", text)
    if not sentences or not words:
        return 0.0, 0.0
    syl = sum(_syllables(w) for w in words)
    wps = len(words) / len(sentences)
    return round(206.835 - 1.015 * wps - 84.6 * (syl / len(words)), 1), round(wps, 1)


def measure(pdf: Path | str, book_path: Path | str) -> Readability:
    doc = fitz.open(pdf)
    try:
        min_pt, max_chars = 1e9, 0
        for page in doc:
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    chars = "".join(s["text"] for s in line["spans"])
                    for s in line["spans"]:
                        if s["text"].strip():
                            min_pt = min(min_pt, s["size"])
                    max_chars = max(max_chars, len(chars.strip()))
    finally:
        doc.close()
    book = json.loads(Path(book_path).read_text())
    prose = " ".join(e["text"] for p in book["pages"] for e in p["elements"]
                     if e.get("type") in PROSE_TYPES and isinstance(e.get("text"), str))
    ease, wps = prose_stats(prose)
    return Readability(round(min_pt, 1), max_chars, ease, wps)


def check(r: Readability, min_font_pt: float = 7.0, max_line_chars: int = 90, min_ease: float = 50.0) -> list[str]:
    """Return a list of problems (empty means readable)."""
    problems = []
    if r.min_font_pt < min_font_pt:
        problems.append(f"smallest type {r.min_font_pt}pt < {min_font_pt}pt")
    if r.max_line_chars > max_line_chars:
        problems.append(f"longest line {r.max_line_chars} chars > {max_line_chars}")
    if r.flesch_reading_ease < min_ease:
        problems.append(f"Flesch reading ease {r.flesch_reading_ease} < {min_ease}")
    return problems

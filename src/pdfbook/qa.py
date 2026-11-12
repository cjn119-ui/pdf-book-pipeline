"""
qa.py - programmatic measurement of a finished interior PDF.

Checks the things that get a print-on-demand paperback rejected, or that get
through and are only visible once a proof is in your hands:

  trim        every page is exactly the trim size, and there is only one size
  extent      page count clears the platform minimum
  fonts       every face is embedded, so nothing substitutes at the printer
  colour      the interior is genuinely black-and-white
  safe area   nothing is inked inside the margins, measured against a
              mirrored gutter (inside edge alternates left/right by page)
  contents    every contents entry points at a page that really carries that
              heading, which a retrim silently breaks
  openers     each part opens on a right-hand page

Everything is measured from the rendered PDF, not from the build inputs.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz
from PIL import Image

TRIM = (504.0, 720.0)         # 7 x 10 in, in points
MIN_PAGES = 24
GUTTER_MIN = 0.375 * 72       # inside margin, 24-150 pages
OUTER_MIN = 0.25 * 72         # outside margin
FURNITURE_MIN = 0.40 * 72     # stricter house rule for top/bottom furniture


@dataclass(frozen=True)
class Check:
    ok: bool
    name: str
    detail: str


def ink_box(page, dpi: int = 150):
    """Bounding box of everything printed, in points (None for a blank page)."""
    pix = page.get_pixmap(dpi=dpi)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
    # Paper is white; treat anything meaningfully darker as ink.
    box = img.point(lambda v: 255 if v < 232 else 0).getbbox()
    if not box:
        return None
    s = 72.0 / dpi
    return tuple(v * s for v in box)


def check_trim(doc, trim=TRIM, min_pages=MIN_PAGES) -> list[Check]:
    sizes = {(round(p.rect.width, 2), round(p.rect.height, 2)) for p in doc}
    return [
        Check(sizes == {trim}, "trim", f"{sorted(sizes)} pt, expected {[trim]}"),
        Check(doc.page_count >= min_pages, "extent", f"{doc.page_count} pages (minimum {min_pages})"),
    ]


def check_fonts(doc) -> Check:
    faces, unembedded = set(), set()
    for p in doc:
        for f in p.get_fonts(full=True):
            faces.add(f[3])
            # f[1] is the embedded font file's extension; "n/a" or "" means the face is not embedded.
            if f[1] in ("", "n/a"):
                unembedded.add(f[3])
    if unembedded:
        return Check(False, "fonts", f"not embedded: {sorted(unembedded)}")
    return Check(True, "fonts", f"{len(faces)} faces, all embedded")


def check_colour(doc, tolerance: int = 6) -> Check:
    pages = []
    for i, p in enumerate(doc):
        pix = p.get_pixmap(dpi=50)
        px = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).tobytes()
        if any(abs(px[j] - px[j + 1]) > tolerance or abs(px[j + 1] - px[j + 2]) > tolerance
               for j in range(0, len(px), 3)):
            pages.append(i + 1)
    if pages:
        return Check(False, "colour", f"colour found on pages {pages[:8]}")
    return Check(True, "colour", "interior is black and white")


def check_safe_area(doc, trim=TRIM) -> Check:
    bad = []
    for i, p in enumerate(doc):
        box = ink_box(p)
        if not box:
            continue
        x0, y0, x1, y1 = box
        recto = (i + 1) % 2 == 1
        # The binding edge is the left of a recto and the right of a verso.
        inside = x0 if recto else trim[0] - x1
        outside = trim[0] - x1 if recto else x0
        # 1pt of slack: a hairline antialiases into the pixel beside it.
        if inside < GUTTER_MIN - 1:
            bad.append((i + 1, "gutter", round(inside / 72, 3)))
        if outside < OUTER_MIN - 1:
            bad.append((i + 1, "outside", round(outside / 72, 3)))
        if y0 < FURNITURE_MIN - 1:
            bad.append((i + 1, "top", round(y0 / 72, 3)))
        if trim[1] - y1 < FURNITURE_MIN - 1:
            bad.append((i + 1, "bottom", round((trim[1] - y1) / 72, 3)))
    if bad:
        return Check(False, "safe area", f"{len(bad)} clearance failures, first: {bad[:6]}")
    return Check(True, "safe area", f"clear on all {doc.page_count} pages (gutter >= 0.375in, edges >= 0.40in)")


def check_contents(doc, book: dict) -> Check:
    toc_pages = book.get("toc_pages") or []
    toc_text = "\n".join(doc[i - 1].get_text() for i in toc_pages if 1 <= i <= doc.page_count)
    wrong, checked = [], 0
    for e in book["toc"]:
        if e["kind"] == "heading":
            continue
        m = re.search(rf"^{re.escape(e['title'])}\s*\n\s*(\d+)\s*$", toc_text, re.M)
        if not m:
            wrong.append((e["title"], "not found on the contents pages"))
            continue
        checked += 1
        target = int(m.group(1))
        if not 1 <= target <= doc.page_count:
            wrong.append((e["title"], target, "out of range"))
            continue
        want = e["title"].split("·")[-1].strip()
        if want.startswith("The "):
            want = want[4:]
        got = doc[target - 1].get_text().replace("\n", " ")
        if want.lower()[:22] not in got.lower():
            wrong.append((e["title"], target))
    if wrong:
        return Check(False, "contents", f"points at the wrong page: {wrong[:5]}")
    return Check(True, "contents", f"{checked} entries land on the right page")


def check_openers(doc) -> Check:
    versos = [i + 1 for i, p in enumerate(doc)
              if re.search(r"^P A R T|^PART \d", p.get_text().strip()) and (i + 1) % 2 == 0]
    if versos:
        return Check(False, "openers", f"part opener on a verso: {versos}")
    return Check(True, "openers", "every part opens on a recto")


def run_qa(pdf: Path | str, book: Path | str | None = None) -> list[Check]:
    doc = fitz.open(pdf)
    try:
        checks = [*check_trim(doc), check_fonts(doc), check_colour(doc), check_safe_area(doc), check_openers(doc)]
        if book:
            checks.append(check_contents(doc, json.loads(Path(book).read_text())))
        return checks
    finally:
        doc.close()


def render_report(title: str, pdf: Path | str, checks: list[Check]) -> str:
    fails = sum(not c.ok for c in checks)
    lines = [f"# QA report - {title}", "", f"File: `{Path(pdf).name}`  ",
             f"Result: **{'PASS' if not fails else f'{fails} FAILED'}**", "", "| | Check | Detail |", "|---|---|---|"]
    lines += [f"| {'ok' if c.ok else 'FAIL'} | {c.name} | {c.detail} |" for c in checks]
    return "\n".join(lines) + "\n"

#!/usr/bin/env python3
"""
layout.py - book.json -> print-ready interior PDF (ReportLab).

Two layout rules carry a book across a change of trim:

  the page unit is preserved
      Each source page begins a new page. A workbook's rhythm (diagnostic,
      reframe, write-here, this-week) depends on it.

  writing space flexes, prose does not
      A short run of ruled lines is fixed furniture. A long run is a source
      page filling its remainder, so it fills whatever space remains, down
      to a floor.

Page numbers in the contents come from a first measuring pass over the real
layout (two-pass build), never from the source.
"""

import json
import os
from pathlib import Path

from reportlab.lib.colors import Color, black, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = Path(os.environ.get("PDFBOOK_FONT_DIR", ROOT / "fonts"))

# ---------- trim ---------------------------------------------------
# 7 x 10 in exactly (a common KDP paperback trim). No bleed.
PW, PH = 7 * 72.0, 10 * 72.0

# KDP requires >= 0.375in gutter for a 24-150 page book and >= 0.25in
# outside. Both are given room to spare so the proof reads comfortably.
# Top and bottom leave room for running furniture to sit >= 0.40in inside
# the trim.
M_IN, M_OUT, M_TOP, M_BOT = 54.0, 40.0, 52.0, 48.0
COL = PW - M_IN - M_OUT                      # 410pt measure

# ---------- palette -------------------------------------------------
INK = Color(0.08, 0.08, 0.08)
GRAY_LABEL = Color(0.42, 0.42, 0.42)
GRAY_RULE = Color(0.62, 0.62, 0.62)
GRAY_WRITE = Color(0.66, 0.66, 0.66)
CALLOUT_BG = Color(0.88, 0.88, 0.88)
CALLOUT_EDGE = Color(0.80, 0.80, 0.80)
CALLOUT_BAR = Color(0.32, 0.32, 0.32)

REG, BOLD, BLACK, ITAL = "Lato", "Lato-Bold", "Lato-Black", "Lato-Italic"

# ---------- type scale ----------------------------------------------
S_BODY, L_BODY = 10.0, 14.6
S_BULLET, L_BULLET = 9.6, 14.0
S_LABEL = 7.6
S_CALLOUT, L_CALLOUT = 10.6, 15.0
S_TABLE, L_TABLE = 8.2, 12.0
S_TITLE, S_NUM = 18.0, 32.0
S_HEAD, S_FOLIO = 7.2, 8.0

WRITE_PITCH = 21.0
WRITE_MIN = 3
LETTERSPACE = 1.15      # tracking added to the small-caps labels


def register_fonts():
    d = FONT_DIR
    for name, file in [(REG, "Lato-Regular.ttf"), (BOLD, "Lato-Bold.ttf"),
                       (BLACK, "Lato-Black.ttf"), (ITAL, "Lato-Italic.ttf")]:
        pdfmetrics.registerFont(TTFont(name, str(d / file)))


def wrap(text, font, size, width):
    """Greedy line breaker. Returns a list of lines."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if pdfmetrics.stringWidth(trial, font, size) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def tracked_width(text, font, size, extra):
    return pdfmetrics.stringWidth(text, font, size) + extra * max(0, len(text) - 1)


def draw_tracked(c, x, y, text, font, size, extra):
    c.setFont(font, size)
    for ch in text:
        c.drawString(x, y, ch)
        x += pdfmetrics.stringWidth(ch, font, size) + extra


class Interior:
    def __init__(self, out_path, meta):
        self.page = 0
        self.meta = meta
        self.running_head = meta.get("running_head", meta.get("title", "")).upper()
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        self.c = canvas.Canvas(str(out_path), pagesize=(PW, PH), initialFontName=REG)
        self.c.setTitle(meta.get("title", ""))
        self.c.setAuthor(meta.get("author", ""))
        self.c.setSubject(meta.get("subject", ""))
        self.c.setKeywords(meta.get("keywords", ""))

    # ---- page frame ------------------------------------------------
    @property
    def recto(self):
        return self.page % 2 == 1

    @property
    def left(self):
        """Inner margin is on the left for a recto, on the right for a verso."""
        return M_IN if self.recto else M_OUT

    def new_page(self, furniture=True):
        if self.page:
            self.c.showPage()
        self.page += 1
        self.y = PH - M_TOP
        # Front matter, part openers and intentional blanks carry no
        # running head, folio or rail, and must not gain one.
        if furniture:
            self.draw_furniture()

    def draw_furniture(self):
        c, x0 = self.c, self.left
        # outer rail
        c.setFillColor(INK)
        rail_x = x0 + COL + 6 if self.recto else x0 - 9
        c.rect(rail_x, M_BOT, 3, PH - M_TOP - M_BOT, stroke=0, fill=1)
        # running head, hung to the outside
        c.setFillColor(GRAY_LABEL)
        txt = self.running_head
        w = tracked_width(txt, BOLD, S_HEAD, LETTERSPACE)
        hx = x0 + COL - w if self.recto else x0
        draw_tracked(c, hx, PH - 40, txt, BOLD, S_HEAD, LETTERSPACE)
        # folio, centred
        c.setFont(REG, S_FOLIO)
        c.setFillColor(GRAY_LABEL)
        c.drawCentredString(PW / 2, 32, str(self.page))
        c.setFillColor(INK)

    def room(self):
        return self.y - M_BOT

    # ---- elements --------------------------------------------------
    def label(self, text):
        self.y -= 6
        draw_tracked(self.c, self.left, self.y - S_LABEL, text,
                     BOLD, S_LABEL, LETTERSPACE)
        self.c.setFillColor(GRAY_LABEL)
        self.y -= S_LABEL + 6
        self.c.setStrokeColor(GRAY_RULE)
        self.c.setLineWidth(0.5)
        self.c.line(self.left, self.y, self.left + COL, self.y)
        self.c.setFillColor(INK)
        self.y -= 12

    def defrow(self, term, text):
        """A small-caps term with its example beside it, on one row."""
        # Wide enough for the longest term at full tracking, so the
        # columns never collide.
        tw = 138.0
        top = self.y
        draw_tracked(self.c, self.left, top - S_LABEL, term,
                     BOLD, S_LABEL, LETTERSPACE)
        self.c.setFillColor(INK)
        self.c.setFont(REG, S_BULLET)
        y = top - S_BULLET
        for line in wrap(text, REG, S_BULLET, COL - tw):
            self.c.drawString(self.left + tw, y, line)
            y -= L_BULLET
        self.y = min(top - L_BULLET, y) - 5

    def paragraph(self, text, font=REG, size=S_BODY, lead=L_BODY, indent=0):
        self.c.setFillColor(INK)
        self.c.setFont(font, size)
        for line in wrap(text, font, size, COL - indent):
            self.c.drawString(self.left + indent, self.y - size, line)
            self.y -= lead
        self.y -= 4

    def bullet(self, text):
        self.c.setFillColor(INK)
        self.c.setFont(REG, S_BULLET)
        self.c.drawString(self.left, self.y - S_BULLET, "•")
        for i, line in enumerate(wrap(text, REG, S_BULLET, COL - 16)):
            self.c.drawString(self.left + 16, self.y - S_BULLET, line)
            self.y -= L_BULLET
        self.y -= 4

    def prompt(self, text, n):
        self.c.setFillColor(INK)
        self.c.setFont(REG, S_BULLET)
        self.c.drawString(self.left, self.y - S_BULLET, str(n))
        for line in wrap(text, REG, S_BULLET, COL - 18):
            self.c.drawString(self.left + 18, self.y - S_BULLET, line)
            self.y -= L_BULLET
        self.y -= 4

    def callout(self, text):
        lines = wrap(text, ITAL, S_CALLOUT, COL - 34)
        h = len(lines) * L_CALLOUT + 20
        self.y -= 6
        top = self.y
        self.c.setFillColor(CALLOUT_BG)
        self.c.setStrokeColor(CALLOUT_EDGE)
        self.c.setLineWidth(0.6)
        self.c.rect(self.left, top - h, COL, h, stroke=1, fill=1)
        self.c.setFillColor(CALLOUT_BAR)
        self.c.rect(self.left, top - h, 2.4, h, stroke=0, fill=1)
        self.c.setFillColor(INK)
        self.c.setFont(ITAL, S_CALLOUT)
        ty = top - 14
        for line in lines:
            self.c.drawString(self.left + 18, ty, line)
            ty -= L_CALLOUT
        self.y = top - h - 12

    def table(self, head, rows):
        cw = COL / 2
        pad = 8

        def row_h(a, b):
            n = max(len(wrap(a, REG, S_TABLE, cw - 2 * pad)),
                    len(wrap(b, REG, S_TABLE, cw - 2 * pad)))
            return n * L_TABLE + 10

        hh = 20
        top = self.y - 4
        # header band
        self.c.setFillColor(INK)
        self.c.rect(self.left, top - hh, COL, hh, stroke=0, fill=1)
        self.c.setFillColor(white)
        self.c.setFont(BOLD, S_TABLE)
        self.c.drawString(self.left + pad, top - hh + 6, head[0])
        self.c.drawString(self.left + cw + pad, top - hh + 6, head[1])
        y = top - hh
        self.c.setStrokeColor(GRAY_RULE)
        self.c.setLineWidth(0.5)
        for a, b in rows:
            h = row_h(a, b)
            self.c.rect(self.left, y - h, cw, h, stroke=1, fill=0)
            self.c.rect(self.left + cw, y - h, cw, h, stroke=1, fill=0)
            self.c.setFillColor(INK)
            self.c.setFont(REG, S_TABLE)
            for i, (txt, x) in enumerate(((a, self.left), (b, self.left + cw))):
                ty = y - 14
                for line in wrap(txt, REG, S_TABLE, cw - 2 * pad):
                    self.c.drawString(x + pad, ty, line)
                    ty -= L_TABLE
            y -= h
        self.y = y - 12

    def writing(self, count, fill=False):
        if fill:
            count = max(WRITE_MIN, int((self.room() - 8) // WRITE_PITCH))
        self.c.setStrokeColor(GRAY_WRITE)
        self.c.setLineWidth(0.5)
        for _ in range(count):
            self.y -= WRITE_PITCH
            if self.y < M_BOT:
                break
            self.c.line(self.left, self.y, self.left + COL, self.y)
        self.y -= 6

    def heading(self, text, size):
        # Shrink to fit rather than let a long word run under the rail.
        while size > 11 and max(
                (pdfmetrics.stringWidth(w, BLACK, size) for w in text.split()),
                default=0) > COL:
            size -= 0.5
        self.y -= 8
        self.c.setFillColor(INK)
        self.c.setFont(BLACK, size)
        for line in wrap(text, BLACK, size, COL):
            self.c.drawString(self.left, self.y - size, line)
            self.y -= size * 1.2
        self.y -= 8

    def toc(self, entries, where, furniture=True):
        """
        Draw the contents.

        Page numbers come from `where`, measured on a previous pass, never
        from the source: a change of trim repaginates the book, so every
        number printed for the old trim is now wrong.
        """
        for e in entries:
            if e["kind"] == "heading":
                if e["title"].startswith("Contents"):
                    if self.page and self.y < PH - M_TOP - 4:
                        self.new_page(furniture)
                    if e["title"] == "Contents":
                        self.heading(e["title"], 21)
                    else:
                        self.label(e["title"])
                else:
                    self.y -= 8
                    self.label(e["title"])
                continue

            page = where.get(e["title"])
            part = e["kind"] == "part"
            font = BOLD if part else REG
            size = 9.4 if part else 9.2
            if part:
                self.y -= 8

            indent = 0 if part else 26
            self.c.setFillColor(INK)
            if e["num"]:
                self.c.setFont(REG, 8.4)
                self.c.setFillColor(GRAY_LABEL)
                self.c.drawString(self.left, self.y - size, e["num"])
                self.c.setFillColor(INK)

            self.c.setFont(font, size)
            title = e["title"]
            num = str(page) if page else ""
            numw = pdfmetrics.stringWidth(num, REG, size)
            avail = COL - indent - numw - 12
            while pdfmetrics.stringWidth(title, font, size) > avail and len(title) > 8:
                title = title[:-2]
            self.c.drawString(self.left + indent, self.y - size, title)
            self.c.setFont(REG, size)
            self.c.drawRightString(self.left + COL, self.y - size, num)
            self.y -= size + (7 if part else 5.4)

    def chapnum(self, text):
        self.c.setFillColor(Color(0.78, 0.78, 0.78))
        self.c.setFont(BLACK, S_NUM)
        self.c.drawString(self.left, self.y - S_NUM, text)
        self.c.setFillColor(INK)
        self.y -= S_NUM + 6


def render(doc, page_elements, book, where, seen, furniture=True):
    """Draw one source page onto one (or, if it must, more) new pages."""
    els = list(page_elements)
    doc.new_page(furniture)

    pnum = 0
    i = 0
    while i < len(els):
        e = els[i]
        t = e["type"]

        # Record where every heading lands, for the contents pass.
        if t in ("chaptitle", "subhead", "label") and e.get("text"):
            seen.setdefault(e["text"].strip(), doc.page)

        if t == "toc":
            doc.toc(book["toc"], where, furniture)
            i += 1
            continue

        # Look ahead: a table head owns the rows that follow it.
        if t == "table_head":
            rows = []
            j = i + 1
            while j < len(els) and els[j]["type"] == "table_row":
                rows.append((els[j]["left"], els[j]["right"]))
                j += 1
            doc.table((e["left"], e["right"]), rows)
            i = j
            continue

        if t == "write":
            last = not any(x["type"] != "write" for x in els[i + 1:])
            doc.writing(e["count"], fill=last and e["count"] > 4)
        elif t == "defrow":
            doc.defrow(e["term"], e["text"])
        elif t == "label":
            doc.label(e["text"])
        elif t == "chapnum":
            doc.chapnum(e["text"])
        elif t in ("chaptitle", "subhead"):
            # Part titles are set larger than chapter titles in the source;
            # keep that hierarchy rather than flattening every head to one size.
            src = e.get("size", S_TITLE)
            size = 24.0 if src >= 26 else (S_TITLE if t == "chaptitle" else 12.5)
            doc.heading(e["text"], size)
        elif t == "callout":
            doc.callout(e["text"])
        elif t == "italic":
            doc.paragraph(e["text"], ITAL, S_CALLOUT, L_CALLOUT)
        elif t == "bullet":
            doc.bullet(e["text"])
        elif t == "prompt":
            pnum += 1
            doc.prompt(e["text"], e.get("num") or f"{pnum}.")
        elif t == "table_row":
            doc.table(("", ""), [(e["left"], e["right"])])
        else:
            doc.paragraph(e["text"])

        # Overflow guard: continue onto a fresh page rather than print
        # into the bottom margin.
        if doc.room() < 24 and i + 1 < len(els):
            doc.new_page(furniture)
        i += 1


def one_pass(book, where, out_path):
    doc = Interior(out_path, book.get("meta", {}))
    seen = {}
    for p in book["pages"]:
        if p.get("consumed"):
            continue          # folded into the element that paginates itself
        render(doc, p["elements"], book, where, seen, p.get("furniture", True))
    doc.c.save()
    return doc.page, seen


def resolve(book, seen):
    """Map each contents entry to the page its heading actually landed on."""
    where, missing = {}, []
    for e in book["toc"]:
        if e["kind"] == "heading":
            continue
        title = e["title"]
        page = seen.get(title.strip())
        if page is None and "·" in title:
            # "PART 01  ·  Title" is opened by a "PART 01" label, with the
            # part's name set separately beneath it.
            page = seen.get(title.split("·")[0].strip())
        if page is None:
            # Some contents entries name a run of pages rather than one
            # heading: "The Intro" opens on "Intro: Getting Started".
            stem = title[4:] if title.startswith("The ") else title
            page = next((p for k, p in seen.items() if k.startswith(stem)), None)
        if page is None:
            missing.append(title)
        else:
            where[title] = page
    return where, missing


def build(book_path, out_path):
    """Two-pass build. Returns (page_count, resolved_toc, unresolved_titles)."""
    register_fonts()
    book = json.loads(Path(book_path).read_text())
    out_path = Path(out_path)
    # Pass 1 lays the book out to discover the pagination; pass 2 reprints
    # it with a contents page that tells the truth about this trim.
    _, seen = one_pass(book, {}, out_path)
    where, missing = resolve(book, seen)
    pages, _ = one_pass(book, where, out_path)
    return pages, where, missing

import json

import pymupdf as fitz
import pytest
from reportlab.lib.colors import red
from reportlab.pdfgen import canvas

from pdfbook import qa, readability, textcheck
from pdfbook.layout import build

from conftest import BOOK


def blank_pdf(path, pages=24, size=(504, 720), draw=None, font="Helvetica"):
    c = canvas.Canvas(str(path), pagesize=size)
    for i in range(pages):
        c.setFont(font, 10)
        if draw:
            draw(c, i)
        c.drawString(100, 360, f"page {i + 1}")
        c.showPage()
    c.save()
    return path


def by_name(checks):
    return {c.name: c for c in checks}


def test_sample_builds_and_resolves_every_contents_entry(built):
    assert built["pages"] >= 24 and built["missing"] == []
    assert len(built["where"]) == 10


def test_built_pdf_passes_all_qa(built):
    checks = qa.run_qa(built["pdf"], BOOK)
    assert all(c.ok for c in checks), [c for c in checks if not c.ok]
    assert {"trim", "extent", "fonts", "colour", "safe area", "openers", "contents"} <= set(by_name(checks))


def test_two_pass_contents_match_real_pagination(built):
    doc = fitz.open(built["pdf"])
    for title, page in built["where"].items():
        stem = title.split("·")[-1].strip().lower()[:22]
        assert stem in doc[page - 1].get_text().replace("\n", " ").lower(), (title, page)


def test_wrong_trim_and_short_extent_fail(tmp_path):
    c = by_name(qa.run_qa(blank_pdf(tmp_path / "a.pdf", pages=10, size=(612, 792))))
    assert not c["trim"].ok and not c["extent"].ok


def test_unembedded_fonts_fail(tmp_path):
    c = by_name(qa.run_qa(blank_pdf(tmp_path / "a.pdf")))
    assert not c["fonts"].ok and "Helvetica" in c["fonts"].detail


def test_colour_ink_fails(tmp_path):
    def draw(c, i):
        if i == 2:
            c.setFillColor(red)
            c.rect(150, 300, 100, 100, fill=1, stroke=0)
    c = by_name(qa.run_qa(blank_pdf(tmp_path / "a.pdf", draw=draw)))
    assert not c["colour"].ok and "[3]" in c["colour"].detail


def test_safe_area_is_mirrored_between_recto_and_verso(tmp_path):
    # 0.30in of ink on the INSIDE edge is too tight on both pages, but the inside edge is
    # the left of page 1 (recto) and the right of page 2 (verso).
    def draw(c, i):
        c.rect(0.30 * 72, 300, 20, 20, fill=1) if i == 0 else None
        c.rect(504 - 0.30 * 72 - 20, 300, 20, 20, fill=1) if i == 1 else None
    r = by_name(qa.run_qa(blank_pdf(tmp_path / "a.pdf", draw=draw)))["safe area"]
    assert not r.ok and "(1, 'gutter'" in r.detail and "(2, 'gutter'" in r.detail
    # The same 0.30in on the OUTSIDE edge (right of recto, left of verso) is fine for KDP's 0.25in minimum.
    def outside(c, i):
        c.rect(504 - 0.30 * 72 - 20, 300, 20, 20, fill=1) if i == 0 else None
        c.rect(0.30 * 72, 300, 20, 20, fill=1) if i == 1 else None
    assert by_name(qa.run_qa(blank_pdf(tmp_path / "b.pdf", draw=outside)))["safe area"].ok


def test_part_opener_on_a_verso_fails(tmp_path):
    def draw(c, i):
        if i == 1:
            c.drawString(100, 500, "PART 01")
    assert not by_name(qa.run_qa(blank_pdf(tmp_path / "a.pdf", draw=draw)))["openers"].ok


def test_contents_pointing_at_the_wrong_page_fails(tmp_path):
    from pdfbook.layout import one_pass, register_fonts, resolve
    register_fonts()
    book = json.loads(BOOK.read_text())
    _, seen = one_pass(book, {}, tmp_path / "pass1.pdf")
    where, _ = resolve(book, seen)
    bad = tmp_path / "shifted.pdf"
    one_pass(book, {k: v + 1 for k, v in where.items()}, bad)      # print every page number one too high
    doc = fitz.open(bad)
    result = qa.check_contents(doc, book)
    assert not result.ok and "wrong page" in result.detail
    good = tmp_path / "good.pdf"
    one_pass(book, where, good)
    assert qa.check_contents(fitz.open(good), book).ok


def test_contents_entry_missing_from_the_printed_contents_fails(built):
    book = json.loads(BOOK.read_text())
    book["toc"].append({"kind": "entry", "title": "A Chapter That Is Not Printed", "num": None})
    r = qa.check_contents(fitz.open(built["pdf"]), book)
    assert not r.ok and "not found" in r.detail


def test_textcheck_detects_a_dropped_sentence(built, tmp_path):
    assert textcheck.missing_text(built["pdf"], BOOK) == []
    book = json.loads(BOOK.read_text())
    book["pages"][5]["elements"].append({"type": "body", "text": "This sentence was never typeset into the PDF."})
    f = tmp_path / "book.json"
    f.write_text(json.dumps(book))
    assert textcheck.missing_text(built["pdf"], f) == ["This sentence was never typeset into the PDF."]


def test_readability_measures_and_flags(built):
    r = readability.measure(built["pdf"], BOOK)
    assert r.min_font_pt >= 7.0 and 40 < r.max_line_chars <= 90 and r.flesch_reading_ease > 60
    assert readability.check(r) == []
    assert readability.check(r, min_font_pt=12) and readability.check(r, max_line_chars=30)


def test_prose_stats_known_values():
    ease, wps = readability.prose_stats("The cat sat. The dog ran.")
    assert wps == 3.0 and ease > 100
    assert readability.prose_stats("") == (0.0, 0.0)


def test_cli_all_passes_and_writes_report(tmp_path, capsys):
    from pdfbook.cli import main
    out = tmp_path / "x.pdf"
    assert main(["all", str(BOOK), "-o", str(out)]) == 0
    assert "PASS" in out.with_suffix(".qa.md").read_text()

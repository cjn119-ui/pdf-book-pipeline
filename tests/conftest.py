import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "examples" / "sample_book.json"


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """Build the synthetic sample once per test session."""
    from pdfbook.layout import build
    pdf = tmp_path_factory.mktemp("build") / "interior.pdf"
    pages, where, missing = build(BOOK, pdf)
    return {"pdf": pdf, "pages": pages, "where": where, "missing": missing}


@pytest.fixture
def book():
    return json.loads(BOOK.read_text())

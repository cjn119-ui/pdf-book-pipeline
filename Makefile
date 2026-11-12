PY ?= python3.11
.PHONY: setup run test
setup:
	$(PY) -m venv .venv && .venv/bin/pip install -e ".[dev]"
run:
	.venv/bin/python examples/make_sample.py
	.venv/bin/pdfbook all examples/sample_book.json -o out/interior.pdf
test:
	.venv/bin/pytest -q

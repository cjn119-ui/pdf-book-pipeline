"""Command line: build, qa, text and readability checks, or all of them."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import qa, readability, textcheck


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pdfbook")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("build", "qa", "text", "readability", "all"):
        p = sub.add_parser(name)
        p.add_argument("book", type=Path, help="book.json")
        p.add_argument("-o", "--out", type=Path, default=Path("out/interior.pdf"), help="PDF path")
    args = ap.parse_args(argv)

    if args.cmd in ("build", "all"):
        from .layout import build   # imported lazily: needs reportlab fonts on disk
        pages, where, missing = build(args.book, args.out)
        print(f"pages {pages}; contents {len(where)} resolved, {len(missing)} unresolved; wrote {args.out}")
        if missing:
            print(f"unresolved contents entries: {missing}", file=sys.stderr)
            return 1
    status = 0
    if args.cmd in ("qa", "all"):
        checks = qa.run_qa(args.out, args.book)
        for c in checks:
            print(f"  {'ok  ' if c.ok else 'FAIL'} {c.name}: {c.detail}")
        args.out.with_suffix(".qa.md").write_text(qa.render_report("interior", args.out, checks))
        status |= int(any(not c.ok for c in checks))
    if args.cmd in ("text", "all"):
        gone = textcheck.missing_text(args.out, args.book)
        print(f"  {'ok  ' if not gone else 'FAIL'} text: {len(gone)} manuscript items missing from the PDF")
        for g in gone[:10]:
            print(f"      - {g[:100]}")
        status |= int(bool(gone))
    if args.cmd in ("readability", "all"):
        r = readability.measure(args.out, args.book)
        problems = readability.check(r)
        print(f"  {'ok  ' if not problems else 'FAIL'} readability: {r}")
        for pr in problems:
            print(f"      - {pr}")
        status |= int(bool(problems))
    return status


if __name__ == "__main__":
    sys.exit(main())

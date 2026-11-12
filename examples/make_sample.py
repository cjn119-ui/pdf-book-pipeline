"""Generate examples/sample_book.json: a small synthetic workbook exercising every element type.

All text is invented for this repository. Run:  python examples/make_sample.py
"""

import json
from pathlib import Path

PARTS = [
    ("Planning Basics", ["Choose One Priority", "Make the Week Visible", "Protect Your Mornings"]),
    ("Keeping Momentum", ["Review Without Blame", "Adjust the Plan", "Close the Loop"]),
]
BODY = [
    "A good plan is short enough to remember and specific enough to act on.",
    "Start with the smallest step that moves the work forward.",
    "When a task keeps slipping, shrink it until it fits inside one sitting.",
    "Notice what you do on a normal day before you try to change it.",
    "Write the next action as a verb, not as a topic.",
    "Rest is part of the schedule, not a reward you earn after it.",
]


def body(n, k=3):
    return [{"type": "body", "text": BODY[(n + i) % len(BODY)]} for i in range(k)]


def chapter(num, title, n):
    full = f"Chapter {num}: {title}"
    return [
        {"page": 0, "furniture": True, "elements": [
            {"type": "chapnum", "text": f"{num:02d}"},
            {"type": "chaptitle", "text": full, "size": 21.0},
            {"type": "label", "text": "YOU MAY RECOGNIZE THIS IF"},
            {"type": "bullet", "text": "You start the week with a long list and finish it with the same list."},
            {"type": "bullet", "text": "You keep plans in your head and forget half of them by noon."},
            *body(n, 3),
            {"type": "callout", "text": "A plan is a draft. You are allowed to edit it."},
        ]},
        {"page": 0, "furniture": True, "elements": [
            {"type": "chaptitle", "text": f"{title}: The Reframe", "size": 21.0},
            *body(n + 1, 2),
            {"type": "table_head", "left": "Instead of", "right": "Try"},
            {"type": "table_row", "left": "Do everything today", "right": "Pick the one task that matters most"},
            {"type": "table_row", "left": "Remember it all", "right": "Write it where you will see it"},
            {"type": "defrow", "term": "NEXT ACTION", "text": "The very next physical step, small enough to start now."},
            {"type": "defrow", "term": "TIME BLOCK", "text": "A named stretch of the calendar set aside for one thing."},
        ]},
        {"page": 0, "furniture": True, "elements": [
            {"type": "label", "text": f"{title.upper()} / WRITE HERE"},
            {"type": "prompt", "text": "What did you plan last week that you did not finish?"},
            {"type": "write", "count": 4},
            {"type": "prompt", "text": "What made it hard to start?"},
            {"type": "write", "count": 24},
        ]},
        {"page": 0, "furniture": True, "elements": [
            {"type": "chaptitle", "text": f"{title}: This Week", "size": 19.0},
            {"type": "italic", "text": "Pick one thing from this chapter and try it for seven days."},
            {"type": "bullet", "text": "Write down the one action you will take."},
            {"type": "bullet", "text": "Put it on the calendar before you close this book."},
            {"type": "write", "count": 5},
        ]},
    ]


def main():
    pages = [
        {"furniture": False, "elements": [{"type": "chaptitle", "text": "SAMPLE PLANNING WORKBOOK", "size": 40.0}]},
        {"furniture": False, "elements": [
            {"type": "label", "text": "A SYNTHETIC EXAMPLE"},
            {"type": "chaptitle", "text": "SAMPLE PLANNING WORKBOOK", "size": 33.0},
            {"type": "body", "text": "A short workbook used to exercise the build and QA pipeline."},
        ]},
        {"furniture": False, "elements": [
            {"type": "chaptitle", "text": "About This Example", "size": 19.0},
            {"type": "body", "text": "All text in this book is invented for a code repository and has no real-world source."},
            {"type": "label", "text": "COPYRIGHT"},
            {"type": "body", "text": "Released under the MIT license with the rest of this repository."},
        ]},
        {"furniture": False, "elements": [{"type": "toc"}]},
        {"furniture": True, "elements": [
            {"type": "chaptitle", "text": "How to Use This Book", "size": 21.0},
            *body(0, 4),
        ]},
        {"furniture": True, "elements": [
            {"type": "chaptitle", "text": "Start Here", "size": 21.0},
            *body(2, 4),
            {"type": "write", "count": 6},
        ]},
    ]
    toc = [{"kind": "heading", "title": "Contents", "num": None},
           {"kind": "entry", "title": "How to Use This Book", "num": None},
           {"kind": "entry", "title": "Start Here", "num": None}]
    n = 0
    for pi, (ptitle, chapters) in enumerate(PARTS, start=1):
        if (len(pages) + 1) % 2 == 0:       # a part opens on a recto: add a blank verso first
            pages.append({"furniture": False, "elements": []})
        pages.append({"furniture": False, "elements": [
            {"type": "subhead", "text": f"PART {pi:02d}", "size": 11.0},
            {"type": "chaptitle", "text": ptitle.upper(), "size": 30.0},
            {"type": "body", "text": BODY[pi]},
        ]})
        toc.append({"kind": "part", "title": f"PART {pi:02d}  ·  {ptitle}", "num": None})
        for title in chapters:
            n += 1
            pages += chapter(n, title, n)
            toc.append({"kind": "entry", "title": f"Chapter {n}: {title}", "num": f"{n:02d}"})
    for i, p in enumerate(pages, start=1):
        p["page"] = i
    book = {
        "meta": {"title": "Sample Planning Workbook", "author": "Example Author", "running_head": "Sample Planning Workbook",
                 "subject": "Synthetic example", "keywords": "example"},
        "pages": pages, "toc": toc, "toc_pages": [4],
    }
    out = Path(__file__).with_name("sample_book.json")
    out.write_text(json.dumps(book, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(pages)} source pages -> {out.name}")


if __name__ == "__main__":
    main()

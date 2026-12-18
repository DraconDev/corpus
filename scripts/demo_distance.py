#!/usr/bin/env python3
"""Measure how far apart two contradicting records sit inside a packed corpus.

The claim Corpus makes is that some contradictions are only visible when the
whole corpus is in one window. This script turns that into a number: pack the
folder in the same order and token estimate the app uses, then report the
distance between each pair.

    python3 scripts/demo_distance.py demo/atlas-work-graph
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Each pair is (exception phrase, baseline phrase). The script finds the first
# document containing each phrase, so the numbers stay tied to real text.
PAIRS = [
    ("quoted a 60-day retention window", "Standard event retention is 30 days."),
    ("eu-west-1 as a write promotion target", "eu-west-1 read replica"),
    ("12,000 events per request", "10,000 events per request"),
]


def estimate(text: str) -> int:
    return (len(text) + 3) // 4


def pack(folder: Path) -> tuple[list[tuple[str, str, int]], int]:
    docs = []
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        docs.append((path.name, text, estimate(text)))
    return docs, sum(size for _, _, size in docs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("demo/atlas-work-graph"))
    args = parser.parse_args()
    if not args.folder.is_dir():
        print(f"missing corpus: {args.folder}", file=sys.stderr)
        return 2
    docs, total = pack(args.folder)
    offset = 0
    starts: dict[str, int] = {}
    for name, _, size in docs:
        starts[name] = offset
        offset += size
    print(f"{len(docs)} records · {total:,} estimated tokens")
    for exception, baseline in PAIRS:
        # Both phrases often appear in many records. Use the closest pair, so
        # the reported distance is the smallest window that could hold both
        # sides: if even those two are far apart, no smaller window works.
        left = [(name, starts[name]) for name, text, _ in docs if exception in text]
        right = [(name, starts[name]) for name, text, _ in docs if baseline in text]
        if not left or not right:
            missing = exception if not left else baseline
            print(f"\nskip: no record states {missing!r}")
            continue
        (left_name, left_at), (right_name, right_at) = min(
            ((a, b) for a in left for b in right),
            key=lambda pair: abs(pair[0][1] - pair[1][1]),
        )
        gap = abs(left_at - right_at)
        share = gap / total * 100
        print(f"\n{gap:,} estimated tokens apart ({share:.0f}% of the corpus)")
        print(f"  {left_name} at {left_at:,}")
        print(f"  {right_name} at {right_at:,}")
        print(f"  both fit only in a window of at least {gap:,} tokens")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

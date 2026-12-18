#!/usr/bin/env python3
"""Measure how far apart the records cited by each finding sit in a corpus.

The claim Corpus makes is that some contradictions are only visible when the
whole corpus is in one window. This script turns that into a number: pack the
folder in the same order and token estimate the app uses, then report the span
covered by each finding's cited records.

    python3 scripts/finding_spans.py demo/atlas-work-graph evidence/scan-9.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def estimate(text: str) -> int:
    """Mirror the app's character-based token estimate."""
    return (len(text) + 3) // 4


def offsets(folder: Path) -> tuple[dict[str, int], int]:
    """Map each packed document to its token offset, and return the total.

    Documents are packed in sorted path order, so the offset of a record is the
    sum of the estimated sizes of everything sorted before it.
    """
    starts: dict[str, int] = {}
    total = 0
    for path in sorted(folder.glob("*.md")):
        starts[path.name] = total
        total += estimate(path.read_text(encoding="utf-8", errors="ignore"))
    return starts, total


def span(paths: list[str], starts: dict[str, int]) -> tuple[int, int, int] | None:
    """Return (lowest, highest, width) for the cited records that are packed."""
    seen = sorted(starts[name] for name in (p.split("/")[-1] for p in paths) if name in starts)
    if len(seen) < 2:
        return None
    return seen[0], seen[-1], seen[-1] - seen[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=Path("demo/atlas-work-graph"))
    parser.add_argument("report", type=Path, nargs="?", default=Path("evidence/scan-9.json"))
    args = parser.parse_args()
    for path in (args.folder, args.report):
        if not path.exists():
            print(f"missing: {path}", file=sys.stderr)
            return 2
    starts, total = offsets(args.folder)
    payload = json.loads(args.report.read_text(encoding="utf-8"))
    findings = payload.get("findings", [])
    print(f"{len(starts)} records · {total:,} estimated tokens · {len(findings)} findings")
    for finding in findings:
        measured = span(finding.get("paths", []), starts)
        if not measured:
            continue
        low, high, width = measured
        share = width / total * 100
        print(f"\n{width:,} estimated tokens apart ({share:.0f}% of the corpus)")
        print(f"  {finding.get('severity', '?')}: {finding.get('summary', '')[:96]}")
        print(f"  cited records at {low:,} and {high:,}")
        print(f"  both fit only in a window of at least {width:,} tokens")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

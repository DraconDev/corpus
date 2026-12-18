#!/usr/bin/env python3
"""Compare one whole-corpus audit against 200K-token selections of the same corpus.

Both lanes use the same corpus, question, prompt and schema; the only difference
is what fits in the window. Lane A is the full 2,327-record corpus (about 3.05M
tokens) audited in one pass. The 200K lanes select a subset the way a smaller
model's window forces you to, then audit that subset.

    python3 scripts/context_compare.py --budget 200000 --out evidence/context-compare.json

The script only prepares selections and scores saved results. It never calls the
provider: run each lane through the app (preview + analyze) and pass the saved
report JSON back in, or use `--prepare` to materialise the subset folders.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

WORD = re.compile(r"[a-z0-9]+")

# Planted contradictions in the demo corpus: (name, exception phrase, baseline phrase).
GROUND_TRUTH = [
    ("retention", "quoted a 60-day retention window", "Standard event retention is 30 days."),
    ("failover", "eu-west-1 as a write promotion target", "eu-west-1 read replica"),
    ("rate-limit", "12,000 events per request", "10,000 events per request"),
]

STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "for", "with", "is", "are", "be", "on", "at", "by"}


def terms(text: str) -> set[str]:
    return {w for w in WORD.findall(text.lower()) if len(w) > 2 and w not in STOP}


def tokens_of(text: str) -> int:
    return (len(text) + 3) // 4


def load(folder: Path) -> list[tuple[str, str, int]]:
    docs = []
    for path in sorted(folder.glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        docs.append((path.name, text, tokens_of(text)))
    return docs


def bm25_selection(docs, question: str, budget: int) -> list[tuple[str, str, int]]:
    """Retrieval-shaped selection: rank by BM25 and fill the budget."""
    query = terms(question)
    tokenized = [(name, text, [w for w in WORD.findall(text.lower())]) for name, text, _ in docs]
    df = {t: sum(t in toks for _, _, toks in tokenized) for t in query}
    avg = sum(len(toks) for _, _, toks in tokenized) / max(len(tokenized), 1)
    scored = []
    for name, text, toks in tokenized:
        counts = {t: toks.count(t) for t in query}
        score = 0.0
        for term, freq in counts.items():
            if not freq:
                continue
            idf = math.log(1 + (len(tokenized) - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5))
            length_factor = 1 - 0.75 + 0.75 * len(toks) / max(avg, 1.0)
            score += idf * (freq * 2.2) / (freq + 1.2 * length_factor)
        scored.append((score, name, text))
    scored.sort(key=lambda item: (-item[0], item[1]))
    chosen, used = [], 0
    for _, name, text in scored:
        size = tokens_of(text)
        if used + size > budget:
            continue
        chosen.append((name, text, size))
        used += size
        if used >= budget * 0.98:
            break
    return chosen


def spread_selection(docs, budget: int) -> list[tuple[str, str, int]]:
    """Even-coverage selection: take every Nth record so the slice is representative."""
    total = sum(size for _, _, size in docs)
    step = max(1, math.ceil(total / budget))
    chosen, used = [], 0
    for index, (name, text, size) in enumerate(docs):
        if index % step or used + size > budget:
            continue
        chosen.append((name, text, size))
        used += size
    return chosen


def write_folder(path: Path, docs) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    for name, text, _ in docs:
        (path / name).write_text(text, encoding="utf-8")
    return path


def score(report: dict, corpus: dict[str, str]) -> dict:
    """Which planted contradictions did this report actually catch, both sides cited?"""
    findings = report.get("findings", [])
    blob = " ".join(
        " ".join(f.get(key, "") if isinstance(f.get(key), str) else " ".join(f.get(key, []))
                 for key in ("summary", "explanation", "evidence"))
        for f in findings
    ).lower()
    caught = []
    for name, exception, baseline in GROUND_TRUTH:
        cited = {
            path.split("/")[-1]
            for finding in findings
            for path in finding.get("paths", [])
        }
        exception_docs = {name_ for name_, text, _ in corpus["docs"] if exception in text}
        hits_exception = bool(cited & exception_docs)
        hits_baseline = baseline.lower() in blob
        caught.append({"name": name, "both_sides": hits_exception and hits_baseline,
                       "cited_exception": hits_exception, "quoted_baseline": hits_baseline})
    return {
        "findings": len(findings),
        "caught": caught,
        "both_sides": sum(1 for c in caught if c["both_sides"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path("demo/atlas-work-graph"))
    parser.add_argument("--budget", type=int, default=200_000)
    parser.add_argument("--question", default=(
        "Compare the retention period promised to customers with the standard Atlas policy."
    ))
    parser.add_argument("--out", type=Path, default=Path("evidence/context-compare.json"))
    parser.add_argument("--prepare", type=Path, help="write the two 200K selections under DIR")
    parser.add_argument("--full-report", type=Path, help="saved report JSON for the full corpus")
    parser.add_argument("--bm25-report", type=Path, help="saved report JSON for the BM25 slice")
    parser.add_argument("--spread-report", type=Path, help="saved report JSON for the spread slice")
    args = parser.parse_args()

    docs = load(args.folder)
    total = sum(size for _, _, size in docs)
    small = bm25_selection(docs, args.question, args.budget)
    spread = spread_selection(docs, args.budget)
    summary = {
        "corpus": {"records": len(docs), "estimated_tokens": total},
        "question": args.question,
        "lanes": {
            "full": {"records": len(docs), "estimated_tokens": total},
            "bm25_200k": {"records": len(small), "estimated_tokens": sum(s[2] for s in small)},
            "spread_200k": {"records": len(spread), "estimated_tokens": sum(s[2] for s in spread)},
        },
    }
    if args.prepare:
        write_folder(args.prepare / "bm25-200k", small)
        write_folder(args.prepare / "spread-200k", spread)
        summary["prepared"] = [str(args.prepare / "bm25-200k"), str(args.prepare / "spread-200k")]
    context = {"docs": docs}
    for lane, path in (("full", args.full_report), ("bm25_200k", args.bm25_report),
                       ("spread_200k", args.spread_report)):
        if not path:
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        summary["lanes"][lane].update(score(report, context))
    print(json.dumps(summary, indent=2))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

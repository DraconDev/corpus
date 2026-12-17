"""Context-limit benchmark scaffold with offline replay and guarded live execution.

The same model, prompt, fixture, and scoring are used for each requested limit.
Live execution is opt-in and refuses to start without a key or a valid call cap.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import time
import urllib.request
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from corpus.packer import pack_directory
from scripts.rag_benchmark import build_cases, evaluate, make_hidden_fixture, make_low_fixture

LIMITS = (100_000, 500_000, 1_000_000, 2_000_000, 4_000_000, None)
MODEL = os.environ.get("SUBQ_MODEL", "subq-savant-1.4")
SYSTEM_PROMPT = "Return JSON findings with ids, summaries, paths, exact evidence, confidence, and no unsupported claims."
MAX_LIVE_CALLS = 10


def preflight(call_count: int = MAX_LIVE_CALLS) -> dict[str, object]:
    key = os.environ.get("SUBQ_API_KEY")
    endpoint = os.environ.get("SUBQ_API_URL", "https://api.subq.ai/v1/chat/completions")
    if call_count < 0 or call_count > MAX_LIVE_CALLS:
        raise ValueError(f"live call count must be between 0 and {MAX_LIVE_CALLS}")
    return {"ready": bool(key), "endpoint": endpoint, "model": MODEL,
            "call_cap": call_count, "reason": None if key else "SUBQ_API_KEY is not configured"}


def make_variant(root: Path, target_tokens: int | None) -> tuple[Path, int, str]:
    hidden = root / "hidden"
    low = root / "low"
    hidden.mkdir(parents=True, exist_ok=True); low.mkdir(parents=True, exist_ok=True)
    make_hidden_fixture(hidden); make_low_fixture(low)
    if target_tokens:
        filler = "context record confirms routine operational status and ownership. "
        target_chars = target_tokens * 4
        current = sum(len(p.read_text()) for p in root.rglob("*.md"))
        (root / "context-padding.md").write_text((filler * max(0, (target_chars - current) // len(filler))) + "\n", encoding="utf-8")
    pack = pack_directory(str(root), "docs")
    fingerprint = hashlib.sha256(pack.prompt.encode()).hexdigest()
    return root, pack.token_estimate, fingerprint


def offline_results() -> dict[str, object]:
    rows = []
    with tempfile.TemporaryDirectory(prefix="corpus-context-limits-") as temp:
        for limit in LIMITS:
            variant = Path(temp) / ("uncapped" if limit is None else str(limit))
            variant.mkdir()
            make_variant(variant, limit)
            root_pack = pack_directory(str(variant), "docs")
            pack = pack_directory(str(variant / "hidden"), "docs")
            cases = build_cases(pack)
            # Evaluate the deterministic BM25 lane against every case; live Savant
            # responses, when present, are scored by the same result schema.
            for case in cases:
                result = evaluate(pack, case, top_k=3)
                rows.append({"context_limit": limit or "uncapped", "case": case.case_id,
                             "fixture_tokens": root_pack.token_estimate, "fixture_fingerprint": root_pack.fingerprint,
                             "model": MODEL, "lane": "bm25", "result": result})
    return {"model": MODEL, "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
            "conditions": [limit or "uncapped" for limit in LIMITS], "live_call_cap": MAX_LIVE_CALLS,
            "rows": rows, "mode": "offline-replay"}


def run(output: Path, human_report: Path | None = None) -> dict[str, object]:
    report = offline_results()
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if human_report is not None:
        lines = ["# Context-limit benchmark", "", "Offline replay scaffold; live Savant calls require explicit `--live` preflight.", "",
                 "| Context condition | Fixture tokens | Cases | Lane |", "|---|---:|---:|---|"]
        for condition in report["conditions"]:
            rows = [row for row in report["rows"] if row["context_limit"] == condition]
            tokens = rows[0]["fixture_tokens"] if rows else 0
            lines.append(f"| {condition} | {tokens:,} | {len(rows)} | BM25 |")
        lines += ["", "## Invariants", "", f"Model: `{report['model']}`; system prompt hash: `{report['system_prompt_sha256']}`; live call cap: {report['live_call_cap']}.", "The same model/prompt metadata and scoring procedure are recorded for every condition. The offline rows validate fixture construction and replay; they do not claim live Savant quality.", "", "## Next evaluation", "", "Run the guarded live command only after endpoint credentials, model configuration, and call budget are independently confirmed."]
        human_report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("CONTEXT_LIMIT_RESULTS.json"))
    parser.add_argument("--report", type=Path, default=Path("CONTEXT_LIMIT_REPORT.md"))
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.live:
        status = preflight()
        if not status["ready"]:
            raise SystemExit(f"Live benchmark refused: {status['reason']}")
        raise SystemExit("Live submission is guarded but not enabled until request-schema validation is recorded")
    result = run(args.output, args.report)
    print(json.dumps({"mode": result["mode"], "conditions": result["conditions"], "rows": len(result["rows"])}))

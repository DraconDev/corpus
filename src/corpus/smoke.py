"""Credentialed one-request smoke test for the demo corpus."""

from __future__ import annotations

import argparse
import sys

from .analysis import analyze_with_savant
from .packer import pack_directory


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one Savant request against a demo corpus")
    parser.add_argument("path", nargs="?", default="demo", help="Corpus directory")
    args = parser.parse_args()
    pack = pack_directory(args.path, mode="docs")
    try:
        findings = analyze_with_savant(pack)
    except RuntimeError as exc:
        print(f"smoke test failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    print(f"scanned={pack.root}")
    print(f"documents={len(pack.documents)} tokens~={pack.token_estimate} fingerprint={pack.fingerprint}")
    print(f"findings={len(findings)}")
    for finding in findings:
        print(f"[{finding.severity}] {finding.summary}")
        print(f"  paths: {', '.join(finding.paths)}")
        for evidence in finding.evidence:
            print(f"  evidence: {evidence}")

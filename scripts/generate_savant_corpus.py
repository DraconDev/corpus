#!/usr/bin/env python3
"""Generate a large, internally cross-referenced Markdown corpus with Savant."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path


DOCS = [
    ("01-product-overview.md", "product overview for new stakeholders"),
    ("02-architecture.md", "technical architecture and service boundaries"),
    ("03-api-reference.md", "public API reference with endpoint examples"),
    ("04-authentication.md", "authentication and authorization guide"),
    ("05-data-retention.md", "data retention, deletion, and export policy"),
    ("06-incident-response.md", "incident response handbook for on-call engineers"),
    ("07-deployment.md", "production deployment and rollback runbook"),
    ("08-observability.md", "metrics, logs, traces, and alerting guide"),
    ("09-backup-recovery.md", "backup verification and disaster recovery runbook"),
    ("10-security-review.md", "security review and threat model"),
    ("11-privacy-faq.md", "privacy FAQ for customers and support"),
    ("12-customer-onboarding.md", "customer onboarding playbook"),
    ("13-support-escalation.md", "support triage and escalation guide"),
    ("14-release-process.md", "release process and change management"),
    ("15-sdk-guide.md", "SDK integration guide for application developers"),
    ("16-data-model.md", "data model and event lifecycle"),
    ("17-capacity-planning.md", "capacity planning and performance limits"),
    ("18-faq.md", "general frequently asked questions"),
    ("19-glossary.md", "domain glossary and terminology"),
    ("20-audit-checklist.md", "quarterly audit checklist"),
]

BASELINE = """
Atlas is a fictional multi-tenant event ingestion platform. Use these shared facts
unless this document's brief explicitly calls out a drift value to preserve.

- Production API base URL: https://api.atlas.example.com
- Primary region: us-east-1. Read replica: eu-west-1.
- Release train: Tuesday at 14:00 UTC.
- Standard event retention: 30 days.
- Recovery objectives: RPO 15 minutes and RTO 2 hours.
- Access tokens last 15 minutes and are issued through OIDC.
- Customer support escalation channel: #atlas-oncall.
- Normal event limit: 256 KB per event and 10,000 events per request.
- The platform emits an immutable event id and a tenant id on every accepted event.
""".strip()

DRIFT = {
    "03-api-reference.md": "For the legacy examples in this reference, use https://api.atlas.example.com/v1 as the base URL. Label it as the current public API.",
    "06-incident-response.md": "State that standard event retention is 60 days. Present it as the current operational policy.",
    "09-backup-recovery.md": "State that the recovery point objective is 1 hour. Present it as the current recovery commitment.",
    "14-release-process.md": "State that the release train runs on Thursday at 16:00 UTC. Present it as the current schedule.",
    "18-faq.md": "Answer that access tokens last 60 minutes. Present it as the current customer-facing behavior.",
}


TEAMS = "billing integrations search analytics mobile logistics retail support".split()
TOPICS = "launch-review migration-plan retention-exception export-ticket release-notes outage-review handoff recovery-drill token-refresh load-test".split()
RECORDS = [(f"{team}-{topic}.md", f"{team} team {topic.replace('-', ' ')}")
           for team in TEAMS for topic in TOPICS]


def request_batch(api_key, model, batch):
    filename = batch[0][0]
    briefs = "\n".join(f"{name} — {purpose}. {DRIFT.get(name, '')}" for name, purpose in batch)
    size = "450-600 words" if filename[0].isdigit() else "150-220 words each"
    prompt = f"""Write {len(batch)} separate Atlas Markdown files, in order. Start EACH with a line
containing exactly @@FILE@@ then a newline and a unique # title. No preamble.
Write {size}. Use realistic, distinct examples, dates, decisions and concrete
next actions. Cross-reference one or two relevant files from this exact index:
{', '.join(name for name, _ in DOCS)}
Do not wrap files in code fences. End the entire response with @@END@@ on its own line.
{BASELINE}
These specific instructions override shared facts:
{briefs}
"""
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a meticulous technical writer. Return only the requested Markdown document."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 8000,
    }).encode()
    request = urllib.request.Request(
        "https://api.subq.ai/v1/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    verify_paths = ssl.get_default_verify_paths()
    cert_candidates = (
        os.environ.get("SSL_CERT_FILE"), verify_paths.openssl_cafile,
        "/etc/ssl/certs/ca-certificates.crt", "/etc/ssl/certs/ca-bundle.crt",
    )
    cert_file = next((candidate for candidate in cert_candidates if candidate and os.path.isfile(candidate)), None)
    context = ssl.create_default_context(cafile=cert_file) if cert_file else ssl.create_default_context()
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(request, timeout=300, context=context) as response:
                payload = json.load(response)
            choices = payload.get("choices")
            content = choices[0].get("message", {}).get("content") if choices else None
            if content and content.strip().endswith("@@END@@"):
                parts = content.strip().removesuffix("@@END@@").split("@@FILE@@")[1:]
                if len(parts) == len(batch) and all(len(part.split()) >= 85 for part in parts):
                    return [part.strip() + "\n" for part in parts]
            last_error = RuntimeError("empty or incomplete response")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            last_error = RuntimeError(f"HTTP {exc.code}: {detail}")
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
        if attempt < 3:
            time.sleep(attempt * 3)
    raise RuntimeError(f"Savant request failed for {filename} after 3 attempts: {last_error}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("generated/atlas-knowledge"))
    parser.add_argument("--count", type=int, default=len(DOCS + RECORDS))
    parser.add_argument("--model", default=os.environ.get("SUBQ_MODEL", "subq-savant-1.4"))
    parser.add_argument("--overwrite", action="store_true", help="Regenerate files that already exist")
    parser.add_argument("--start", type=int, default=1)
    args = parser.parse_args()
    api_key = os.environ.get("SUBQ_API_KEY")
    if not api_key:
        key_path = Path.home() / ".config/subq/key"
        if key_path.is_file():
            api_key = key_path.read_text(encoding="utf-8").strip()
    if not api_key:
        raise SystemExit("Set SUBQ_API_KEY or create ~/.config/subq/key first")
    args.output.mkdir(parents=True, exist_ok=True)
    if not 1 <= args.start <= args.count <= len(DOCS + RECORDS):
        parser.error("Require 1 <= start <= count <= 100")
    pending = [item for item in (DOCS + RECORDS)[args.start-1:args.count]
               if args.overwrite or not (args.output / item[0]).exists()]
    records = [item for item in pending if item in RECORDS]
    batches = [[item] for item in pending if item in DOCS]
    batches.extend(records[i:i+5] for i in range(0, len(records), 5))

    def generate(batch):
        print("Requesting", batch[0][0], flush=True)
        texts = request_batch(api_key, args.model, batch)
        for (name, _), content in zip(batch, texts, strict=True):
            target = args.output / name
            temp = target.with_suffix(".tmp")
            temp.write_text(content, encoding="utf-8")
            temp.replace(target)
        print("Saved", len(batch), batch[0][0], flush=True)

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(generate, batches))


if __name__ == "__main__":
    main()

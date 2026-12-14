#!/usr/bin/env python3
"""Materialize a detailed, cross-referenced Atlas work graph from Savant seed documents."""
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

TEAMS = ["billing", "integrations", "search", "analytics", "mobile", "logistics", "retail", "support", "identity", "data-platform", "risk", "developer-experience"]
WORKSTREAMS = ["ingestion", "tenant-isolation", "retention", "exports", "reconciliation", "regional-failover", "observability", "rate-limits", "schema-evolution", "customer-migration"]
ARTIFACTS = ["decision-record", "requirements", "design-review", "runbook", "test-plan", "incident-review", "customer-call", "launch-checklist", "retro", "audit-evidence"]
OWNERS = ["Asha Patel", "Marco Silva", "Lena Ortiz", "Priya Raman", "Tom Becker", "Dana Whitfield", "Nadia Chen", "Jon Bell"]

BASELINE = {
    "api": "https://api.atlas.example.com",
    "region": "us-east-1 primary with eu-west-1 read replica",
    "retention": "30 days",
    "rpo": "15 minutes",
    "rto": "2 hours",
    "token": "15 minutes",
    "release": "Tuesday at 14:00 UTC",
    "support": "#atlas-oncall",
    "event_limit": "256 KB per event and 10,000 events per request",
}

TEMPLATES = {
    "decision-record": "Decision record for a cross-team change. Include decision drivers, rejected alternatives, compatibility impact, rollout gates, owners, and explicit links to dependent artifacts.",
    "requirements": "Detailed product and engineering requirements. Include numbered functional requirements, non-functional targets, acceptance tests, failure behavior, observability, permissions, and migration constraints.",
    "design-review": "Architecture review notes. Include current state, proposed state, interfaces, data flow, trust boundaries, failure modes, capacity assumptions, and unresolved reviewer questions.",
    "runbook": "Operator runbook. Include preconditions, commands, dashboards, decision points, rollback steps, escalation, evidence to capture, and a worked example from detection to closure.",
    "test-plan": "Test plan with unit, integration, contract, load, security, recovery, and tenant-isolation cases. Include fixtures, expected evidence, owners, and exit criteria.",
    "incident-review": "Blameless incident review. Include timeline, customer impact, detection, contributing factors, containment, recovery, follow-up actions, and links to the relevant runbook and test plan.",
    "customer-call": "Customer call record. Include customer context, exact questions, commitments, examples, risks, follow-up owners, dates, and links to product and support artifacts.",
    "launch-checklist": "Launch checklist. Include preflight checks, schema and API compatibility, migration sequencing, dashboards, support readiness, rollback triggers, and sign-off evidence.",
    "retro": "Delivery retrospective. Include what changed, what worked, what failed, measurable outcomes, hidden coupling discovered, actions, and dependencies on other teams.",
    "audit-evidence": "Audit evidence packet. Include control objective, scope, evidence identifiers, access review, change history, exception handling, retention, reviewer notes, and a conclusion.",
}


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def document(team: str, stream: str, artifact: str, ordinal: int, seed_excerpt: str) -> str:
    ident = f"AT-{team[:3].upper()}-{stream[:3].upper()}-{artifact[:3].upper()}-{ordinal:04d}"
    owner = OWNERS[(ordinal + len(team) + len(stream)) % len(OWNERS)]
    reviewer = OWNERS[(ordinal * 3 + len(artifact)) % len(OWNERS)]
    previous = f"{team}-{stream}-{ARTIFACTS[(ARTIFACTS.index(artifact)-1)%len(ARTIFACTS)]}-{ordinal:04d}"
    next_artifact = f"{team}-{stream}-{ARTIFACTS[(ARTIFACTS.index(artifact)+1)%len(ARTIFACTS)]}-{ordinal:04d}"
    hash_id = hashlib.sha1(ident.encode()).hexdigest()[:10]
    drift = ""
    if team == "risk" and stream == "regional-failover" and artifact == "runbook":
        drift = "\n> Exception under review: this runbook still names eu-west-1 as a write promotion target. The architecture record says it is read-only. Do not resolve this discrepancy silently.\n"
    if team == "support" and stream == "retention" and artifact == "customer-call":
        drift = "\n> Customer statement to verify: the account team quoted a 60-day retention window. The current policy record says 30 days. Preserve the exact wording until Legal confirms the correction.\n"
    if team == "developer-experience" and stream == "rate-limits" and artifact == "requirements":
        drift = "\n> Compatibility note: an older SDK example uses 12,000 events per request. The platform baseline is 10,000. Add a contract test before publishing.\n"
    return f"""# {team.replace('-', ' ').title()} · {stream.replace('-', ' ').title()} · {artifact.replace('-', ' ').title()} · {ordinal:04d}

**Artifact ID:** `{ident}`  
**Owner:** {owner}  
**Reviewer:** {reviewer}  
**Status:** active working record  
**Last reviewed:** 2026-12-{(ordinal % 27) + 1:02d}  
**Evidence hash:** `{hash_id}`

## Purpose and decision context

This is a detailed working record for the **{team}** team and the **{stream}** workstream. It is part of the Atlas operating system, not a summary of a separate document. The record captures the specific people, interfaces, checks, evidence, and follow-up needed to make the work reproducible. It must be read alongside the source handbooks and the neighboring records linked below.

The platform baseline is the production API at `{BASELINE['api']}`, with {BASELINE['region']}. Standard event retention is {BASELINE['retention']}. Recovery objectives are RPO {BASELINE['rpo']} and RTO {BASELINE['rto']}. OIDC access tokens last {BASELINE['token']}. The normal event limit is {BASELINE['event_limit']}. Releases normally happen {BASELINE['release']}. Escalation goes to `{BASELINE['support']}`.

The seed material that informed this record included the following Savant-generated context excerpt:

> {seed_excerpt}

## Scope and concrete work

{TEMPLATES[artifact]}

For this record, the team must trace an accepted event from request authentication through validation, immutable event-id assignment, tenant isolation, persistence, delivery, and audit evidence. Record the request ID, tenant ID, event ID, region, schema version, operator, and timestamp for every example. A reviewer must be able to reproduce the result from the evidence in this file without relying on an undocumented conversation.

The implementation sequence is explicit. First, confirm the source schema and compatibility contract. Second, stage the change behind a flag and exercise it against a tenant-scoped fixture. Third, compare old and new behavior on representative traffic. Fourth, verify dashboards, alerts, support instructions, and rollback conditions. Fifth, attach the evidence identifiers to the launch record. A change is incomplete if the code works while the runbook, support response, or customer-facing explanation remains stale.

## Interfaces, dependencies, and evidence

The upstream dependency is `{previous}`. The downstream dependency is `{next_artifact}`. Related source files include `02-architecture.md`, `03-api-reference.md`, `05-data-retention.md`, `07-deployment.md`, `09-backup-recovery.md`, and `20-audit-checklist.md`. The team must also check the matching records for the other workstreams because rate limits, retention, regional behavior, and identity claims are shared constraints.

Record these evidence items in the final review:

1. A request and response pair with redacted payload, tenant ID, event ID, schema version, and status code.
2. A dashboard link or exported metric showing success rate, p95 and p99 latency, rejected events, retry volume, and regional split.
3. A test run identifier covering the normal path, duplicate event, malformed schema, expired token, cross-tenant access attempt, and regional failure.
4. A change or migration identifier showing who approved the action and when rollback remains safe.
5. A support or customer acknowledgement when behavior, retention, export timing, or limits are visible externally.

## Risks and follow-up

The main risk is hidden coupling. A local change can appear correct while another team still assumes a different retention window, token lifetime, API path, release time, or failover target. Search for the exact terms in the linked artifacts before sign-off. A second risk is evidence loss. Do not close an action because a dashboard is green if the raw request, test fixture, and decision record are missing. A third risk is partial rollout. Segment by tenant and region, keep the flag reversible, and state the rollback trigger in numbers.

The owner will update this record after the next rehearsal. The reviewer will verify each evidence item and either mark the artifact complete or create a new linked record. Open questions remain assigned, dated, and visible. No downstream consumer should infer a policy from this record without checking the canonical handbook and the current scan report.
{drift}
## Review log

- 2026-12-01 — {owner} created `{ident}` from the connected Atlas seed set.
- 2026-12-08 — {reviewer} requested explicit tenant-isolation evidence and a rollback threshold.
- 2026-12-14 — Scan this folder with Corpus and compare the finding IDs against the previous run.
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("generated/atlas-megacorpus"))
    parser.add_argument("--target-tokens", type=int, default=1_050_000)
    parser.add_argument("--seed", type=Path, default=Path("generated/atlas-knowledge"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    seeds = sorted(args.seed.glob("*.md"))
    excerpts = []
    for path in seeds:
        text = path.read_text(encoding="utf-8").replace("\n", " ")
        excerpts.append(f"{path.name}: {text[:360]}")
    if not excerpts:
        raise SystemExit("Savant seed corpus is missing. Generate generated/atlas-knowledge first.")
    index = 0
    created = 0
    estimated = 0
    while estimated < args.target_tokens:
        team = TEAMS[index % len(TEAMS)]
        stream = WORKSTREAMS[(index // len(TEAMS)) % len(WORKSTREAMS)]
        artifact = ARTIFACTS[(index // (len(TEAMS) * len(WORKSTREAMS))) % len(ARTIFACTS)]
        ordinal = index + 1
        name = f"{team}-{stream}-{artifact}-{ordinal:04d}.md"
        target = args.output / name
        if not target.exists():
            text = document(team, stream, artifact, ordinal, excerpts[index % len(excerpts)])
            target.write_text(text, encoding="utf-8")
            created += 1
            estimated += max(1, len(text) // 4)
        else:
            estimated += max(1, target.stat().st_size // 4)
        index += 1
    print(f"wrote {created} files to {args.output}")
    print(f"estimated tokens: {estimated:,}")
    print(f"total files: {len(list(args.output.glob('*.md'))):,}")


if __name__ == "__main__":
    main()

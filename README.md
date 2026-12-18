# Corpus

**Reads an entire document collection in one model pass, then reports where it contradicts itself.**

Point it at a repository, a mail export, a Drive folder, or any folder of documents. Corpus packs the whole thing — no chunking, no embedding index, no retrieval step — and asks one question across all of it. The answer comes back as findings with a citation on both sides of every contradiction.

Entry for **SubQ Contextmaxxing** — *Best Document Intelligence*.

One scan, 3.05M tokens, three contradictions, each with a quote from both sides:

```
Corpus  ·  Atlas heavy demo  ·  3,049,919 est. tokens  ·  2,327 records
Scan #1 · 3 findings

[HIGH] The account team quoted a 60-day retention window against a 30-day policy
    docs-Atlas-work-graph/support-retention-customer-call-0752.md: quoted a 60-day retention window
    docs-Atlas-work-graph/analytics-retention-audit-evidence-1108.md: Standard event retention is 30 days.

[HIGH] A failover runbook names eu-west-1 as a write promotion target while the baseline keeps it read-only
    docs-Atlas-work-graph/risk-regional-failover-runbook-0431.md: eu-west-1 as a write promotion target
    docs-Atlas-work-graph/analytics-regional-failover-audit-evidence-1144.md: eu-west-1 read replica

[HIGH] An SDK example allows 12,000 events per request while the platform limit is 10,000
    docs-Atlas-work-graph/developer-experience-rate-limits-requirements-0216.md: 12,000 events per request
    docs-Atlas-work-graph/analytics-rate-limits-audit-evidence-1168.md: 10,000 events per request
```

## How we used Savant

Savant is the model doing the long-context work; the product around it is Corpus.

- **One request per audit.** `src/analysis.rs` builds a single `POST https://api.subq.ai/v1/chat/completions` with `model: subq-savant-1.4`, a system prompt carrying the audit rules and JSON output schema, and one user message containing the audit focus plus the **entire packed corpus**. `max_tokens: 16000`, `reasoning_effort: low` — at multi-million-token inputs the default reasoning budget is spent before any answer is written, which returns an empty message. No chunking, no map-reduce, no retrieval lane feeding the model.
- **Measured on the demo corpus:** the live scan billed **2,630,121 input tokens** and returned **5 findings in 48 seconds** (2 high, 2 medium, 1 low), each citing the records that disagree.
- **The whole 3M-token corpus is genuinely in the prompt.** The committed demo corpus measures **3,049,919 estimated tokens across 2,327 records (76.2% of a 4M window)** and is sent as one message. `0 ignored` — nothing is dropped to make it fit.
- **Every finding must cite verbatim evidence.** Sources are validated against the packed documents; a path that was not in the corpus, or a quote that is not an exact source line, invalidates the finding instead of being shown.
- **We measured where long context actually pays.** Two controlled studies are in this repo, including where the single-pass approach loses: [full-context vs deterministic retrieval](BENCHMARK_REPORT.md), and a [context-size study](CONTEXT_LIMIT_REPORT.md) that records its own budget overrun rather than hiding it.

## Why one pass

An agent with a file browser reads a corpus one file at a time and keeps notes; those notes are lossy, and the contradictions worth finding live *between* files. A 60-day promise in a support call and the 30-day policy in an audit packet are only contradictory when both are in front of you at once.

Measured on this repo's own fixtures:

| Run | Input to the model | Correct findings |
|---|---:|---:|
| Settlement audit, full receipts | 1,800,232 tokens | **4 / 4** |
| Same question, daily aggregates only | 63,822 tokens | 0 / 4 |
| Full corpus vs deterministic BM25 (top-3) | 919,665 vs 226 tokens | **1.00 vs 0.00 recall** |
| 4M context condition, verified citation check | 4,184,467 tokens | **10 / 10 findings, 0 false positives** |
| Demo corpus, live Savant scan | 2,630,121 billed tokens | **5 findings in 48s** |

Details: [ATLAS_REPORT.md](ATLAS_REPORT.md), [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md), [CONTEXT_LIMIT_REPORT.md](CONTEXT_LIMIT_REPORT.md).

## Try it in one command

The 3M-token demo corpus is committed, so there is nothing to build or download:

```bash
cargo run --bin corpus-launcher -- --demo
```

Open <http://127.0.0.1:8787> → the **Atlas heavy demo** project opens → press **Run audit**.

`--demo` uses the deterministic offline analyzer, so it needs no API key and makes no network calls. It returns three contradictions that genuinely exist in that corpus, each citing two records:

| Finding | Exception | Baseline |
|---|---|---|
| Retention | "quoted a 60-day retention window" | "Standard event retention is 30 days." |
| Failover | "eu-west-1 as a write promotion target" | "eu-west-1 read replica" |
| Rate limits | "12,000 events per request" | "10,000 events per request" |

For a real scan, set `SUBQ_API_KEY` (or write it to `~/.config/subq/key`) and run `cargo run --bin corpus-launcher -- --port 8787`. The same project then goes to Savant in a single request.

The project header reports `2,327 files · 3,049,919 est. tokens · 76.2% of 4M context · 0 ignored`, and every citation chip opens the document it quotes.

## What it reports

Each finding carries a severity, a category, the paths on both sides, and evidence lines quoted from those paths. Clicking a citation opens the source document at that line, so a reviewer can check the claim instead of trusting it.

Re-scans diff against the last fingerprint: new contradictions, resolved ones, and documents that changed since the baseline.

## Sources

| Mode | What it reads |
|---|---|
| Repository | Source trees with dependencies and build output excluded by default |
| Mail export | `.eml`, `.mbox`, `.mailbox` folders, with quoted chains stripped |
| Documents | Markdown, text, PDF, DOCX, PPTX, ODT, RTF |
| Cloud | GitHub repository, Google Drive folder, Gmail query |
| Project | Several sources packed as one corpus |

Corpus is read-only. It never edits the corpus it inspects.

## How it works

- `src/packer.rs` walks a source, applies exclusions, extracts text, and produces one deterministic prompt plus a fingerprint.
- `src/analysis.rs` sends that prompt to Savant, parses findings, and validates citations against the packed documents.
- `src/storage.rs` keeps scans in local SQLite so later runs can diff against a baseline.
- `src/server.rs` serves the workspace and the API; `src/corpus/workspace.html` is the single-page UI.
- `scripts/` holds the Python fixtures and the three measurement studies.

Local endpoints are documented in [API.md](API.md); the demo runbook is in [DEMO.md](DEMO.md); the implementation plan is in [PLAN.md](PLAN.md).

## Development

```bash
cargo test --locked --offline        # Rust suite
cargo fmt --all -- --check
python3 -m pytest -q                 # legacy Python packer/scoring suite
```

A GitHub Actions workflow with the same three steps is included in [.github/workflows/test.yml](.github/workflows/test.yml); Actions is disabled on this repo for now, so run the commands above locally.

## Limits we know about

- The offline analyzer is rule-based; it demonstrates the report path, not model quality.
- Estimated tokens are character-based and can differ from billed usage.
- One synthetic corpus cannot settle long-context versus hybrid retrieval in general. The studies here measure evidence selection at unequal input budgets, and none of them claims to disprove all RAG systems.
- Scheduled rescans and notifications are not implemented; runs are user-triggered.

## License

MIT — see [LICENSE](LICENSE).

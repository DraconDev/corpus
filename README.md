# Corpus

**What a big context window is actually worth, measured.**

Corpus audits a whole document collection in a single model pass and reports where the records contradict each other, quoting the line on each side.

Here is a real finding from a live scan of the committed 2,327-record demo corpus. The model cited five records as jointly contradicting the retention policy:

```text
[HIGH] Multiple approved retention exceptions far exceed the standard 30-day policy,
       so a uniform 30-day customer statement is incomplete.

       cited records at 173,968 and 2,094,596 estimated tokens
       -> 1,920,628 tokens apart, 64% of the corpus
```

Those five records sit up to **1.92M tokens apart**. A 1M window holds one side of that. Top-k retrieval ranks each record on its own wording, and none of them says "policy violation". A summariser merges the exceptions and the rule into one paragraph, where the disagreement quietly becomes an opinion. A window that contains all five can report the conflict with all five citations.

The rest of the same scan:

```text
[HIGH]   A customer was quoted a 60-day retention window; the policy says 30 days
[MEDIUM] Export requests target data already past the retention window      206,313 apart
[MEDIUM] Customer FAQ says access tokens last 60 minutes; the baseline says 15
[LOW]    Release docs say Thursday 16:00 UTC; the baseline says Tuesday 14:00  499,011 apart
```

`2,327 records · 2,630,121 billed input tokens · 0 ignored · 5 findings in 48s`

Reproduce the distances: `python3 scripts/finding_spans.py demo/atlas-work-graph evidence/scan-9.json`. The scan itself is in [evidence/scan-9.json](evidence/scan-9.json).

## What a 200K window sees

For the sake of argument: same corpus, same question, two lanes. Full lane gets all 2,327 records (3.04M estimated tokens). The 200K lane gets the top 153 records a BM25 ranking fills to the same question — a fair 200K budget, not a token sample.

| Question asked | 4M window (whole corpus) | 200K window (top-153 retrieval) |
|---|---|---|
| Which record names `eu-west-1` as a write promotion target, and does that conflict with the baseline? | Names the runbook, quotes it, and states the conflict with the read-replica baseline | **"No record in the corpus designates eu-west-1 as a write promotion target"** |
| What is the maximum events per request, and does any record state a different value? | Finds the requirements records citing 12,000 against the 10,000 platform limit | **"The maximum number of events per request is 10,000. No record in the corpus states a different value."** |

The 200K lane does not return "I could not find it". It returns a confident all-clear, which is worse: a reviewer reads that as verification. The record it needed was outside the window, and retrieval never ranked it because a runbook line about a write target shares no vocabulary with a question about failover policy.

On the broad question, the pattern holds: the full corpus caught a planted contradiction with both sides cited, while both 200K lanes (retrieval-shaped and evenly-spread) caught none of the three planted contradictions — they returned neighbouring observations instead.

Reproduce: `python3 scripts/context_compare.py --prepare /tmp/ctxcmp --full-report evidence/scan-9.json` and the saved runs in [evidence/context-compare.json](evidence/context-compare.json).

### Can a 200K model just look it up?

Fair challenge: the lane above had no search tool, so "no record seems to indicate" was partly the harness talking. We ran it again with a literal search tool over the same corpus and up to five search rounds.

It does try. On the failover question the model's first query was `eu-west-1 write promotion target`, it found the runbook in round one, and it answered with the right citation. Two of three tool variants recovered it. The third variant returned baseline lines instead of the exception line and the model then said no such record existed.

On the rate-limit question it composed five sensible queries (`events per request`, `maximum number of events`, `events per batch`…) and never got the 12,000 line back, because that sentence shares its wording with thousands of boilerplate copies of the baseline. It answered that it could not verify a different value.

So: retrieval can recover these when the query vocabulary is guessable from the question, and degrades exactly when the exception reuses the baseline's words. Long context does not have to guess a query, which is the whole difference. All six runs are in [evidence/lookup-experiment.json](evidence/lookup-experiment.json); the tool variants differ only in how matches are capped, and that alone flipped a result — a retrieval-precision effect, not a context-size one.

## The question it answers

> What does my organisation collectively know that nobody has put together yet?

Nobody owns that question. Search answers "where is X mentioned". An assistant answers "what does this document say". A coding agent walks files one at a time and keeps lossy notes. None of them can tell you that two teams documented incompatible truths six months apart, because the contradiction only exists when both documents are in front of you at once.

## What it is not

Not a chatbot over your files, and not a summariser. A summary is where contradictions go to die: compress a 60-day promise and a 30-day policy into one paragraph and the disagreement becomes the model's opinion. Corpus keeps both records, quotes both lines, and refuses a finding whose evidence it cannot verify.

## How it works

1. **Pack.** Walk a source — repository, mail export, Drive folder, document folder — apply exclusions, extract text, and assemble one deterministic prompt with a content fingerprint.
2. **Audit.** Send that prompt as a single request, so every document is in the same context window as every other.
3. **Verify.** Parse findings, then check every citation against the packed documents. Unknown path or inexact quote: the finding is withheld, not shown.
4. **Compare.** Store scans locally; the next run diffs against the fingerprint and reports new, resolved and changed findings.

## Evidence that one pass earns its cost

Measured on this repo's fixtures, same questions, same ground truth:

| Run | Input to the model | Correct findings |
|---|---:|---:|
| Settlement audit, full receipts | 1,800,232 tokens | **4 / 4** |
| Same question, daily aggregates only | 63,822 tokens | 0 / 4 |
| Full corpus vs deterministic BM25 (top-3) | 919,665 vs 226 tokens | **1.00 vs 0.00 recall** |
| 4M-context condition, verified citations | 4,184,467 tokens | **10 / 10 findings, 0 false positives** |
| Demo corpus, live scan | 2,630,121 billed tokens | **5 findings in 48s** |

Read the studies: [ATLAS_REPORT.md](ATLAS_REPORT.md) (full receipts vs aggregates), [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md) (deterministic retrieval lanes), [CONTEXT_LIMIT_REPORT.md](CONTEXT_LIMIT_REPORT.md) (context size, with its own budget overrun disclosed rather than hidden).

## Try it

The 2,327-record demo corpus is committed, so there is nothing to generate or download:

```bash
cargo run --bin corpus-launcher -- --demo
```

Open <http://127.0.0.1:8787>; the **Atlas heavy demo** project opens; press **Run audit**. `--demo` runs the deterministic offline analyzer, so it needs no key and makes no network calls. It returns three contradictions that genuinely exist in that corpus:

| Finding | Exception | Baseline |
|---|---|---|
| Retention | "quoted a 60-day retention window" | "Standard event retention is 30 days." |
| Failover | "eu-west-1 as a write promotion target" | "eu-west-1 read replica" |
| Rate limits | "12,000 events per request" | "10,000 events per request" |

For a real audit, set `SUBQ_API_KEY` (or write it to `~/.config/subq/key`) and run `cargo run --bin corpus-launcher -- --port 8787`. Same project, same corpus, one model request.

## Sources

| Mode | What it reads |
|---|---|
| Repository | Source trees, dependencies and build output excluded by default |
| Mail export | `.eml`, `.mbox`, `.mailbox`, with quoted chains stripped |
| Documents | Markdown, text, PDF, DOCX, PPTX, ODT, RTF |
| Cloud | GitHub repository, Google Drive folder, Gmail query |
| Project | Several sources audited as one corpus |

Corpus is read-only. It never edits the corpus it inspects, and the reports stay local (SQLite under your user data directory).

## Model integration

Savant does the long-context reasoning; Corpus is the audit around it.

- `src/analysis.rs` issues one `POST https://api.subq.ai/v1/chat/completions` per audit: `model: subq-savant-1.4`, a system prompt holding the audit rules and JSON schema, and one user message containing the focus plus the **entire packed corpus**. No chunking, no map-reduce, no retrieval lane in front of the model.
- `reasoning_effort: low` and `max_tokens: 16000`. Measured: at multi-million-token inputs the default reasoning budget is spent before any answer is written (`finish_reason: length`, null message), which is why the request pins the lower effort.
- The demo corpus is **3,049,919 estimated tokens across 2,327 records (76.2% of a 4M window)** sent as one message, with `0 ignored`.
- Citations are validated against the packed documents after the response returns, and an unambiguous bare filename is resolved to its packed path; ambiguous or unknown sources are withheld.

## Development

```bash
cargo test --locked --offline        # Rust suite
cargo fmt --all -- --check
python3 -m pytest -q                 # Python packer and scoring suite
cargo clippy --all-targets -- -D warnings
```

A workflow with the same steps lives in [.github/workflows/test.yml](.github/workflows/test.yml); Actions is disabled on this repo, so run them locally.

Code map: `src/packer.rs` (sources → prompt + fingerprint), `src/analysis.rs` (request, parsing, citation checks), `src/storage.rs` (scans, diffs), `src/server.rs` + `src/corpus/workspace.html` (workspace UI and API), `scripts/` (fixtures and measurement studies). Endpoints are in [API.md](API.md), the demo runbook in [DEMO.md](DEMO.md), the plan in [PLAN.md](PLAN.md).

## Roadmap

- Scheduled audits with a review queue, so drift surfaces without anyone remembering to press a button.
- Source-level rules (for example "this folder is authoritative for retention").
- Per-finding accept/dismiss with history, so a reviewed contradiction stops resurfacing.
- Hybrid retrieval as a pre-filter for very large or low-signal corpora — the benchmark harness for that comparison already exists.

## Limits

- The offline analyzer is rule-based. It demonstrates the report path, not model quality.
- Token counts are character-based estimates; the report shows billed input tokens separately when a live scan runs.
- One synthetic corpus cannot settle long-context vs hybrid retrieval in general. These studies measure evidence selection at unequal input budgets, and none claims to disprove RAG.
- Runs are user-triggered; there are no notifications yet.

## Context

Corpus was built for the SubQ Contextmaxxing competition; the submission notes are in [docs/contest-submission.md](docs/contest-submission.md). The product direction above is independent of that: the audit loop, not the context window, is the point.

## License

MIT — see [LICENSE](LICENSE).

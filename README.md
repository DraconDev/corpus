# Corpus

**Whole-corpus scanner — reads a source collection in one pass, periodically, and reports where it disagrees with itself.**

Contest entry (SubQ Contextmaxxing, deadline 2026-12-15 11:59pm PT) — targeting **Best Coding Application** ($5,000: half cash / half credits).

## The idea in one line

Open Corpus in a browser, point it at a repository, mail export, Drive folder, or local document folder, and it reads the selected source material in *one pass*. It reports inconsistencies, drift, risks, and ideas the corpus contains but nobody has connected.

## Why one-shot, not an agent

Coding agents clone down and climb files one by one; their synthesis is lossy notes. Corpus ingests atomically: cross-file patterns (auth implemented three ways, a changed API updated in four of five places) only exist when everything is visible at once. That single-pass guarantee is the product — it holds for any source set larger than a coding agent can hold in notes, and demo corpora are chosen to clear 1M tokens honestly (source + docs only, no build artefacts).

## Web application

Corpus is planned as a local web application. A small local service handles filesystem access, token counting, corpus assembly, provider credentials, scan persistence, and fingerprint comparison. The browser provides the scan setup, progress view, token counter, file tree, findings, evidence, and rescan history.

The scanner is read-only. It reports findings with source paths and evidence, while the person using it decides what to change.

The implementation plan, architecture, delivery phases, and first-demo acceptance criteria are in [PLAN.md](PLAN.md).

The repeatable browser and terminal demonstration steps are in [DEMO.md](DEMO.md).

The local endpoint contract is in [API.md](API.md).

The current workspace usability audit and ordered implementation backlog are in [WORKSPACE_AUDIT.md](WORKSPACE_AUDIT.md).

## Workspace assistant

Choose a source on Overview, type a request and press **Send**. Try “What port is configured?”, “Create project Release and scan it for conflicting deadlines” or “Scan project Release for stale configuration.” For multiple sources, include exact paths such as “Create project Review from local folders demo and src and scan it for port mismatches.”

The Rust workspace sends your prompt to the model provider to determine the next step. For questions it then sends the original question and selected files for a cited answer. Follow-up questions in the Ask tab use the loaded files directly. For actions, check the proposed sources and edit the project name or audit focus before applying. Creating a project saves it locally even if preview fails. **Run audit** sends the previewed files and focus to the provider. Each provider request may incur usage charges.

The offline demo uses limited local rules and simulated answers. Run the isolated browser check with Chromium installed using `cargo test --locked --test workspace -- --ignored`.

## Product direction

The long-term workflow is recurring audits. Connect a source, choose what to include, run a baseline, and let later audits compare the corpus against that baseline. Corpus places new contradictions, drift, risks, and unresolved commitments into a report queue for people to work through.

The MVP is local and user-triggered. Connections supports provider sign-in. Scheduled runs and notifications are planned.

## Development status

The first vertical slice now includes deterministic repository packing, repository, mail, and document-folder modes, PDF, DOCX, PPTX, ODT, and RTF text extraction, source-only default exclusions, token estimates, content fingerprints, a browser preview endpoint, cancellable analysis jobs, a single-pass provider adapter, validated findings parsing, local SQLite persistence, rescan comparison, and a browser report view with file severity markers. A live provider smoke test has been verified against the demo corpus.

To test locally, run `cargo test` (or `PYTHONPATH=src python3 -m pytest -q` for the legacy Python suite). Start the native Rust web service with `cargo r` (or `cargo run --bin corpus-launcher`), then open `http://127.0.0.1:8787` in a browser. Run [the offline Atlas demo](DEMO.md) with `cargo r -- --demo`. The committed demo corpus loads without any build step and the browser opens the project preview automatically.

The shortest launch commands are `cargo r` (or `./run.sh`) for the provider-backed server and `cargo r -- --demo` for the offline demo over the committed 3M-token corpus. Both serve `http://127.0.0.1:8787` by default and automatically read `~/.config/subq/key` if `SUBQ_API_KEY` is unset. Set `CORPUS_PORT` when another port is needed.
No corpus generation is required for the demo: `demo/atlas-work-graph/` is committed (2,327 records, about 3.05M estimated tokens), and `demo/port-mismatch/` holds the three-file example.

After setting `SUBQ_API_KEY`, run `cargo run --bin corpus-launcher -- --smoke demo` for a one-request smoke test against `demo/`.

The `demo/` directory contains a deliberately inconsistent miniature corpus. Point the app at it to demonstrate cross-file findings without scanning the project’s own implementation.

## Generated fixture corpus

To create a larger cross-referenced fixture with realistic documentation drift, run `python scripts/generate_savant_corpus.py`. It reads the Pi-managed key from `~/.config/subq/key` when `SUBQ_API_KEY` is not set, resumes past existing files, and writes 100 Markdown documents to `generated/atlas-knowledge/` by default. The fixture contains 20 handbooks and 80 short team records, with a few intentional operational contradictions for Corpus to surface. Use `--count 8` for a smaller run or `--overwrite` to regenerate existing files.

The connected work-graph stress corpus is currently materialized at roughly 3 million estimated tokens across 2,327 Markdown records. Rebuild or extend it with `python scripts/build_mega_corpus.py --target-tokens 3000000`. Corpus exposes it as **Atlas work graph** in the Sources list.

## Modes (same packer, different corpus)

- **Repo** (first demo, browser file-tree markup for risk, staleness, and unguarded paths) — read-only, never edits
- **Mail** — mbox/eml export folder; quoted-chain stripping and dedupe in the packer
- **Drive / docs** — any synced or exported folder (Drive for Desktop mirrors locally; Notion exports are markdown folders)
- **Mixed folder** — a shared folder containing documents, text, and `.eml` or `.mbox` mail exports

Periodic re-scans diff against the last fingerprint: new contradictions and drift since last run. Human decides; Corpus only reports.

## Demo script

1. Choose a repository in the browser and review the included files
2. See the token counter, for example `2.xM tokens — source + docs only`
3. Start one request and review cited findings with affected paths
4. Click a file in the tree to see its findings and evidence
5. Re-scan after a change and review new, resolved, or changed findings

## Entry checklist

- [ ] Smoke test: Savant quality + true token counts (free API ends 2026-12-13)
- [ ] Packer: directory → single prompt (exclude deps/build artefacts)
- [ ] Local web app and repository mode
- [ ] Browser file-tree markup
- [ ] Periodic diff (fingerprints)
- [ ] Public repo (this one), README explains Savant's core role — **this file**
- [ ] Demo video/screenshots; X post tagging @subquadratic `#BuiltWithSavant #contest`
- [ ] Entry form at subq.ai/contextmax — fields: full name, email, X handle, country of residence, X post link, repo link, team members, 18+ confirmation + rules agreement. Entry counts only when post AND form both in. Deadline 2026-12-15 11:59pm PT

## Rules facts (verified 2026-12-12, subq.ai/contextmax/rules)

- Max 3 entries per person/team; each a different project, own X post + own form; one prize per entry
- Meaningful Savant use for the core long-context work required; other models allowed alongside
- Code public (any license) until winners announced (week of 2026-12-21)
- Prizes half cash / half SubQ API credits

## Account access

Open **Connections** to sign in. GitHub can reuse an existing `gh auth login` session with **Use GitHub CLI login**, so no GitHub OAuth app is needed on a developer machine. The other providers use their developer console, exact callback URL and environment variable names. Register an app once per provider. Restart Corpus and use **Sign in**. Run locally on the same origin as the registered callback (default `http://127.0.0.1:8787`). Keep credentials out of source files. Use a private loopback server only.

| Provider | Registration | New scan |
|---|---|---|
| GitHub | GitHub App with Contents read-only, installed on selected repositories | Enter owner/repository for up to 100 eligible text files on the default branch. Access depends on both app and user permissions. |
| Google | Web application client, enable both Gmail and Drive APIs, add your test user, grant both read scopes | Gmail query up to 50 messages or Drive folder ID for Google Docs and text among the first 50 direct children |
| Slack | team:read and private HTTPS callback via CORPUS_PUBLIC_URL | Account connection only |
| Microsoft | Web registration, User.Read | Account connection only |
| Dropbox | account_info.read | Account connection only |

Use `CORPUS_<PROVIDER>_CLIENT_ID` and `CORPUS_<PROVIDER>_CLIENT_SECRET` with GITHUB, GOOGLE, SLACK, MICROSOFT or DROPBOX. Register `/oauth/<provider>/callback` in lowercase. For a private HTTPS proxy, preserve the local host and set CORPUS_PUBLIC_URL to the exact browser origin. Avoid logging callback queries.

Preview retrieves provider content and uses temporary local files. Individual API responses are capped at 8 MB and a selection at 32 MB. Only the four most recent snapshots are available, for up to 30 minutes. Analyze sends the previewed input to the provider and saves the input and report in local SQLite. Tokens are stored unencrypted in `~/.local/share/corpus/connections.json` with owner-only file permissions. Sign in again on expiry. Disconnect forgets the local token and invalidates previews. Revoke provider authorization separately. Saved scans remain.

Example setup uses the Google account for both Drive and Gmail.

```sh
export CORPUS_GOOGLE_CLIENT_ID="..."
export CORPUS_GOOGLE_CLIENT_SECRET="..."
./run.sh
```

## Context-limit benchmark

[Review the archived comparison](CONTEXT_LIMIT_REPORT.md) or inspect `CONTEXT_LIMIT_RESULTS.json`. **Offline only:** the rerun made 25 submissions against a 12-call cap. Only six successful responses remain; the costs shown do not represent total spend. With the local `generated/atlas-operations` and `generated/context-study` archives, run `.venv/bin/python -m scripts.context_limit_benchmark replay --out /tmp/corpus-review` to verify and regenerate the report without credentials. The study has no live submission transport.

## Benchmarking full-context audits against retrieval

Run the offline benchmark from a clean checkout with `PYTHONPATH=src .venv/bin/python scripts/rag_benchmark.py --output BENCHMARK_REPORT.md --top-k 3`. It copies the existing generated Atlas settlement routing, signed terms, review queue, and linked ledgers into a temporary workspace, independently joins each disputed account to its exact receipt, and adds hidden terminology-drift, three-document contradiction, paraphrased-question, low-similarity, and no-violation controls. Retrieval uses a deterministic BM25 scorer with term frequency, inverse document frequency, document-length normalization, stable path tie-breaking, and a fixed top-k budget. No database, API key, or paid provider is required. The generated report includes both lanes' recall, false positives, citation precision and coverage, separate latency, token/context usage, expected evidence paths, a product recommendation, and an ordered follow-up backlog. The benchmark is an offline retrieval-coverage evaluation, not a claim about all hybrid or agentic RAG systems.

## Settlement audit

[Read the verified comparison](ATLAS_REPORT.md). The local workspace opens **Settlement audit** when the generated folder exists. Select **Report** to compare the saved findings, or **Files** to inspect individual receipts. Reanalyze sends the full folder with the same four-dispute question. The earlier Atlas work graph is a template stress test with broken references and repeated prose.

Run these commands from the repository root after creating the 100 Atlas documents. The build and report steps run locally. The other two each make a provider request and may incur usage charges.

```sh
uv run python scripts/atlas_trial.py build
uv run python scripts/atlas_trial.py overview
uv run python scripts/atlas_trial.py full
uv run python scripts/settlement_report.py
```

Generated sources and responses remain local under `generated/`. The synthetic ledger data is deterministic. Regenerated model prose and responses can vary.

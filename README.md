# Corpus

**Whole-corpus scanner — reads a source collection in one pass, periodically, and reports where it disagrees with itself.**

Contest entry (SubQ Contextmaxxing, deadline 2026-12-15 11:59pm PT) — targeting **Best Coding Application** ($5,000: half cash / half credits).

## The idea in one line

Open Corpus in a browser, point it at a repository, mail export, Drive folder, or local document folder, and it reads the selected source material in *one Savant request*. It reports inconsistencies, drift, risks, and ideas the corpus contains but nobody has connected.

## Why one-shot, not an agent

Coding agents clone down and climb files one by one; their synthesis is lossy notes. Corpus ingests atomically: cross-file patterns (auth implemented three ways, a changed API updated in four of five places) only exist when everything is visible at once. Savant's 4M context vs 1M for rivals is the whole point — demo corpora are chosen to clear 1M tokens honestly (source + docs only, no build artefacts).

## Web application

Corpus is planned as a local web application. A small local service handles filesystem access, token counting, corpus assembly, Savant credentials, scan persistence, and fingerprint comparison. The browser provides the scan setup, progress view, token counter, file tree, findings, evidence, and rescan history.

The scanner is read-only. It reports findings with source paths and evidence, while the person using it decides what to change.

The implementation plan, architecture, delivery phases, and first-demo acceptance criteria are in [PLAN.md](PLAN.md).

The repeatable browser and terminal demonstration steps are in [DEMO.md](DEMO.md).

The local endpoint contract is in [API.md](API.md).

## Product direction

The long-term workflow is recurring audits. Connect a source, choose what to include, run a baseline, and let later audits compare the corpus against that baseline. Corpus places new contradictions, drift, risks, and unresolved commitments into a report queue for people to work through.

The MVP is local and user-triggered. Future versions can add OAuth connections for Drive, Gmail, GitHub, Slack, and issue trackers, followed by scheduled runs and notifications.

## Development status

The first vertical slice now includes deterministic repository packing, repository, mail, and document-folder modes, PDF, DOCX, PPTX, ODT, and RTF text extraction, source-only default exclusions, token estimates, content fingerprints, a browser preview endpoint, cancellable analysis jobs, a Savant adapter, validated findings parsing, local SQLite persistence, rescan comparison, and a browser report view with file severity markers. A live Savant smoke test has been verified against the demo corpus.

To work on the packer locally, run `PYTHONPATH=src python3 -m pytest -q`. Install the web dependencies with `uv sync`, then start the local service with `SUBQ_API_KEY=... uv run corpus`. Open `http://127.0.0.1:8787` in a browser. For an offline end-to-end UI demo, use `CORPUS_ANALYZER=fixture uv run corpus`.

The shortest launch commands are `./run.sh` for the real Savant-backed app and `./demo.sh` for the offline demo. Both serve `http://127.0.0.1:8787` by default. Set `CORPUS_PORT` when another port is needed.

After setting `SUBQ_API_KEY`, run `uv run corpus-smoke` for the credentialed one-request smoke test against `demo/`.

The `demo/` directory contains a deliberately inconsistent miniature corpus. Point the app at it to demonstrate cross-file findings without scanning the project’s own implementation.

## Savant-generated corpus

To create a larger cross-referenced fixture with realistic documentation drift, run `python scripts/generate_savant_corpus.py`. It reads the Pi-managed key from `~/.config/subq/key` when `SUBQ_API_KEY` is not set, resumes past existing files, and writes 100 Markdown documents to `generated/atlas-knowledge/` by default. The fixture contains 20 handbooks and 80 short team records, with a few intentional operational contradictions for Corpus to surface. Use `--count 8` for a smaller run or `--overwrite` to regenerate existing files.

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

Corpus reads local paths. Use a checked-out repository, exported mail or a synced document folder. Preview runs locally. Analyze sends the included content to Savant using the server's SubQ key. The app has no hosted account or direct cloud connectors. Review the selected source for sensitive data before analysis.

## Cloud connections

The Connections center supports local OAuth setup for GitHub, Google Drive and Gmail, Slack, Microsoft 365, and Dropbox. Register an OAuth application with the provider and set its client ID and secret in the shell before launching Corpus. Use `http://127.0.0.1:8787/oauth/<provider>/callback` as the callback URL, where `<provider>` is `github`, `google`, `slack`, `microsoft`, or `dropbox`. Corpus stores the resulting read-only token locally with owner-only permissions. Direct cloud file ingestion is the next connector step. Until it is enabled, use a checkout or export folder in Mixed folder mode.

Example setup uses the Google account for both Drive and Gmail.

```sh
export CORPUS_GOOGLE_CLIENT_ID="..."
export CORPUS_GOOGLE_CLIENT_SECRET="..."
./run.sh
```

## Settlement audit

[Read the verified comparison](ATLAS_REPORT.md). The local workspace opens **Settlement audit** when the generated folder exists. Select **Report** to compare the saved findings, or **Files** to inspect individual receipts. Reanalyze sends the full folder with the same four-dispute question. The earlier Atlas work graph is a template stress test with broken references and repeated prose.

Run these commands from the repository root after creating the 100 Atlas documents. The build and report steps run locally. The other two each make a Savant request and may incur usage charges.

```sh
uv run python scripts/atlas_trial.py build
uv run python scripts/atlas_trial.py overview
uv run python scripts/atlas_trial.py full
uv run python scripts/settlement_report.py
```

Generated sources and responses remain local under `generated/`. The synthetic ledger data is deterministic. Regenerated Savant prose and responses can vary.

# Corpus implementation plan

## Product goal

Corpus is a browser-based scanner for repositories, email exports, document folders, and other local collections. It assembles the relevant source material into one Savant request and turns the response into a report with evidence that points back to source files.

The product helps a person find contradictions, stale information, incomplete changes, risks, and useful connections that are spread across a collection. Corpus reports what it finds. A person decides what to change.

## Recurring audit model

The long-term product connects to source systems, runs the same audit on a schedule, compares each run with its baseline, and places actionable reports in a work queue.

Each connection has a source type, scope, credentials, schedule, inclusion rules, and retention policy. A run captures a read-only snapshot, creates a fingerprint, sends the selected corpus for analysis, and records findings with their source locations.

Reports should separate new findings from unchanged findings and resolved findings. A person can acknowledge, assign, defer, or resolve a report without changing the source system through Corpus. The report queue should retain the evidence and the run that produced it.

The first release keeps connections local and user-triggered. GitHub App, Google Drive and Gmail OAuth sign-in and bounded previews are implemented. Slack, Microsoft 365 and Dropbox currently support account connection only. A hosted scheduler and notifications remain future work.

## Product boundaries

- Corpus is read-only during scanning and never edits the scanned source.
- The first release runs locally and exposes its interface in a browser.
- File access and Savant credentials stay on the local service.
- Findings must include source paths and quoted or line-ranged evidence where available.
- Browser-rendered paths, evidence, and model text must be escaped before display.
- Every scan records enough metadata to compare a later scan with the previous one.
- The same packing pipeline serves repository, mail, and document inputs.

## User flow

1. Open the local Corpus web app.
2. Choose a source directory and a scan mode.
3. Review the files selected for inclusion and the estimated token count.
4. Start a scan and watch its progress.
5. Review findings grouped by severity and category.
6. Select a finding to see its evidence and affected files.
7. Re-scan after the source changes and review new, resolved, or changed findings.

The recurring flow adds a connection, chooses a scope and schedule, reviews the first baseline report, and works through new reports as later runs arrive.

## Architecture

### Local service

The local service owns filesystem access, file filtering, normalization, token counting, prompt construction, Savant requests, scan persistence, and fingerprint comparison.

### Web client

The browser client provides scan setup, progress, a token counter, a file tree, finding lists, evidence views, and scan-to-scan comparison. It communicates with the local service over an HTTP API.

### Ingestion pipeline

Each source mode produces a common internal document format containing a stable path, source type, text, metadata, and a content hash. The packer applies shared exclusions before mode-specific normalization.

### Analysis result

The model response is parsed into a validated finding format. Each finding has a stable identifier, severity, category, summary, explanation, affected paths, evidence, and confidence. Invalid or uncited model output is surfaced as an analysis error instead of being presented as a confirmed finding.

## Delivery phases

### Phase 0 — documentation and decisions

- Keep this plan and the README aligned with the implementation.
- Record the selected stack and API contract before building the UI.
- Define the finding schema and the file inclusion rules.

### Phase 1 — repository scanning vertical slice

- [x] Scan one local repository directory.
- [x] Exclude dependencies, build outputs, caches, binaries, and secrets by default.
- [x] Exclude symlinks that could point outside the selected corpus.
- [x] Reject a symlink as the selected scan root.
- [x] Produce a deterministic packed corpus and token count.
- [x] Add a server-side adapter for one Savant request.
- [x] Validate findings with file-path citations in the response contract.
- [x] Reject findings without paths or evidence.
- [x] Include automated tests for packing and response parsing.
- [x] Test the Savant adapter against a local OpenAI-compatible mock endpoint.
- [x] Use the system CA bundle for verified HTTPS requests.
- [x] Add a reproducible credentialed smoke-test command.
- [x] Provide an offline fixture analyzer for end-to-end UI demos.
- [x] Include a deliberately inconsistent demo corpus for cross-file findings.
- [x] Document repeatable offline and credentialed demo workflows.
- [x] Add automated CI coverage for the test suite.
- [x] Document the local HTTP API contract.
- [x] Run a live Savant smoke test with the configured Pi/SubQ key source.

### Phase 2 — usable web workspace

- [x] Add a file tree with finding severity markers.
- [x] Add scan progress and clear error states.
- [x] Add an evidence panel in the findings view.
- [x] Show local scan history in the browser.
- [x] Add scan cancellation.
- [x] Add finding filters.
- [x] Persist scan metadata, fingerprints, and findings locally.

### Phase 3 — rescan comparison

- [x] Compare findings between consecutive scans.
- [x] Detect added, removed, and changed source files explicitly.
- [x] Label findings as new, unchanged, resolved, or changed.

### Phase 4 — additional source modes

- [x] Add email export normalization for mbox and eml files.
- [x] Strip quoted reply chains and deduplicate repeated messages.
- [x] Add document-folder handling for markdown and text folders.
- [x] Add PDF text extraction.
- [x] Add DOCX text extraction.
- [x] Add PPTX text extraction.
- [x] Add ODT text extraction.
- [x] Add RTF text extraction.
- [x] Handle generic text-like exports through the shared text path.
- Future binary formats can be added without changing the report pipeline.
- [x] Reuse the same report and comparison views for every mode.

### Phase 5 — recurring audits

- Define a connection model with source type, scope, credentials, schedule, and retention.
- Add scheduled local runs and a durable run history.
- Add report states for new, acknowledged, assigned, deferred, resolved, and reopened findings.
- Extend OAuth connectors to Slack, Microsoft 365 and Dropbox source previews.
- Add notifications and a hosted scheduler only after local recurring audits are reliable.

## Initial technical choices

- The local HTTP service runs in Rust (`axum` + `tokio`) and embeds `src/corpus/workspace.html` directly without a Python server or frontend build step.
- The first client will use served HTML, CSS, and browser JavaScript without a frontend build step. This keeps the demo easy to run while the interaction model is still being tested.
- SQLite will store scan metadata, fingerprints, and findings in the local application data directory.
- The Savant adapter uses `https://api.subq.ai/v1/chat/completions` with `SUBQ_API_KEY` and defaults to `subq-savant-1.4`.
- The Savant integration must be isolated behind an adapter so request and response details can change without rewriting the scanner.
- Token estimates use a transparent four-characters-per-token approximation. They are planning estimates, not billing counts.
- The browser submits a local path to the local service. The first release does not upload corpus contents to a hosted frontend.
- Scan artifacts should be stored in a local application data directory and kept separate from the scanned corpus.

## Acceptance criteria for the first demo

- A user can start the app and open it in a browser.
- A user can select a repository directory and see which files will be included.
- The app shows a token estimate before sending a request.
- One Savant request analyzes the complete selected corpus.
- Findings appear with source paths and evidence.
- The file tree highlights affected files.
- A second scan shows what changed since the first scan.
- The scanner never writes to the selected source directory.

## Explicit non-goals for the first demo

- Native desktop packaging
- Automatic code or document edits
- Multi-user accounts
- Hosted corpus storage
- Background crawling of remote services
- Agent-style file traversal or summary chaining

## Decisions still to record

- [x] Local service language and web framework
- [x] Savant API endpoint and authentication details
- [x] Token estimate method and its known limitations
- [x] Exact default file exclusion rules
- [x] Storage format for scan results and fingerprints
- [x] Supported browser file-selection strategy

## Workspace revision

Use the full viewport for a charcoal workspace with cool teal actions, a source explorer and a findings pane. Keep local preview separate from sending content to Savant. Show the available local input modes and explain account access before analysis.

## Atlas review workspace

Generate 20 Atlas handbooks and 80 team records with Savant. Check for truncation, uniqueness and conflicting operational commitments. Let users preview Atlas locally, search and read the source files, review a saved report, filter cited findings and export results. Verify desktop and mobile layouts and run a live Atlas scan.

## Long-context benchmark

Keep the original 815-file trial intact. Build a separate Atlas operations dataset from the complete Savant handbooks and team records plus deterministic linked workload measurements. Place commitments, customer mappings and observations in different files. Compare one full Savant request against a compact overview per file using the same audit question. Record provider usage when supplied, check evidence against the source and report the scope and limits of this comparison. Show the saved full report, severity counts, context provenance and direct source links in the workspace.

## Navigation polish

Keep Corpus as the product identity. Group sources and their saved reports separately, use flat navigation rows, remove evidence edge stripes and inset both select chevrons. Keep the analysis destination visible before sending data.

## Account sources

Add browser-bound OAuth sign-in, setup instructions, local disconnect and expiry status. Preview selected GitHub repositories, Gmail searches and Google Drive folders directly. Keep the preview in memory for analysis, require an explicit Analyze action and reuse report history. Verify provider flows using simulated responses when developer credentials are absent. Slack, Microsoft and Dropbox initially support account connection only.

## December 15 audit

Check that mixed inputs respect exclusions and have accurate counts, that local analysis matches the reviewed fingerprint, and that GitHub authorization uses GitHub App permissions. Preserve unreadable credential stores on failure. Verify the saved trial and browser workflows without spending additional provider credits.

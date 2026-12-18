# Corpus engineering audit and backlog

16 December 2026 · Baseline `41141cd` · [Earlier Atlas verification](AUDIT.md) · [Product plan](PLAN.md)

**Start with source identity and scan integrity.** Combined scans can give different files the same citation path. A failed source switch can leave the previous input active. Missing coverage can look like a resolved finding. Fix those before automating repeat scans.

This review treats the Rust launcher and shared browser workspace as the primary product, and Python as a supported toolchain for fixtures and reports. It covers packing, analysis, jobs, projects, persistence, providers, the workspace, scripts, CI and documentation. It does not certify a deployment. No live Savant requests, real account connections, browser interaction tests or production-scale load tests were run.

## What I verified

| Check | Result |
|---|---|
| `cargo test --locked --offline` | 7 integration tests passed. No unit or doc tests ran. |
| `cargo fmt --all -- --check` | Differences in analysis, cloud, oauth, packer, server, storage and rust_suite. |
| `cargo clippy --all-targets --locked --offline -- -D warnings` | Failed with 9 library diagnostics. Further targets may report more. |
| `uv lock --check --offline` | Passed. |
| `.venv/bin/python -m pytest -q` | 40 passed with the analyzer unset, one Starlette TestClient deprecation warning. With CORPUS_ANALYZER=fixture, 39 passed and one mock adapter test failed. |
| Workspace inline script through `node --check` | Parsed successfully. This checks syntax only. |

### Completed in this implementation pass

The checked items below are implemented in the working tree and covered by the Rust or Python gates where applicable. The remaining unchecked items are still backlog work.

`A1`, `A2`, `A3`, `A4`, `A5`, `A7`, `B1`, `B4`, `B8`, `C1`, `C3`, `D1`, `F1`, `F2`, `F3`, and `F4`.

### Reproduced against the Rust service

I used loopback, fixture analysis, a temporary home and a separate SQLite database. These recipes double as acceptance tests. Payload sizes use Python's default JSON serialization after decoding the response.

| Test | Observed | Required outcome |
|---|---|---|
| Create a project with three docs folders labeled `x`, `x`, `x-2`. Put different 100,000-character `note.txt` files in them. Preview All and analyze its snapshot. | Two files were named `docs-x-2/note.txt`. Three documents produced **two** added paths. | Three distinct paths in preview, citations and comparison. |
| Serialize that preview with and without the prompt string. | 601,503 bytes versus 301,188 with the prompt blank. | Deliver the text once, with no change to the provider input. |
| Save a project scan and a demo scan, then scan a third source 40 times. Fetch `GET /api/recent`. | **One** of three distinct sources returned. | All three, most recent first. |
| Send an empty folder to `POST /api/analyze` in repo mode. | Saved a scan with zero documents. | Reject before provider submission or persistence. |

## Delivery order

Each checkbox is an independent outcome. P0 protects the integrity of the next scan, P1 improves reliability for routine use, P2 improves maintainability or adds capability. Sizes are relative scope estimates. S is a localized change, M spans components, L changes data or workflow contracts. Items beyond the experiments above are code review findings or proposed improvements. Regression cases describe what to verify after implementation.

| Milestone | Work | Exit condition |
|---|---|---|
| 1 · Trust the selected input | A1–A7 and F1 | Every submitted file belongs to the visible selection, has a unique identity and is eligible for analysis. Rust tests run in CI. |
| 2 · Trust the report | B1–B8, C1–C8 | Evidence is traceable, history reopens consistently, incomplete scans cannot silently close issues. |
| 3 · Handle large inputs | D1–D9, E1–E7 | Coverage, resource limits and cancellation are visible and tested across providers and local inputs. |
| 4 · Make repeat use dependable | Remaining F tasks and G1–G8 | Browser flows, developer setup and demo are reproducible. Recurring scans remain opt-in. |

## A · Source identity and submission

- [x] **A1 · P0 · M** Reserve every final prefix in `src/packer.rs::combine_packs`, including generated suffixes. Add the three-folder case above and a case where punctuation normalizes to the same label. Reject duplicate final paths before constructing the prompt.
- [x] **A2 · P0 · S** Reject duplicate source IDs and the reserved ID `all` in `src/storage.rs::normalize_sources`. Project create and update must each return a useful 400 without changing saved sources.
- [x] **A3 · P0 · M** Make source switches atomic in `workspace.html::openProject` and `preview`. They change navigation before fetching and unlock the previous pack on failure. Load A, fail to load B, then verify the title, project actions, Ask and Run all refer to A or are cleared together.
- [x] **A4 · P0 · M** Record provider dependencies on combined snapshots in `src/server.rs::project_preview`. Disconnect currently tests only the top-level mode, and `provider_for_mode("all")` returns None. Invalidate affected previews on disconnect or account replacement. Test mixed local/cloud snapshots and an unrelated local project.
- [x] **A5 · P0 · S** Centralize the empty-pack check in `src/server.rs` for Analyze, Start and Ask. Keep preview available with an explanation. Assert no outbound request, background job or scan row for empty and fully ignored inputs.
- [ ] **A6 · P0 · M** Isolate fixture scans in the `--demo` launcher mode. Record analyzer kind on every scan, respect explicit database selection and separate fixture baselines even in a shared database. Treat old rows with unknown provenance explicitly.
- [x] **A7 · P0 · M** Add a common request budget check in `src/analysis.rs` for audit and Ask. Include instructions, history and output allowance. Show estimated versus measured counts and block known over-limit submissions. Exercise just-under and just-over cases. The [earlier audit](AUDIT.md) recorded 966,771 estimated versus 1,800,232 actual for one input, so avoid promising an exact fit.

## B · Evidence and comparisons

- [x] **B1 · P1 · S** Replace scalar coercion in `analysis.rs::parse_findings` with validated fields. Reject blank summaries, whitespace-only evidence, invalid severity or confidence and objects in string fields. Keep existing valid responses readable.
- [ ] **B2 · P1 · M** Give each excerpt a path and location. Verify it against the packed text, preserve line endings consistently and mark unmatched claims as unverified. Test a real quote assigned to the wrong file and an invented line.
- [ ] **B3 · P1 · M** Apply the same evidence checks to `parse_ask_answer`. Unsupported paths can disappear while arbitrary citation strings remain. Show plain-text fallback answers as uncited and never infer a verified path from a substring.
- [x] **B4 · P1 · M** Replace positional fallback IDs and detect duplicate IDs before `storage.rs::compare_findings` builds maps. Reordering unchanged findings must leave the comparison unchanged. Two issues in one file must remain distinct.
- [ ] **B5 · P1 · L** Save a coverage manifest with each scan, including selected sources, skipped inputs and failed downloads. Compare only compatible coverage. A temporarily missing source must yield “not evaluated” for its previous findings. Depends on E1.
- [ ] **B6 · P1 · M** Store the model, analysis scope, prompt version and packer version alongside the input fingerprint. In `server.rs::audit_pack`, make the settlement-specific focus visible before submission. Warn when two reports used different scopes.
- [ ] **B7 · P1 · M** Give combined documents a stable source ID and relative path independent of editable labels. Rename and reorder two sources and confirm zero file changes. Preserve a mapping to historical display names. Builds on A1–A2.
- [x] **B8 · P2 · S** Keep failed Ask turns out of subsequent model history. `workspace.html::askCorpus` currently appends error text as an assistant message. Simulate a failure and retry, then inspect the mock request for only successful prior exchanges.

## C · History and storage

- [x] **C1 · P1 · S** Select the latest row per root and mode in SQL before applying the result limit in `storage.rs::recent_scans`. Add the 40-rescan test above and two modes for one root.
- [ ] **C2 · P1 · M** Store or derive summary counts without deserializing document bodies. Replace the per-project `latest_for_root` calls in `list_projects` with a grouped query. Add an index for root, mode and scan ID. Check query plans and measure home load with 100 projects.
- [x] **C3 · P1 · M** Surface malformed persisted JSON in `row_to_record` and project loading. Preserve damaged rows and identify the affected record. A broken findings array must never appear as a clean report.
- [ ] **C4 · P1 · M** Choose the previous scan and insert the new one in one transaction, or persist an explicit baseline ID. Two overlapping jobs currently read the predecessor before analysis. Complete them in reverse order and compare the immediate result with the reopened report.
- [ ] **C5 · P1 · L** Open a saved scan by durable ID with its original documents. `history_root` repacks local folders or resolves expiring snapshots, and `showReport` requires the current fingerprint. Test after local edits, folder removal and cloud preview expiry. Label historical content clearly.
- [ ] **C6 · P1 · M** Make Recent open the selected scan ID in `renderHomeRecent` instead of reopening setup or repreviewing current contents. Preserve a separate rescan action. Depends on C5.
- [ ] **C7 · P1 · M** Define project deletion behavior in `delete_project` and the workspace. Confirm the project name and retained scan count, allow cancellation and keep retained reports accessible. Test that a removed project cannot leave a broken Recent action.
- [ ] **C8 · P1 · L** Add scan retention controls and a storage usage view. Show what text is retained, allow individual deletion and preview bulk removal. Verify unrelated projects survive and document how comparisons handle a removed predecessor.

## D · Packing, memory and jobs

- [x] **D1 · P1 · S** Return a dedicated preview response without `PackResult.prompt` from local, project and cloud routes. Repeat the size measurement above and compare the mock provider body byte for byte.
- [ ] **D2 · P1 · M** Prune ignored directories before descending in both walks in `packer.rs`. Mixed mode walks twice and mail-only mode reads unrelated files before checking the suffix. Classify entries once. Test that a large ignored subtree is never visited and unrelated files are never opened as mail.
- [ ] **D3 · P1 · M** Set configurable limits for individual files, extracted text and total packed bytes. Check limits while reading Office archives and mail. Surface the exact skipped file and reason. Test boundary sizes and partial extraction.
- [ ] **D4 · P1 · M** Move synchronous packing and SQLite work off async request workers in `server.rs`. Bound concurrent work across previews, Ask and both analysis routes. Test that status and cancellation stay responsive during slow packing.
- [ ] **D5 · P1 · M** Reduce repeated packing. A local preview, history lookup, start check and queued worker can each read the same tree. Resolve history from stored identity and preserve the final fingerprint check. Instrument directory reads and test an edit during queueing.
- [ ] **D6 · P1 · M** Bound queued and completed jobs in `jobs.rs`. Define expiry, a clear queue-full response and a way to recover saved results after expiry. Stress with many short jobs and confirm active jobs survive cleanup.
- [ ] **D7 · P1 · M** Make cancellation and saving mutually consistent. The worker checks cancellation before save and the manager checks again after save. Add a committing state or equivalent synchronization. Test cancellation before dispatch, during the provider call and during save. Explain when provider usage may still occur.
- [ ] **D8 · P1 · M** Put byte and time limits on the snapshot cache in `server.rs`. Expired entries are currently removed on lookup or capacity eviction. Share immutable packs instead of cloning large strings under the mutex. Test expiry without a follow-up lookup.
- [ ] **D9 · P2 · M** Add a repeatable performance harness for small demo, many files and large mixed projects. Record peak memory, time to preview, response bytes, status latency and database growth over ten rescans. Keep measured baselines with the test setup.

## E · Providers, coverage and local data

- [ ] **E1 · P1 · M** Return structured coverage per source from `cloud.rs` and `packer.rs`. Distinguish unsupported types, exclusions, traversal errors, empty extraction, provider failure, pagination and budget stops. Show a searchable list in preview and saved reports. Test partial GitHub, Drive and Gmail responses.
- [ ] **E2 · P1 · M** Make GitHub selection limits visible in the picker. Rust currently takes up to 40 repositories, 150 files per repository in aggregate mode or 400 for a single repository, with a shared 14,000,000-byte budget and 512,000-byte file cutoff. Test each boundary and show omitted counts where known.
- [ ] **E3 · P1 · M** Handle Google continuation tokens in `cloud.rs::snapshot`. Allow bounded continuation or explicit acceptance of a partial page. A 51-item mock must visibly distinguish the first 50 from a complete scan.
- [ ] **E4 · P1 · M** Namespace cloud history by provider account as well as selection. The current root is derived from mode and selection alone. Run identical Gmail queries under two mock accounts and verify independent histories and comparisons.
- [ ] **E5 · P1 · M** Provide per-project exclusions and preview deselection. Apply them consistently to local files, exported documents and provider inputs. Show the updated fingerprint and verify excluded sample text is absent from the mock request and saved scan.
- [ ] **E6 · P1 · M** Add an explicit local data policy. Keep loopback as the normal launch mode, explain storage locations and offer OS credential storage or session-only connections. Test migration, failed writes and disconnect using disposable stores. Keep existing saved tokens intact if migration fails.
- [ ] **E7 · P2 · M** Share provider request handling between audit and Ask in `analysis.rs`. Limit response sizes, surface actionable timeout and rate-limit messages, and preserve usage on invalid output. Test interrupted requests without silently resubmitting chargeable work.

## F · Test coverage and maintenance

- [x] **F1 · P0 · S** Add a locked Rust test job to `.github/workflows/test.yml`, which currently runs Python only. Keep the Python job and use the lockfile in CI. Confirm both run on pushes and pull requests.
- [x] **F2 · P1 · S** Make a formatting-only change for the seven files above. Require `cargo fmt --all -- --check` in CI once clean.
- [x] **F3 · P1 · M** Resolve the nine strict Clippy diagnostics. Start with the ten-argument GitHub helper and two complex state types. Then address option handling, nested conditions, ceiling division, checked unwrap and sorting. Run all targets again before enforcing the check.
- [x] **F4 · P1 · S** Isolate analyzer configuration in `tests/test_packer.py::test_savant_adapter_sends_chat_request_and_validates_response`. Clear inherited fixture mode and set the expected model locally. Run with the variable both set and unset. Ensure the mock receives exactly one request.
- [ ] **F5 · P1 · M** Add browser integration tests against a disposable fixture server. Exercise project creation, preview, Ask, scan, cancellation, finding navigation, history and a failed switch. Fail on uncaught exceptions and unexpected network requests.
- [ ] **F6 · P1 · M** Define the Python service support boundary. It serves the shared workspace but lacks Rust's `/api/ask` route. Gate unavailable controls by service capability or implement parity. Test each visible action against each supported backend.
- [ ] **F7 · P2 · M** Add golden extraction tests for numeric PPTX slide order, multipart mail, encoded headers, quoted replies, non-ASCII text and corrupt documents. `extract_pptx` sorts filenames lexically. Confirm slide 2 precedes slide 10.
- [ ] **F8 · P2 · S** Replace report-critical Python assertions in `scripts/settlement_report.py` with explicit errors. Test mismatched fingerprints and inconsistent receipt totals under normal Python and `python -O`. Neither run should overwrite a valid report.
- [ ] **F9 · P2 · S** Resolve the Python TestClient deprecation warning in the locked dev environment. Verify both the CI Python version and the local interpreter still pass all tests.

## G · Workspace, documentation and next features

- [ ] **G1 · P1 · S** Document Ask, synchronous analysis, fingerprint conflicts, cancellation timing, snapshot expiry and error responses in [API.md](API.md). Include a fixture example covering preview through report retrieval.
- [ ] **G2 · P1 · S** Align [README.md](README.md) and [DEMO.md](DEMO.md) with the Rust launcher. Use an explicit binary for clean Cargo installs, separate Python prerequisites, describe Home on startup and correct the old 100-file and four-snapshot claims. The Rust cache currently holds eight entries for up to 30 minutes.
- [ ] **G3 · P1 · M** Replace the endless one-second polling loop in `workspace.html` with recoverable job tracking. Preserve the job ID across refresh, back off on transient errors and offer a status retry without starting a new scan.
- [ ] **G4 · P2 · M** Extract shared preview rendering from `openProject` and `preview`. Keep one implementation of file counts, token labels, context meter, history and reset behavior. Compare project and direct previews of the same folder.
- [ ] **G5 · P2 · M** Test keyboard-only navigation, dialog focus return, status announcements, long paths and narrow screens. Complete the demo at 360 px width and 200% zoom with all scan, cancel and evidence actions reachable.
- [ ] **G6 · P2 · M** Make the settlement demo reproducible from a fresh checkout without paid calls. Provide a tiny deterministic example and expected output, clearly distinguish synthetic fixtures from measured runs and keep the full generation process optional.
- [ ] **G7 · P2 · S** Reconcile [PLAN.md](PLAN.md) and the README checklist with shipped functionality. Move contest logistics to a historical section. Keep manual rescans and planned scheduling clearly differentiated.
- [ ] **G8 · P2 · L** After A6–A7, B5–B6, C4–C8 and D6–D7, pilot opt-in scheduled scans. Start with local folders, skip unchanged inputs, set usage limits, record skipped runs and provide pause controls. Test restart and overlapping schedules with a fake clock.

## Suggested first pull requests

1. Add the locked Rust CI job and isolate the Python adapter test (F1, F4).
2. Cover source collisions and empty submissions with failing tests, then fix them (A1, A2, A5).
3. Add the failed-switch browser case and combined snapshot invalidation tests (A3, A4, F5).
4. Isolate fixture history and enforce request budgets (A6, A7).
5. Land the remaining small, measured wins independently (C1, D1). Keep formatting changes separate from functional reviews.

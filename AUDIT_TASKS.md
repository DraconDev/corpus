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
| `.venv/bin/python -m pytest -q` | PYRESULT |
| Workspace inline script through `node --check` | Parsed successfully. This checks syntax only. |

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

- [ ] **A1 · P0 · M** Reserve every final prefix in `src/packer.rs::combine_packs`, including generated suffixes. Add the three-folder case above and a case where punctuation normalizes to the same label. Reject duplicate final paths before constructing the prompt.
- [ ] **A2 · P0 · S** Reject duplicate source IDs and the reserved ID `all` in `src/storage.rs::normalize_sources`. Project create and update must each return a useful 400 without changing saved sources.
- [ ] **A3 · P0 · M** Make source switches atomic in `workspace.html::openProject` and `preview`. They change navigation before fetching and unlock the previous pack on failure. Load A, fail to load B, then verify the title, project actions, Ask and Run all refer to A or are cleared together.
- [ ] **A4 · P0 · M** Record provider dependencies on combined snapshots in `src/server.rs::project_preview`. Disconnect currently tests only the top-level mode, and `provider_for_mode("all")` returns None. Invalidate affected previews on disconnect or account replacement. Test mixed local/cloud snapshots and an unrelated local project.
- [ ] **A5 · P0 · S** Centralize the empty-pack check in `src/server.rs` for Analyze, Start and Ask. Keep preview available with an explanation. Assert no outbound request, background job or scan row for empty and fully ignored inputs.
- [ ] **A6 · P0 · M** Isolate fixture scans in `demo.sh` and the launcher. Record analyzer kind on every scan, respect explicit database selection and separate fixture baselines even in a shared database. Treat old rows with unknown provenance explicitly.
- [ ] **A7 · P0 · M** Add a common request budget check in `src/analysis.rs` for audit and Ask. Include instructions, history and output allowance. Show estimated versus measured counts and block known over-limit submissions. Exercise just-under and just-over cases. The [earlier audit](AUDIT.md) recorded 966,771 estimated versus 1,800,232 actual for one input, so avoid promising an exact fit.

## B · Evidence and comparisons

- [ ] **B1 · P1 · S** Replace scalar coercion in `analysis.rs::parse_findings` with validated fields. Reject blank summaries, whitespace-only evidence, invalid severity or confidence and objects in string fields. Keep existing valid responses readable.
- [ ] **B2 · P1 · M** Give each excerpt a path and location. Verify it against the packed text, preserve line endings consistently and mark unmatched claims as unverified. Test a real quote assigned to the wrong file and an invented line.
- [ ] **B3 · P1 · M** Apply the same evidence checks to `parse_ask_answer`. Unsupported paths can disappear while arbitrary citation strings remain. Show plain-text fallback answers as uncited and never infer a verified path from a substring.
- [ ] **B4 · P1 · M** Replace positional fallback IDs and detect duplicate IDs before `storage.rs::compare_findings` builds maps. Reordering unchanged findings must leave the comparison unchanged. Two issues in one file must remain distinct.
- [ ] **B5 · P1 · L** Save a coverage manifest with each scan, including selected sources, skipped inputs and failed downloads. Compare only compatible coverage. A temporarily missing source must yield “not evaluated” for its previous findings. Depends on E1.
- [ ] **B6 · P1 · M** Store the model, analysis scope, prompt version and packer version alongside the input fingerprint. In `server.rs::audit_pack`, make the settlement-specific focus visible before submission. Warn when two reports used different scopes.
- [ ] **B7 · P1 · M** Give combined documents a stable source ID and relative path independent of editable labels. Rename and reorder two sources and confirm zero file changes. Preserve a mapping to historical display names. Builds on A1–A2.
- [ ] **B8 · P2 · S** Keep failed Ask turns out of subsequent model history. `workspace.html::askCorpus` currently appends error text as an assistant message. Simulate a failure and retry, then inspect the mock request for only successful prior exchanges.

## C · History and storage

- [ ] **C1 · P1 · S** Select the latest row per root and mode in SQL before applying the result limit in `storage.rs::recent_scans`. Add the 40-rescan test above and two modes for one root.
- [ ] **C2 · P1 · M** Store or derive summary counts without deserializing document bodies. Replace the per-project `latest_for_root` calls in `list_projects` with a grouped query. Add an index for root, mode and scan ID. Check query plans and measure home load with 100 projects.
- [ ] **C3 · P1 · M** Surface malformed persisted JSON in `row_to_record` and project loading. Preserve damaged rows and identify the affected record. A broken findings array must never appear as a clean report.
- [ ] **C4 · P1 · M** Choose the previous scan and insert the new one in one transaction, or persist an explicit baseline ID. Two overlapping jobs currently read the predecessor before analysis. Complete them in reverse order and compare the immediate result with the reopened report.
- [ ] **C5 · P1 · L** Open a saved scan by durable ID with its original documents. `history_root` repacks local folders or resolves expiring snapshots, and `showReport` requires the current fingerprint. Test after local edits, folder removal and cloud preview expiry. Label historical content clearly.
- [ ] **C6 · P1 · M** Make Recent open the selected scan ID in `renderHomeRecent` instead of reopening setup or repreviewing current contents. Preserve a separate rescan action. Depends on C5.
- [ ] **C7 · P1 · M** Define project deletion behavior in `delete_project` and the workspace. Confirm the project name and retained scan count, allow cancellation and keep retained reports accessible. Test that a removed project cannot leave a broken Recent action.
- [ ] **C8 · P1 · L** Add scan retention controls and a storage usage view. Show what text is retained, allow individual deletion and preview bulk removal. Verify unrelated projects survive and document how comparisons handle a removed predecessor.

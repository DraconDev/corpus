# Local HTTP API

The service binds to localhost by default and serves the browser client from `/`.

## `POST /api/preview`

Request body

```json
{"path":"/path/to/corpus","mode":"repo"}
```

`mode` accepts `repo`, `mail`, `docs`, or `mixed`. Mixed mode combines supported document and text files with `.eml` and `.mbox` mail from the same folder.

The response lists included documents, ignored paths, the estimated token count, and the corpus fingerprint. Previewing never calls Savant and never writes to the selected source.

## `POST /api/plan` (Rust)

Send `{"prompt":"Create project Release and scan it for drift"}` with up to 2,000 characters. Returns a proposal with `action` (`ask`, `create`, `scan`, `create_scan`, or `clarify`), `name`, `sources`, `focus` and `question`. Only the prompt and planning instructions go to Savant. No source is read or project saved by this endpoint. For `ask`, the browser uses the original question with the selected target only. A response trying to change the question or target is rejected. For actions, empty sources refer to the selected target, or to the named existing project for a scan. The client resolves these locally and requests review before applying the plan.

## `POST /api/analyze/start`

Starts a background analysis job and returns its `job_id`. Rust accepts an optional `focus` of up to 500 characters on this endpoint and `POST /api/analyze`. A custom focus overrides the default settlement scope and is saved as `usage.audit_focus`. When the scope changes, `comparison.scope_changed` is true and finding comparisons are omitted from the UI.

The job packs the selected corpus, sends one request through the Savant adapter, validates cited findings, persists the scan, and computes comparison data against the prior scan for the same path and mode.

## `GET /api/analyze/{job_id}`

Returns `queued`, `running`, `completed`, `failed`, or `cancelled`. Completed jobs include findings and file and finding comparisons.

## `POST /api/analyze/{job_id}/cancel`

Requests cancellation. Queued jobs stop before analysis. Running jobs are marked cancelled when the worker returns and their results are not persisted.

## `GET /api/recent`

Returns the latest saved scan summary per scanned source and mode for the workspace home view.

## Projects and combined scans

`GET /api/projects`, `POST /api/projects`, `PUT /api/projects/{project_id}`, and `DELETE /api/projects/{project_id}` manage named projects containing local (`repo`, `docs`, `mail`, `mixed`) and connected (`github`, `drive`, `gmail`) sources.

`POST /api/projects/{project_id}/preview` packs either a single `source_id` or `source_id: "all"` (combining all attached sources into a single corpus with `mode: "all"` and `root: "project://{project_id}"`).

`GET /api/github/repos` lists accessible repositories for the connected GitHub account. `GET /api/drive/folders` lists recent folders for the connected Google Drive account. `GET /api/fs/browse` lists non-hidden subdirectories for local folder selection.

## `POST /api/history`

Returns persisted scan summaries for a path and mode.

## Errors

- `400` means the request path or scan mode is invalid.
- `404` means the job ID does not exist.
- `502` means the Savant request or response failed.

The service stores scan data under the configured `CORPUS_DB` path or under the user’s local application data directory. It does not write into the selected corpus.

## `POST /api/report`

Send the preview path, mode and a numeric `scan_id` from history. Returns the saved findings and comparisons for that source. A missing or unrelated scan returns 404. The browser only offers reports matching the current preview fingerprint.

Saved reports include `document_count`, a character-based `token_estimate`, and optional `usage.prompt_tokens` from the provider. The settlement review shows `overview` when a matching summary run is available. The generated Atlas operations folder uses the four disputed settlements as its audit scope.

## OAuth connections

`GET /api/connections` returns provider configuration and connection status without exposing tokens. `POST /api/connections/{provider}/start` returns a provider authorization URL after creating a short-lived state value. The callback is `/oauth/{provider}/callback`. Provider client credentials are read from environment variables and tokens are stored in the local Corpus application-data directory.

The workspace sends `X-Corpus: workspace` for sign-in, disconnect and cloud preview. Complete the callback in the same browser within ten minutes. `POST /api/connections/{provider}/disconnect` forgets local access. `POST /api/cloud/preview` takes a mode of github, gmail or drive and a path containing the repository slug (or `*` for all accessible GitHub repositories within Savant’s 4M context budget), search query or folder ID. Use its returned snapshot ID as path with the same mode for analysis, history and report requests.

Both analysis endpoints accept an optional `fingerprint` from preview. The browser supplies it automatically. A changed source returns HTTP 409 before submission, or fails the background job if it changes while queued. API callers omitting it analyze the current contents.

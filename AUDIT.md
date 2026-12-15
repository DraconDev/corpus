# Corpus audit · 15 December 2026

## Verified locally

All three Atlas folders match the fingerprints of their saved scans. The counts for scans 6 and 7 use the character estimate. Scan 8 includes provider usage.

| Dataset | Files | Saved scan | Findings | Input tokens |
|---|---:|---:|---:|---:|
| Knowledge | 100 | 6 | 12 | 47,155 estimated |
| Template stress test | 815 | 7 | 11 | 1,064,462 estimated |
| Settlement audit | 390 | 8 | 4 | 1,800,232 measured |

All 12 cited evidence lines in scan 8 occur in the cited source files. The paired aggregate input used 63,822 tokens and reported no breaches. The [settlement report](ATLAS_REPORT.md) explains why the omitted rows matter. This comparison tests one lossy aggregation method. The template stress test contains repeated prose and broken links. Use scan 8 for demonstrations.

## Corrections

- Web analysis checks the preview fingerprint before sending data, including after a wait in the job queue.
- Mixed input no longer classifies included files as ignored. Mail respects the same excluded directory rules as documents.
- GitHub sign-in uses GitHub App permissions without requesting a write-capable repository scope.
- An unreadable connection store produces an error and remains intact.

## Remaining limits, in priority order

1. Keep this single-user service on loopback. Local paths are accessible to the service, SQLite contains document text and reports, and OAuth tokens are stored unencrypted. Name-based exclusions cannot guarantee removal of secrets.
2. No live provider account is configured. GitHub, Gmail and Drive use mocked tests. GitHub covers up to 100 eligible text files, Gmail up to 50 messages, Drive supported text and Docs among the first 50 children. These are partial views. Slack, Microsoft and Dropbox only support account connection.
3. The estimate for scan 8 was 966,771 versus 1,800,232 actual input tokens. Keep preview estimates distinct from provider usage. The analyzer checks paths and requires evidence, but does not generally verify quote accuracy.
4. Offline fixture runs share the default database with live runs unless CORPUS_DB is overridden. Use a separate database for demos. Saved reports for older source versions are not selectable in the browser. Recurring scans are still manual.
5. Completed jobs are retained in memory. Cancellation does not abort an already submitted provider request. Bound retention before long-running deployments.

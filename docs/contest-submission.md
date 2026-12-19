# Contest submission notes

This file is submission logistics, not the product README. See [../README.md](../README.md) for what Corpus is.

Deadline: **Friday, 18 December 2026, 11:59 p.m. PT** (= 19 Dec 07:59 UTC).
Entry counts only with **both** an X post **and** the entry form.

**Status: post is live.** <https://x.com/dracon_uk/status/2090985774829170743>

**Entry form is pre-filled** at <https://subq.ai/contextmax> with project name, description, repo link and the post link. Still needs the personal fields (first/last name, email, country), the 18+/rules checkbox and Submit — those are the entrant's own attestations.

- Repo: <https://github.com/DraconDev/corpus> (public, MIT)
- Category: **Best Document Intelligence**
- Form: <https://subq.ai/contextmax>
- Ready-to-post images: `~/Pictures/corpus-post/01-report-live-5-findings.png`, `02-findings-list.png`

## The message

Chosen and counting 256 (X counts the link as 23). The first line names the real difference: the 200K window could only hold part of the corpus, which is the point rather than a flaw in the test.

```
gave savant all 2,327 records (2.63M tokens), then gave the same corpus to a 200K window

full: found the contradiction, quoted both sides
200K: "no record designates eu-west-1 as a write promotion target"

github.com/DraconDev/corpus #BuiltWithSavant #contest
```

Reply (248 counted) — pre-empts "just give it a search tool":

```
being straight about the second half: the 200K lane had no search tool, so i gave it one

failover: first query found the runbook and cited it. works

events-per-request: five queries, never surfaced the 12,000 line — it reuses the baseline's words
```

Also in [post.txt](post.txt). Traceable to `evidence/context-compare.json` and `evidence/lookup-experiment.json`.

## Entry form fields

| Field | Answer |
|---|---|
| Full name | (yours) |
| Email | (yours) |
| X handle | @dracon_uk |
| Country of residence | (yours) |
| X post link | paste after posting |
| Repo link | https://github.com/DraconDev/corpus |
| Team members | none |
| 18+ and rules | confirm |

## Evidence the judges can check without running anything

- README "How we used Savant": one `POST /v1/chat/completions`, `subq-savant-1.4`, whole corpus in one user message, `reasoning_effort: low`.
- Measured numbers in the README table: 1,800,232 tokens → 4/4 findings vs 63,822 → 0/4; full vs BM25 1.00 vs 0.00 recall; 4M condition → 10/10, 0 false positives; demo corpus → 2,630,121 billed tokens, 5 findings in 48s.
- `CONTEXT_LIMIT_REPORT.md` also records a live-call budget overrun, disclosed rather than hidden.
- `demo/atlas-work-graph/` is committed, so a judge can reproduce the scan offline with no key.

## Final state

- Repo public, MIT, description and topics set; `main` pushed.
- `cargo test --locked --offline`: 10 passed, 1 ignored. `uv run pytest -q`: 48 passed. `cargo clippy -D warnings`, `cargo fmt --check`: clean.
- GitHub Actions is disabled on the repo (account billing), so the workflow file exists but does not run; all checks above were run locally.
- The last scan (Report #9) is live Savant output, not the offline fixture.

## Remaining manual steps

1. Post on X with one of the images or the 30s recording.
2. Fill the entry form with the post URL and the repo URL.
3. Keep the repo public until winners are announced.

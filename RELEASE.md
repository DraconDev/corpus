# Contest submission package

Deadline: **Friday, 18 December 2026, 11:59 p.m. PT** (= 19 Dec 07:59 UTC).
Entry counts only with **both** an X post **and** the entry form.

- Repo: <https://github.com/DraconDev/corpus>
- Category: **Best Document Intelligence** (Grand Prize is the other applicable one)
- Form: <https://subq.ai/contextmax>

## X post

> Pointed @subquadratic Savant at a 3,049,919-token operations corpus — 2,327 records, one request, no chunking, no RAG.
>
> It found the contradictions nobody had joined up: a 60-day retention promise against a 30-day policy, a failover runbook promoting eu-west-1 for writes while the baseline keeps it a read replica, an SDK example allowing 12,000 events per request against a 10,000 limit.
>
> Every finding cites the exact line on both sides, so you check the claim instead of trusting it.
>
> `cargo run --bin corpus-launcher -- --demo` — the corpus is in the repo, the demo needs no API key.
>
> Repo: github.com/DraconDev/corpus
>
> #BuiltWithSavant #contest

Attach a screen recording of: project header (3,049,919 tokens, 76.2% of 4M) → **Run audit** → the three findings → click a citation chip and show the source line.

## Entry form fields

| Field | Answer |
|---|---|
| Full name | (yours) |
| Email | (yours) |
| X handle | @DraconDev |
| Country of residence | (yours) |
| X post link | the post above |
| Repo link | https://github.com/DraconDev/corpus |
| Team members | none |
| 18+ and rules | confirm |

## What the judges are told

- **Use of long context.** One request carries the entire 3,049,919-token corpus; `0 ignored`, nothing chunked or summarised. The repo also ships two measurement studies, including the one that records a live-call budget overrun rather than hiding it.
- **Technical execution.** Rust packer + server, local SQLite rescan diffs, citation validation that rejects invented paths and quotes, 9 Rust tests, 48 Python tests, clippy clean.
- **Usefulness.** The output is a review queue of contradictions with evidence, not a summary: each finding names the two records that disagree.
- **Originality.** The product is the audit, not the chat: repeated runs diff against a baseline so new drift surfaces.

## Remaining manual steps

1. Record a short screen capture (the repo has no committed video; screenshots are intentionally not tracked).
2. Post the text above on X with the video.
3. Fill the entry form with the post URL and repo URL.
4. Optional: mention the category in the post's reply if the form asks.

## Verified state

- Repo is public: `github.com/DraconDev/corpus`, MIT, description and topics set.
- `cargo test --locked --offline`: 9 passed, 1 ignored. `uv run pytest -q`: 48 passed. `cargo clippy --all-targets -- -D warnings`: clean. `cargo fmt --check`: clean.
- GitHub Actions is disabled on the repo (the account's Actions billing is failing), so the workflow file is included but does not run. Checks above were run locally.

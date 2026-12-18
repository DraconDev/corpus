# Contest submission notes

This file is submission logistics, not the product README. See [../README.md](../README.md) for what Corpus is.

Deadline: **Friday, 18 December 2026, 11:59 p.m. PT** (= 19 Dec 07:59 UTC).
Entry counts only with **both** an X post **and** the entry form.

- Repo: <https://github.com/DraconDev/corpus> (public, MIT)
- Category: **Best Document Intelligence**
- Form: <https://subq.ai/contextmax>
- Ready-to-post images: `~/Pictures/corpus-post/01-report-live-5-findings.png`, `02-findings-list.png`

## X post — ready to paste (268 chars)

```
Pointed @subquadratic Savant at 2,327 ops records — 2.63M tokens, one request. No chunking, no RAG.

It found a 60-day retention promise against a 30-day policy, plus 4 more contradictions, each citing both sides.

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

Alternative openers (both under 280):

```
2,327 ops records → 2.63M tokens in one @subquadratic Savant request. No chunking, no RAG.

5 contradictions in 48s, each quoting both sides, e.g. a 60-day retention promise vs the 30-day policy.

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

## Optional follow-up reply

> The awkward part is what a summariser would have destroyed: the 60-day quote is one line inside a customer call, the 30-day rule is one sentence inside an audit packet. Neither is wrong on its own. Both are wrong together.
>
> Whole-corpus scan: 2,327 records, 2,630,121 input tokens, 0 ignored. Demo corpus is committed, `cargo run --bin corpus-launcher -- --demo` reproduces the offline path.

## Suggested recording (30–45s)

1. Open <http://127.0.0.1:8787>, show the project header: **2,327 files · 2,630,121 input tokens · 76.2% of 4M context · 0 ignored**.
2. Press **Reanalyze** (or Run audit) and let the five findings land.
3. Open the first HIGH finding, show the quoted line, click a citation chip and show it opens `support-retention-customer-call-0752.md`.
4. Cut.

## Entry form fields

| Field | Answer |
|---|---|
| Full name | (yours) |
| Email | (yours) |
| X handle | @DraconDev |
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

# Contest submission notes

This file is submission logistics, not the product README. See [../README.md](../README.md) for what Corpus is.

Deadline: **Friday, 18 December 2026, 11:59 p.m. PT** (= 19 Dec 07:59 UTC).
Entry counts only with **both** an X post **and** the entry form.

- Repo: <https://github.com/DraconDev/corpus> (public, MIT)
- Category: **Best Document Intelligence**
- Form: <https://subq.ai/contextmax>
- Ready-to-post images: `~/Pictures/corpus-post/01-report-live-5-findings.png`, `02-findings-list.png`

## X post — ready to paste (273 chars)

```
Everyone quotes the 30-day retention policy. Nobody read the five exception records — spread 1.92M tokens apart — that contradict it.

2.63M tokens in one @subquadratic Savant request joined all six and cited each one.

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

Alternatives under 280:

```
One finding needed a 1.92M-token window: five records spread 64% of the corpus apart, jointly breaking a 30-day policy nobody checked them against.

One 2.63M-token @subquadratic Savant request caught it, with five citations.

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

```
2,327 records. 2.63M tokens in one @subquadratic Savant request. No chunking, no RAG.

It joined five exception records 1.92M tokens apart and showed they break the 30-day retention policy. 5 findings, 48s, each citing both sides.

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

## Optional follow-up reply

> Why distance is the point: the five records sit from 174K to 2.09M tokens into the corpus. A 1M window holds one side of that. BM25 top-3 ranked them separately — on this repo's measured set retrieval found 0/10 of the contradictions whole context found, because no single record contains a "policy violation" line to rank.
>
> Reproduce: `python3 scripts/finding_spans.py demo/atlas-work-graph evidence/scan-9.json`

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

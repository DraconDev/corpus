# Contest submission notes

This file is submission logistics, not the product README. See [../README.md](../README.md) for what Corpus is.

Deadline: **Friday, 18 December 2026, 11:59 p.m. PT** (= 19 Dec 07:59 UTC).
Entry counts only with **both** an X post **and** the entry form.

- Repo: <https://github.com/DraconDev/corpus> (public, MIT)
- Category: **Best Document Intelligence**
- Form: <https://subq.ai/contextmax>
- Ready-to-post images: `~/Pictures/corpus-post/01-report-live-5-findings.png`, `02-findings-list.png`

## X post — ready to paste (264 counted)

Casual, first-person testing voice. Nothing here claims a product verdict, just what came back.

```
shoved 2.63M tokens of ops docs into one @subquadratic Savant request

no chunking, no rag. got 5 contradictions, one needing records ~1.9M tokens apart

long context finally felt like a feature, not a spec number

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

Alternative (273 counted):

```
been testing what savant's big context is actually good for

2.63M tokens of boring ops docs, one request, no chunking, no rag → 5 contradictions, incl. five exception records 1.9M tokens apart that break the 30 day policy

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

### Thread version (if you want to show the work)

**1/**
```
shoved 2.63M tokens of ops docs into one @subquadratic Savant request

no chunking, no rag. got 5 contradictions, one needing records ~1.9M tokens apart

long context finally felt like a feature, not a spec number

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

**2/**
```
the interesting bit is the distance

this finding cited 5 records, from 174k to 2.09M tokens into the corpus. a 1M window holds one side of it. top-k retrieval ranks each record on its own words, and none of them says "policy breach"

1.92M tokens apart is why it needed the whole thing
```

**3/** (optional, the only place I'd mention numbers)
```
for context, on the measured set: full corpus 10/10 contradictions verified, bm25 top-3 0/10. and a 1.8M-token audit got 4/4 while the same question over 63k tokens of daily summaries got 0/4

summarising is where the disagreement turns into an opinion

repro: python3 scripts/finding_spans.py demo/atlas-work-graph evidence/scan-9.json
```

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

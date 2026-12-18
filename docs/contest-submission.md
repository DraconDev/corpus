# Contest submission notes

This file is submission logistics, not the product README. See [../README.md](../README.md) for what Corpus is.

Deadline: **Friday, 18 December 2026, 11:59 p.m. PT** (= 19 Dec 07:59 UTC).
Entry counts only with **both** an X post **and** the entry form.

- Repo: <https://github.com/DraconDev/corpus> (public, MIT)
- Category: **Best Document Intelligence**
- Form: <https://subq.ai/contextmax>
- Ready-to-post images: `~/Pictures/corpus-post/01-report-live-5-findings.png`, `02-findings-list.png`

## X post — ready to paste (269 counted)

```
same corpus, same question, two windows

4M: found the runbook that promotes eu-west-1 for writes and flagged the conflict

200K: "no record designates eu-west-1 as a write promotion target"

2.63M tokens in one @subquadratic Savant request vs a 200K retrieval slice

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

Alternative opener (274 counted):

```
been arguing that context size actually matters so i tested it

3M tokens in one savant request: found the contradiction and quoted both sides
same corpus, 200K retrieval slice: "no record states a different value"

it doesn't miss politely, it gives you an all-clear

github.com/DraconDev/corpus
#BuiltWithSavant #contest
```

### Thread version (shows the receipts)

**1/** the post above.

**2/**
```
the 200K lane wasn't a token sample. i gave it the top 153 records bm25 ranked for the same question — a fair 200K budget, the way you'd actually feed a smaller model

it still said the contradicting record didn't exist, because that record shares no wording with the question
```

**3/**
```
on the broad question the pattern held: full corpus caught a planted contradiction with both sides cited. both 200K lanes (retrieval-shaped and evenly spread) caught none of the three planted ones

they returned neighbouring observations instead. confident, plausible, wrong
```

**4/** (optional, only if you want the numbers)
```
same repo has the measured sets: full context 10/10 verified vs bm25 top-3 0/10, and 1.8M tokens 4/4 vs 63k of daily summaries 0/4

runs and repro commands are in evidence/context-compare.json

#BuiltWithSavant #contest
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

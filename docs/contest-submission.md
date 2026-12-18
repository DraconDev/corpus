# Contest submission notes

This file is submission logistics, not the product README. See [../README.md](../README.md) for what Corpus is.

Deadline: **Friday, 18 December 2026, 11:59 p.m. PT** (= 19 Dec 07:59 UTC).
Entry counts only with **both** an X post **and** the entry form.

- Repo: <https://github.com/DraconDev/corpus> (public, MIT)
- Category: **Best Document Intelligence**
- Form: <https://subq.ai/contextmax>
- Ready-to-post images: `~/Pictures/corpus-post/01-report-live-5-findings.png`, `02-findings-list.png`

## X post — ready to paste (255 counted)

```
same question, two windows

4M: found the contradiction and quoted both sides
200K: "no record designates eu-west-1 as a write promotion target"

one @subquadratic request over 2.63M tokens vs a 200K slice
github.com/DraconDev/corpus #BuiltWithSavant #contest
```

Alternative (271 counted):

```
same corpus, same question, two windows

4M: found the runbook promoting eu-west-1 for writes

200K: "no record designates eu-west-1 as a write promotion target"

one @subquadratic Savant request vs a 200K retrieval slice
github.com/DraconDev/corpus #BuiltWithSavant #contest
```

If someone replies "just give it a search tool", the honest answer is already in the repo: `evidence/lookup-experiment.json` shows the model does try, finds the failover record on its first query in two of three tool variants, and misses the rate-limit one in all three because that sentence shares its wording with thousands of baseline copies.

### Thread version

**1/** the post above.

**2/**
```
the 200K lane wasn't a token sample. i gave it the top 153 records bm25 ranked for the same question — a fair budget, the way you'd actually feed a smaller model

it still said the contradicting record didn't exist
```

**3/**
```
with a search tool it's better: first query "eu-west-1 write promotion target", found it, cited it

but on the events-per-request question five sensible queries never surfaced the 12,000 line, because that sentence reuses the baseline's wording

long context skips the guessing
```

**4/** (optional numbers)
```
measured sets in the repo: full context 10/10 verified vs bm25 top-3 0/10, and 1.8M tokens 4/4 vs 63k of daily summaries 0/4

runs: evidence/context-compare.json, evidence/lookup-experiment.json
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

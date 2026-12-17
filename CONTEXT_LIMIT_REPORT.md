# Savant context study

subq-savant-1.4 · 1 saved attempts. Dashes mean unavailable, not zero.
Input ceilings use estimated tokens. Truncated means documents were omitted locally. Latency is provider round trip.

| limit | lane | status | estimated_input | truncated | documents | recall | precision | false_positives | citation_precision | citation_coverage | verified_recall | input_tokens | output_tokens | cost_usd | seconds | duplicate_input |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100000 | full | request failed | 97841 | True | 53 | — | — | — | — | — | — | — | — | — | 0.05724006402306259 | False |
| 100000 | bm25 | not run | 96708 | True | 74 | — | — | — | — | — | — | — | — | — | — | False |
| 500000 | full | not run | 497915 | True | 209 | — | — | — | — | — | — | — | — | — | — | False |
| 500000 | bm25 | not run | 498105 | True | 186 | — | — | — | — | — | — | — | — | — | — | False |
| 1000000 | full | not run | 998658 | True | 374 | — | — | — | — | — | — | — | — | — | — | False |
| 1000000 | bm25 | not run | 998856 | True | 331 | — | — | — | — | — | — | — | — | — | — | False |
| 2000000 | full | not run | 1999821 | True | 698 | — | — | — | — | — | — | — | — | — | — | False |
| 2000000 | bm25 | not run | 1998689 | True | 674 | — | — | — | — | — | — | — | — | — | — | False |
| 4000000 | full | not run | 3835304 | False | 1311 | — | — | — | — | — | — | — | — | — | — | False |
| 4000000 | bm25 | not run | 3835304 | False | 1311 | — | — | — | — | — | — | — | — | — | — | True |
| uncapped | full | not run | 3835304 | False | 1311 | — | — | — | — | — | — | — | — | — | — | True |
| uncapped | bm25 | not run | 3835304 | False | 1311 | — | — | — | — | — | — | — | — | — | — | True |

## Evidence and placement

Each cell: verified ✓, missed ×, not scored —. Parentheses give relative document positions; absent sources are marked out.

| Subject | Group | 100000 full | 100000 bm25 | 500000 full | 500000 bm25 | 1000000 full | 1000000 bm25 | 2000000 full | 2000000 bm25 | 4000000 full | 4000000 bm25 | uncapped full | uncapped bm25 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kestrel | targeted | — (0%, 2%, 4%, 6%) | — (0%, 1%, 3%, out) | — (0%, 0%, 1%, 1%) | — (0%, 1%, 1%, out) | — (0%, 0%, 1%, 1%) | — (0%, 0%, 1%, 1%) | — (0%, 0%, 0%, 0%) | — (0%, 0%, 0%, 0%) | — (0%, 0%, 0%, 0%) | — (0%, 0%, 0%, 0%) | — (0%, 0%, 0%, 0%) | — (0%, 0%, 0%, 0%) |
| Plover | targeted | — (0%, 2%, 35%, out) | — (0%, 1%, 12%, out) | — (0%, 0%, 9%, out) | — (0%, 1%, 5%, 75%) | — (0%, 0%, 5%, out) | — (0%, 0%, 4%, 76%) | — (0%, 0%, 3%, out) | — (0%, 0%, 2%, 88%) | — (0%, 0%, 1%, 65%) | — (0%, 0%, 1%, 65%) | — (0%, 0%, 1%, 65%) | — (0%, 0%, 1%, 65%) |
| Swift | targeted | — (0%, 2%, 21%, out) | — (0%, 1%, 8%, out) | — (0%, 0%, 5%, out) | — (0%, 1%, 3%, out) | — (0%, 0%, 3%, out) | — (0%, 0%, 3%, 54%) | — (0%, 0%, 2%, 83%) | — (0%, 0%, 1%, 76%) | — (0%, 0%, 1%, 44%) | — (0%, 0%, 1%, 44%) | — (0%, 0%, 1%, 44%) | — (0%, 0%, 1%, 44%) |
| Tern | targeted | — (0%, 2%, 8%, out) | — (0%, 1%, 4%, out) | — (0%, 0%, 2%, out) | — (0%, 1%, 2%, out) | — (0%, 0%, 1%, 72%) | — (0%, 0%, 1%, 31%) | — (0%, 0%, 1%, 39%) | — (0%, 0%, 1%, 30%) | — (0%, 0%, 0%, 21%) | — (0%, 0%, 0%, 21%) | — (0%, 0%, 0%, 21%) | — (0%, 0%, 0%, 21%) |
| Pearl | discovery | — (13%, 15%, 17%) | — (5%, 7%, out) | — (3%, 4%, 4%) | — (2%, 3%, out) | — (2%, 2%, 2%) | — (2%, 2%, out) | — (1%, 1%, 1%) | — (1%, 1%, out) | — (1%, 1%, 1%) | — (1%, 1%, 1%) | — (1%, 1%, 1%) | — (1%, 1%, 1%) |
| Larch | control | — (29%, 31%, 33%) | — (10%, 11%, out) | — (7%, 8%, 8%) | — (4%, 4%, out) | — (4%, 4%, 5%) | — (3%, 3%, out) | — (2%, 2%, 2%) | — (2%, 2%, out) | — (1%, 1%, 1%) | — (1%, 1%, 1%) | — (1%, 1%, 1%) | — (1%, 1%, 1%) |
| Birch | terminology | — (out, out, out) | — (44%, 45%, out) | — (53%, 53%, 54%) | — (17%, 18%, out) | — (29%, 30%, 30%) | — (12%, 12%, out) | — (16%, 16%, 16%) | — (11%, 11%, out) | — (8%, 8%, 9%) | — (8%, 8%, 9%) | — (8%, 8%, 9%) | — (8%, 8%, 9%) |
| Jade | paraphrase | — (out, out, out) | — (60%, 62%, out) | — (out, out, out) | — (28%, 29%, out) | — (86%, 86%, 86%) | — (35%, 35%, out) | — (46%, 46%, 46%) | — (38%, 38%, out) | — (24%, 24%, 25%) | — (24%, 24%, 25%) | — (24%, 24%, 25%) | — (24%, 24%, 25%) |
| Flint | join | — (out, out, out) | — (73%, 74%, out) | — (out, out, out) | — (58%, 59%, out) | — (out, out, out) | — (65%, 65%, out) | — (out, out, out) | — (83%, 83%, out) | — (54%, 54%, 94%) | — (54%, 54%, 94%) | — (54%, 54%, 94%) | — (54%, 54%, 94%) |
| Quartz | low-similarity | — (out, out, out) | — (93%, 95%, out) | — (out, out, out) | — (94%, 94%, out) | — (out, out, out) | — (92%, 93%, out) | — (out, out, out) | — (96%, 96%, out) | — (82%, 82%, 82%) | — (82%, 82%, 82%) | — (82%, 82%, 82%) | — (82%, 82%, 82%) |
| Cedar | discovery | — (out, out, out) | — (99%, 100%, out) | — (out, out, out) | — (99%, 100%, out) | — (out, out, out) | — (100%, 100%, out) | — (out, out, out) | — (100%, 100%, out) | — (99%, 99%, 99%) | — (99%, 99%, 99%) | — (99%, 99%, 99%) | — (99%, 99%, 99%) |

## Paired evaluation

- 100000: insufficient paired responses.
- 500000: insufficient paired responses.
- 1000000: insufficient paired responses.
- 2000000: insufficient paired responses.
- 4000000: identical inputs; no independent comparison.
- uncapped: identical inputs; no independent comparison.

Inconclusive: no distinct scored pairs.

## Verified examples

No verified live findings available.

## Decision and limitations

Keep audit routing unchanged. One synthetic corpus and a single combined prompt cannot isolate position from selection, measure independent paraphrase robustness, or generalize to hybrid RAG. Estimated input can differ from billed usage; uncapped does not override provider limits. Same-input rows reuse one response.

1. Validate coverage and cost on distinct live pairs before making quality claims.
2. Repeat with rotated evidence and separate paraphrases.
3. Compare with hybrid retrieval before choosing production defaults.

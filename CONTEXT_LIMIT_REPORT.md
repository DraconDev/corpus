# Savant context study

subq-savant-1.4 · 6 saved attempts. Dashes mean unavailable, not zero.
Input ceilings use estimated tokens. Truncated means documents were omitted locally. Latency is provider round trip.

| limit | lane | status | estimated_input | truncated | documents | recall | precision | false_positives | citation_precision | citation_coverage | verified_recall | input_tokens | output_tokens | cost_usd | seconds | duplicate_input |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100000 | full | incomplete output | 97882 | True | 53 | — | — | — | — | — | — | 86444 | 2048 | 0.009668399999999999 | 26.084627879899926 | False |
| 100000 | bm25 | incomplete output | 28876 | True | 55 | — | — | — | — | — | — | 51313 | 2048 | 0.0061553 | 22.7422418378992 | False |
| 500000 | full | incomplete output | 497956 | True | 209 | — | — | — | — | — | — | 490549 | 2048 | 0.0500789 | 37.61205102491658 | False |
| 500000 | bm25 | incomplete output | 28876 | True | 55 | — | — | — | — | — | — | 51313 | 2048 | 0.0061553 | 22.7422418378992 | True |
| 1000000 | full | incomplete output | 998699 | True | 374 | — | — | — | — | — | — | 1065081 | 2048 | 0.1075321 | 50.87894686299842 | False |
| 1000000 | bm25 | incomplete output | 28876 | True | 55 | — | — | — | — | — | — | 51313 | 2048 | 0.0061553 | 22.7422418378992 | True |
| 2000000 | full | incomplete output | 1999863 | True | 698 | — | — | — | — | — | — | 2209698 | 2048 | 0.22199380000000002 | 72.02995814196765 | False |
| 2000000 | bm25 | incomplete output | 28876 | True | 55 | — | — | — | — | — | — | 51313 | 2048 | 0.0061553 | 22.7422418378992 | True |
| 4000000 | full | incomplete output | 3835345 | False | 1311 | — | — | — | — | — | — | 4184467 | 2048 | 0.41947070000000003 | 105.17427251499612 | False |
| 4000000 | bm25 | incomplete output | 28876 | True | 55 | — | — | — | — | — | — | 51313 | 2048 | 0.0061553 | 22.7422418378992 | True |
| uncapped | full | incomplete output | 3835345 | False | 1311 | — | — | — | — | — | — | 4184467 | 2048 | 0.41947070000000003 | 105.17427251499612 | True |
| uncapped | bm25 | incomplete output | 28876 | True | 55 | — | — | — | — | — | — | 51313 | 2048 | 0.0061553 | 22.7422418378992 | True |

## Evidence and placement

Each cell: verified ✓, missed ×, not scored —. Parentheses give relative document positions; absent sources are marked out.

| Subject | Group | 100000 full | 100000 bm25 | 500000 full | 500000 bm25 | 1000000 full | 1000000 bm25 | 2000000 full | 2000000 bm25 | 4000000 full | 4000000 bm25 | uncapped full | uncapped bm25 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kestrel | targeted | — (0%, 2%, 4%, 6%) | — (0%, 2%, 4%, out) | — (0%, 0%, 1%, 1%) | — (0%, 2%, 4%, out) | — (0%, 0%, 1%, 1%) | — (0%, 2%, 4%, out) | — (0%, 0%, 0%, 0%) | — (0%, 2%, 4%, out) | — (0%, 0%, 0%, 0%) | — (0%, 2%, 4%, out) | — (0%, 0%, 0%, 0%) | — (0%, 2%, 4%, out) |
| Plover | targeted | — (0%, 2%, 35%, out) | — (0%, 2%, 17%, out) | — (0%, 0%, 9%, out) | — (0%, 2%, 17%, out) | — (0%, 0%, 5%, out) | — (0%, 2%, 17%, out) | — (0%, 0%, 3%, out) | — (0%, 2%, 17%, out) | — (0%, 0%, 1%, 65%) | — (0%, 2%, 17%, out) | — (0%, 0%, 1%, 65%) | — (0%, 2%, 17%, out) |
| Swift | targeted | — (0%, 2%, 21%, out) | — (0%, 2%, 11%, out) | — (0%, 0%, 5%, out) | — (0%, 2%, 11%, out) | — (0%, 0%, 3%, out) | — (0%, 2%, 11%, out) | — (0%, 0%, 2%, 83%) | — (0%, 2%, 11%, out) | — (0%, 0%, 1%, 44%) | — (0%, 2%, 11%, out) | — (0%, 0%, 1%, 44%) | — (0%, 2%, 11%, out) |
| Tern | targeted | — (0%, 2%, 8%, out) | — (0%, 2%, 6%, out) | — (0%, 0%, 2%, out) | — (0%, 2%, 6%, out) | — (0%, 0%, 1%, 72%) | — (0%, 2%, 6%, out) | — (0%, 0%, 1%, 39%) | — (0%, 2%, 6%, out) | — (0%, 0%, 0%, 21%) | — (0%, 2%, 6%, out) | — (0%, 0%, 0%, 21%) | — (0%, 2%, 6%, out) |
| Pearl | discovery | — (13%, 15%, 17%) | — (7%, 9%, out) | — (3%, 4%, 4%) | — (7%, 9%, out) | — (2%, 2%, 2%) | — (7%, 9%, out) | — (1%, 1%, 1%) | — (7%, 9%, out) | — (1%, 1%, 1%) | — (7%, 9%, out) | — (1%, 1%, 1%) | — (7%, 9%, out) |
| Larch | control | — (29%, 31%, 33%) | — (13%, 15%, out) | — (7%, 8%, 8%) | — (13%, 15%, out) | — (4%, 4%, 5%) | — (13%, 15%, out) | — (2%, 2%, 2%) | — (13%, 15%, out) | — (1%, 1%, 1%) | — (13%, 15%, out) | — (1%, 1%, 1%) | — (13%, 15%, out) |
| Birch | terminology | — (out, out, out) | — (59%, 61%, out) | — (53%, 53%, 54%) | — (59%, 61%, out) | — (29%, 30%, 30%) | — (59%, 61%, out) | — (16%, 16%, 16%) | — (59%, 61%, out) | — (8%, 8%, 9%) | — (59%, 61%, out) | — (8%, 8%, 9%) | — (59%, 61%, out) |
| Jade | paraphrase | — (out, out, out) | — (74%, 76%, out) | — (out, out, out) | — (74%, 76%, out) | — (86%, 86%, 86%) | — (74%, 76%, out) | — (46%, 46%, 46%) | — (74%, 76%, out) | — (24%, 24%, 25%) | — (74%, 76%, out) | — (24%, 24%, 25%) | — (74%, 76%, out) |
| Flint | join | — (out, out, out) | — (81%, 83%, out) | — (out, out, out) | — (81%, 83%, out) | — (out, out, out) | — (81%, 83%, out) | — (out, out, out) | — (81%, 83%, out) | — (54%, 54%, 94%) | — (81%, 83%, out) | — (54%, 54%, 94%) | — (81%, 83%, out) |
| Quartz | low-similarity | — (out, out, out) | — (93%, 94%, out) | — (out, out, out) | — (93%, 94%, out) | — (out, out, out) | — (93%, 94%, out) | — (out, out, out) | — (93%, 94%, out) | — (82%, 82%, 82%) | — (93%, 94%, out) | — (82%, 82%, 82%) | — (93%, 94%, out) |
| Cedar | discovery | — (out, out, out) | — (98%, 100%, out) | — (out, out, out) | — (98%, 100%, out) | — (out, out, out) | — (98%, 100%, out) | — (out, out, out) | — (98%, 100%, out) | — (99%, 99%, 99%) | — (98%, 100%, out) | — (99%, 99%, 99%) | — (98%, 100%, out) |

## Fixed-setting deviation

The provider rejected temperature=0 with HTTP 400, so this rerun uses the provider-required temperature=1 consistently across every condition. This is a documented protocol deviation; model, prompt, fixture and output schema remain fixed.

## Paired evaluation

- 100000: insufficient paired responses.
- 500000: insufficient paired responses.
- 1000000: insufficient paired responses.
- 2000000: insufficient paired responses.
- 4000000: insufficient paired responses.
- uncapped: insufficient paired responses.

Inconclusive: no distinct scored pairs.

## Verified examples

No verified live findings available.

## Decision and limitations

Keep audit routing unchanged. One synthetic corpus and a single combined prompt cannot isolate position from selection, measure independent paraphrase robustness, or generalize to hybrid RAG. Estimated input can differ from billed usage; uncapped does not override provider limits. Same-input rows reuse one response.

1. Validate coverage and cost on distinct live pairs before making quality claims.
2. Repeat with rotated evidence and separate paraphrases.
3. Compare with hybrid retrieval before choosing production defaults.

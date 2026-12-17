# Savant context study

subq-savant-1.4 · 6 saved attempts. Dashes mean unavailable, not zero.
Input ceilings use estimated tokens. Truncated means documents were omitted locally. Latency is provider round trip.

| limit | lane | status | estimated_input | truncated | documents | recall | precision | false_positives | citation_precision | citation_coverage | verified_recall | input_tokens | output_tokens | cost_usd | seconds | duplicate_input |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100000 | full | ok | 97866 | True | 53 | 0.2 | 1.0 | 0 | 1.0 | 1.0 | 0.2 | 86431 | 2078 | 0.0096821 | 28.93272188899573 | False |
| 100000 | bm25 | incomplete output | 96733 | True | 74 | — | — | — | — | — | — | 181289 | 4096 | 0.0201769 | 49.88452980900183 | False |
| 500000 | full | ok | 497940 | True | 209 | 0.3 | 1.0 | 0 | 1.0 | 1.0 | 0.3 | 490536 | 3246 | 0.05067660000000001 | 46.26831752201542 | False |
| 500000 | bm25 | incomplete output | 96733 | True | 74 | — | — | — | — | — | — | 181289 | 4096 | 0.0201769 | 49.88452980900183 | True |
| 1000000 | full | incomplete output | 998683 | True | 374 | — | — | — | — | — | — | 1065068 | 4096 | 0.1085548 | 75.12771500006784 | False |
| 1000000 | bm25 | incomplete output | 96733 | True | 74 | — | — | — | — | — | — | 181289 | 4096 | 0.0201769 | 49.88452980900183 | True |
| 2000000 | full | incomplete output | 1999847 | True | 698 | — | — | — | — | — | — | 2209685 | 4096 | 0.2230165 | 115.69873566599563 | False |
| 2000000 | bm25 | incomplete output | 96733 | True | 74 | — | — | — | — | — | — | 181289 | 4096 | 0.0201769 | 49.88452980900183 | True |
| 4000000 | full | incomplete output | 3835329 | False | 1311 | — | — | — | — | — | — | 4184454 | 4096 | 0.4204934 | 154.74113429198042 | False |
| 4000000 | bm25 | incomplete output | 96733 | True | 74 | — | — | — | — | — | — | 181289 | 4096 | 0.0201769 | 49.88452980900183 | True |
| uncapped | full | incomplete output | 3835329 | False | 1311 | — | — | — | — | — | — | 4184454 | 4096 | 0.4204934 | 154.74113429198042 | True |
| uncapped | bm25 | incomplete output | 96733 | True | 74 | — | — | — | — | — | — | 181289 | 4096 | 0.0201769 | 49.88452980900183 | True |

## Evidence and placement

Each cell: verified ✓, missed ×, not scored —. Parentheses give relative document positions; absent sources are marked out.

| Subject | Group | 100000 full | 100000 bm25 | 500000 full | 500000 bm25 | 1000000 full | 1000000 bm25 | 2000000 full | 2000000 bm25 | 4000000 full | 4000000 bm25 | uncapped full | uncapped bm25 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kestrel | targeted | ✓ (0%, 2%, 4%, 6%) | — (0%, 1%, 3%, out) | ✓ (0%, 0%, 1%, 1%) | — (0%, 1%, 3%, out) | — (0%, 0%, 1%, 1%) | — (0%, 1%, 3%, out) | — (0%, 0%, 0%, 0%) | — (0%, 1%, 3%, out) | — (0%, 0%, 0%, 0%) | — (0%, 1%, 3%, out) | — (0%, 0%, 0%, 0%) | — (0%, 1%, 3%, out) |
| Plover | targeted | × (0%, 2%, 35%, out) | — (0%, 1%, 12%, out) | × (0%, 0%, 9%, out) | — (0%, 1%, 12%, out) | — (0%, 0%, 5%, out) | — (0%, 1%, 12%, out) | — (0%, 0%, 3%, out) | — (0%, 1%, 12%, out) | — (0%, 0%, 1%, 65%) | — (0%, 1%, 12%, out) | — (0%, 0%, 1%, 65%) | — (0%, 1%, 12%, out) |
| Swift | targeted | × (0%, 2%, 21%, out) | — (0%, 1%, 8%, out) | × (0%, 0%, 5%, out) | — (0%, 1%, 8%, out) | — (0%, 0%, 3%, out) | — (0%, 1%, 8%, out) | — (0%, 0%, 2%, 83%) | — (0%, 1%, 8%, out) | — (0%, 0%, 1%, 44%) | — (0%, 1%, 8%, out) | — (0%, 0%, 1%, 44%) | — (0%, 1%, 8%, out) |
| Tern | targeted | × (0%, 2%, 8%, out) | — (0%, 1%, 4%, out) | × (0%, 0%, 2%, out) | — (0%, 1%, 4%, out) | — (0%, 0%, 1%, 72%) | — (0%, 1%, 4%, out) | — (0%, 0%, 1%, 39%) | — (0%, 1%, 4%, out) | — (0%, 0%, 0%, 21%) | — (0%, 1%, 4%, out) | — (0%, 0%, 0%, 21%) | — (0%, 1%, 4%, out) |
| Pearl | discovery | ✓ (13%, 15%, 17%) | — (5%, 7%, out) | ✓ (3%, 4%, 4%) | — (5%, 7%, out) | — (2%, 2%, 2%) | — (5%, 7%, out) | — (1%, 1%, 1%) | — (5%, 7%, out) | — (1%, 1%, 1%) | — (5%, 7%, out) | — (1%, 1%, 1%) | — (5%, 7%, out) |
| Larch | control | ✓ (29%, 31%, 33%) | — (10%, 11%, out) | ✓ (7%, 8%, 8%) | — (10%, 11%, out) | — (4%, 4%, 5%) | — (10%, 11%, out) | — (2%, 2%, 2%) | — (10%, 11%, out) | — (1%, 1%, 1%) | — (10%, 11%, out) | — (1%, 1%, 1%) | — (10%, 11%, out) |
| Birch | terminology | × (out, out, out) | — (44%, 45%, out) | ✓ (53%, 53%, 54%) | — (44%, 45%, out) | — (29%, 30%, 30%) | — (44%, 45%, out) | — (16%, 16%, 16%) | — (44%, 45%, out) | — (8%, 8%, 9%) | — (44%, 45%, out) | — (8%, 8%, 9%) | — (44%, 45%, out) |
| Jade | paraphrase | × (out, out, out) | — (60%, 62%, out) | × (out, out, out) | — (60%, 62%, out) | — (86%, 86%, 86%) | — (60%, 62%, out) | — (46%, 46%, 46%) | — (60%, 62%, out) | — (24%, 24%, 25%) | — (60%, 62%, out) | — (24%, 24%, 25%) | — (60%, 62%, out) |
| Flint | join | × (out, out, out) | — (73%, 74%, out) | × (out, out, out) | — (73%, 74%, out) | — (out, out, out) | — (73%, 74%, out) | — (out, out, out) | — (73%, 74%, out) | — (54%, 54%, 94%) | — (73%, 74%, out) | — (54%, 54%, 94%) | — (73%, 74%, out) |
| Quartz | low-similarity | × (out, out, out) | — (93%, 95%, out) | × (out, out, out) | — (93%, 95%, out) | — (out, out, out) | — (93%, 95%, out) | — (out, out, out) | — (93%, 95%, out) | — (82%, 82%, 82%) | — (93%, 95%, out) | — (82%, 82%, 82%) | — (93%, 95%, out) |
| Cedar | discovery | × (out, out, out) | — (99%, 100%, out) | × (out, out, out) | — (99%, 100%, out) | — (out, out, out) | — (99%, 100%, out) | — (out, out, out) | — (99%, 100%, out) | — (99%, 99%, 99%) | — (99%, 100%, out) | — (99%, 99%, 99%) | — (99%, 100%, out) |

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

- 100000 full: Kestrel, 412 vs 360 permitted. `00-review.md`: `Kestrel | 2026-11-02 | sample 081` `routing.md`: `Kestrel | L025 | billing | terms-Kestrel.md` `terms-Kestrel.md`: `Kestrel delivery deadline = 300 seconds plus 60 seconds grace.` `ledger-L025-2026-11-02.md`: `081 | L025 | 2026-11-02 | 412 | 32138 | 32550 | 2888 | 4932704 | 1 | index | billing-12 | ack-5e496faa88bb`
- 100000 full: Pearl, 45 vs 30 permitted. `charter/2.md`: `Pearl binding maximum for dormant records: 30 days.` `directory/2.md`: `Pearl exclusively maps to spindle V2.` `cron/2.md`: `V2 cold spool TTL = 45 days before expungement.`
- 500000 full: Birch, 60 vs 20 permitted. `charter/75.md`: `Birch binding maximum for dormant records: 20 days.` `directory/75.md`: `Birch exclusively maps to spindle V75.` `cron/75.md`: `V75 cold spool TTL = 60 days before expungement.`

## Decision and limitations

Keep audit routing unchanged. One synthetic corpus and a single combined prompt cannot isolate position from selection, measure independent paraphrase robustness, or generalize to hybrid RAG. Estimated input can differ from billed usage; uncapped does not override provider limits. Same-input rows reuse one response.

1. Validate coverage and cost on distinct live pairs before making quality claims.
2. Repeat with rotated evidence and separate paraphrases.
3. Compare with hybrid retrieval before choosing production defaults.

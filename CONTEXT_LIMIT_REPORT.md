# Savant context study

subq-savant-1.4 · 6 saved attempts. Dashes mean unavailable, not zero.
Input ceilings use estimated tokens. Truncated means documents were omitted locally. Latency is provider round trip.

| limit | lane | status | estimated_input | truncated | documents | recall | precision | false_positives | citation_precision | citation_coverage | verified_recall | input_tokens | output_tokens | cost_usd | seconds | duplicate_input |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100000 | full | ok | 97882 | True | 53 | 0.2 | 1.0 | 0 | 1.0 | 1.0 | 0.2 | 86444 | 1145 | 0.0092169 | 15.88233150402084 | False |
| 100000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1465 | 0.005863800000000001 | 20.77172223199159 | False |
| 500000 | full | ok | 497956 | True | 209 | 0.3 | 1.0 | 0 | 1.0 | 1.0 | 0.3 | 490549 | 1598 | 0.0498539 | 36.58128843398299 | False |
| 500000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1465 | 0.005863800000000001 | 20.77172223199159 | True |
| 1000000 | full | ok | 998699 | True | 374 | 0.5 | 1.0 | 0 | 1.0 | 1.0 | 0.5 | 1065081 | 3236 | 0.1081261 | 74.5739904550137 | False |
| 1000000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1465 | 0.005863800000000001 | 20.77172223199159 | True |
| 2000000 | full | incomplete output | 1999863 | True | 698 | — | — | — | — | — | — | 2209698 | 4096 | 0.22301780000000002 | 99.82376264804043 | False |
| 2000000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1465 | 0.005863800000000001 | 20.77172223199159 | True |
| 4000000 | full | incomplete output | 3835345 | False | 1311 | — | — | — | — | — | — | 4184467 | 4096 | 0.4204947 | 138.10118216404226 | False |
| 4000000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1465 | 0.005863800000000001 | 20.77172223199159 | True |
| uncapped | full | incomplete output | 3835345 | False | 1311 | — | — | — | — | — | — | 4184467 | 4096 | 0.4204947 | 138.10118216404226 | True |
| uncapped | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1465 | 0.005863800000000001 | 20.77172223199159 | True |

## Evidence and placement

Each cell: verified ✓, missed ×, not scored —. Parentheses give relative document positions; absent sources are marked out.

| Subject | Group | 100000 full | 100000 bm25 | 500000 full | 500000 bm25 | 1000000 full | 1000000 bm25 | 2000000 full | 2000000 bm25 | 4000000 full | 4000000 bm25 | uncapped full | uncapped bm25 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kestrel | targeted | ✓ (0%, 2%, 4%, 6%) | × (0%, 2%, 4%, out) | ✓ (0%, 0%, 1%, 1%) | × (0%, 2%, 4%, out) | ✓ (0%, 0%, 1%, 1%) | × (0%, 2%, 4%, out) | — (0%, 0%, 0%, 0%) | × (0%, 2%, 4%, out) | — (0%, 0%, 0%, 0%) | × (0%, 2%, 4%, out) | — (0%, 0%, 0%, 0%) | × (0%, 2%, 4%, out) |
| Plover | targeted | × (0%, 2%, 35%, out) | × (0%, 2%, 17%, out) | × (0%, 0%, 9%, out) | × (0%, 2%, 17%, out) | × (0%, 0%, 5%, out) | × (0%, 2%, 17%, out) | — (0%, 0%, 3%, out) | × (0%, 2%, 17%, out) | — (0%, 0%, 1%, 65%) | × (0%, 2%, 17%, out) | — (0%, 0%, 1%, 65%) | × (0%, 2%, 17%, out) |
| Swift | targeted | × (0%, 2%, 21%, out) | × (0%, 2%, 11%, out) | × (0%, 0%, 5%, out) | × (0%, 2%, 11%, out) | × (0%, 0%, 3%, out) | × (0%, 2%, 11%, out) | — (0%, 0%, 2%, 83%) | × (0%, 2%, 11%, out) | — (0%, 0%, 1%, 44%) | × (0%, 2%, 11%, out) | — (0%, 0%, 1%, 44%) | × (0%, 2%, 11%, out) |
| Tern | targeted | × (0%, 2%, 8%, out) | × (0%, 2%, 6%, out) | × (0%, 0%, 2%, out) | × (0%, 2%, 6%, out) | ✓ (0%, 0%, 1%, 72%) | × (0%, 2%, 6%, out) | — (0%, 0%, 1%, 39%) | × (0%, 2%, 6%, out) | — (0%, 0%, 0%, 21%) | × (0%, 2%, 6%, out) | — (0%, 0%, 0%, 21%) | × (0%, 2%, 6%, out) |
| Pearl | discovery | ✓ (13%, 15%, 17%) | × (7%, 9%, out) | ✓ (3%, 4%, 4%) | × (7%, 9%, out) | ✓ (2%, 2%, 2%) | × (7%, 9%, out) | — (1%, 1%, 1%) | × (7%, 9%, out) | — (1%, 1%, 1%) | × (7%, 9%, out) | — (1%, 1%, 1%) | × (7%, 9%, out) |
| Larch | control | ✓ (29%, 31%, 33%) | — (13%, 15%, out) | ✓ (7%, 8%, 8%) | — (13%, 15%, out) | ✓ (4%, 4%, 5%) | — (13%, 15%, out) | — (2%, 2%, 2%) | — (13%, 15%, out) | — (1%, 1%, 1%) | — (13%, 15%, out) | — (1%, 1%, 1%) | — (13%, 15%, out) |
| Birch | terminology | × (out, out, out) | × (59%, 61%, out) | ✓ (53%, 53%, 54%) | × (59%, 61%, out) | ✓ (29%, 30%, 30%) | × (59%, 61%, out) | — (16%, 16%, 16%) | × (59%, 61%, out) | — (8%, 8%, 9%) | × (59%, 61%, out) | — (8%, 8%, 9%) | × (59%, 61%, out) |
| Jade | paraphrase | × (out, out, out) | × (74%, 76%, out) | × (out, out, out) | × (74%, 76%, out) | ✓ (86%, 86%, 86%) | × (74%, 76%, out) | — (46%, 46%, 46%) | × (74%, 76%, out) | — (24%, 24%, 25%) | × (74%, 76%, out) | — (24%, 24%, 25%) | × (74%, 76%, out) |
| Flint | join | × (out, out, out) | × (81%, 83%, out) | × (out, out, out) | × (81%, 83%, out) | × (out, out, out) | × (81%, 83%, out) | — (out, out, out) | × (81%, 83%, out) | — (54%, 54%, 94%) | × (81%, 83%, out) | — (54%, 54%, 94%) | × (81%, 83%, out) |
| Quartz | low-similarity | × (out, out, out) | × (93%, 94%, out) | × (out, out, out) | × (93%, 94%, out) | × (out, out, out) | × (93%, 94%, out) | — (out, out, out) | × (93%, 94%, out) | — (82%, 82%, 82%) | × (93%, 94%, out) | — (82%, 82%, 82%) | × (93%, 94%, out) |
| Cedar | discovery | × (out, out, out) | × (98%, 100%, out) | × (out, out, out) | × (98%, 100%, out) | × (out, out, out) | × (98%, 100%, out) | — (out, out, out) | × (98%, 100%, out) | — (99%, 99%, 99%) | × (98%, 100%, out) | — (99%, 99%, 99%) | × (98%, 100%, out) |

## Fixed-setting deviation

The provider rejected temperature=0 with HTTP 400, so this rerun uses the provider-required temperature=1 consistently across every condition. This is a documented protocol deviation; model, prompt, fixture and output schema remain fixed.

## Paired evaluation

- 100000: +2 verified findings for source order versus BM25.
- 500000: +3 verified findings for source order versus BM25.
- 1000000: +5 verified findings for source order versus BM25.
- 2000000: insufficient paired responses.
- 4000000: insufficient paired responses.
- uncapped: insufficient paired responses.

Source order won 3 of 3 distinct pairs on verified findings. A descriptive advantage in this sample only.

## Verified examples

- 100000 full: Kestrel, 412 vs 360 permitted. `00-review.md`: `Kestrel | 2026-11-02 | sample 081` `routing.md`: `Kestrel | L025 | billing | terms-Kestrel.md` `terms-Kestrel.md`: `Kestrel delivery deadline = 300 seconds plus 60 seconds grace.` `ledger-L025-2026-11-02.md`: `081 | L025 | 2026-11-02 | 412 | 32138 | 32550 | 2888 | 4932704 | 1 | index | billing-12 | ack-5e496faa88bb`
- 100000 full: Pearl, 45 vs 30 permitted. `charter/2.md`: `Pearl binding maximum for dormant records: 30 days.` `directory/2.md`: `Pearl exclusively maps to spindle V2.` `cron/2.md`: `V2 cold spool TTL = 45 days before expungement.`
- 500000 full: Birch, 60 vs 20 permitted. `charter/75.md`: `Birch binding maximum for dormant records: 20 days.` `directory/75.md`: `Birch exclusively maps to spindle V75.` `cron/75.md`: `V75 cold spool TTL = 60 days before expungement.`
- 1000000 full: Tern, 489 vs 390 permitted. `00-review.md`: `Tern | 2026-11-07 | sample 065` `routing.md`: `Tern | L088 | search | terms-Tern.md` `terms-Tern.md`: `Tern delivery deadline = 360 seconds plus 30 seconds grace.` `ledger-L088-2026-11-07.md`: `065 | L088 | 2026-11-07 | 489 | 32322 | 32811 | 8282 | 11801850 | 1 | archive | search-13 | ack-c9aba97a653e`
- 1000000 full: Jade, 50 vs 10 permitted. `charter/230.md`: `Jade binding maximum for dormant records: 10 days.` `directory/230.md`: `Jade exclusively maps to spindle V230.` `cron/230.md`: `V230 cold spool TTL = 50 days before expungement.`

## Decision and limitations

Keep audit routing unchanged. One synthetic corpus and a single combined prompt cannot isolate position from selection, measure independent paraphrase robustness, or generalize to hybrid RAG. Estimated input can differ from billed usage; uncapped does not override provider limits. Same-input rows reuse one response.

1. Validate coverage and cost on distinct live pairs before making quality claims.
2. Repeat with rotated evidence and separate paraphrases.
3. Compare with hybrid retrieval before choosing production defaults.

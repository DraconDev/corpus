# Savant context study

subq-savant-1.4 · 9 saved attempts. Dashes mean unavailable, not zero.
Input ceilings use estimated tokens. Truncated means documents were omitted locally. Latency is provider round trip.

| limit | lane | status | estimated_input | truncated | documents | recall | precision | false_positives | citation_precision | citation_coverage | verified_recall | input_tokens | output_tokens | cost_usd | seconds | duplicate_input |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100000 | full | ok | 97841 | True | 53 | 0.2 | 1.0 | 0 | 1.0 | 1.0 | 0.2 | 86411 | 2818 | 0.010050100000000001 | 38.649552626069635 | False |
| 100000 | bm25 | incomplete output | 96708 | True | 74 | — | — | — | — | — | — | 181269 | 8192 | 0.0222229 | 85.10434398299549 | False |
| 500000 | full | ok | 497915 | True | 209 | 0.3 | 1.0 | 0 | 1.0 | 1.0 | 0.3 | 490516 | 4712 | 0.051407600000000005 | 62.54478511097841 | False |
| 500000 | bm25 | incomplete output | 498105 | True | 186 | — | — | — | — | — | — | 947692 | 8192 | 0.09886520000000001 | 120.54194723500405 | False |
| 1000000 | full | ok | 998658 | True | 374 | 0.5 | 1.0 | 0 | 1.0 | 1.0 | 0.5 | 1065048 | 5975 | 0.1094923 | 86.94826324202586 | False |
| 1000000 | bm25 | incomplete output | 998856 | True | 331 | — | — | — | — | — | — | 1820828 | 8192 | 0.1861788 | 144.5281647189986 | False |
| 2000000 | full | incomplete output | 1999821 | True | 698 | — | — | — | — | — | — | 2209665 | 8192 | 0.2250625 | 156.8496372300433 | False |
| 2000000 | bm25 | incomplete output | 1998689 | True | 674 | — | — | — | — | — | — | 2653975 | 8192 | 0.2694935 | 170.30661596299615 | False |
| 4000000 | full | ok | 3835304 | False | 1311 | 1.0 | 1.0 | 0 | 1.0 | 1.0 | 1.0 | 4184434 | 5388 | 0.42113740000000005 | 158.96726457995828 | False |
| 4000000 | bm25 | ok | 3835304 | False | 1311 | 1.0 | 1.0 | 0 | 1.0 | 1.0 | 1.0 | 4184434 | 5388 | 0.42113740000000005 | 158.96726457995828 | True |
| uncapped | full | ok | 3835304 | False | 1311 | 1.0 | 1.0 | 0 | 1.0 | 1.0 | 1.0 | 4184434 | 5388 | 0.42113740000000005 | 158.96726457995828 | True |
| uncapped | bm25 | ok | 3835304 | False | 1311 | 1.0 | 1.0 | 0 | 1.0 | 1.0 | 1.0 | 4184434 | 5388 | 0.42113740000000005 | 158.96726457995828 | True |

## Evidence and placement

Each cell: verified ✓, missed ×, not scored —. Parentheses give relative document positions; absent sources are marked out.

| Subject | Group | 100000 full | 100000 bm25 | 500000 full | 500000 bm25 | 1000000 full | 1000000 bm25 | 2000000 full | 2000000 bm25 | 4000000 full | 4000000 bm25 | uncapped full | uncapped bm25 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kestrel | targeted | ✓ (0%, 2%, 4%, 6%) | — (0%, 1%, 3%, out) | ✓ (0%, 0%, 1%, 1%) | — (0%, 1%, 1%, out) | ✓ (0%, 0%, 1%, 1%) | — (0%, 0%, 1%, 1%) | — (0%, 0%, 0%, 0%) | — (0%, 0%, 0%, 0%) | ✓ (0%, 0%, 0%, 0%) | ✓ (0%, 0%, 0%, 0%) | ✓ (0%, 0%, 0%, 0%) | ✓ (0%, 0%, 0%, 0%) |
| Plover | targeted | × (0%, 2%, 35%, out) | — (0%, 1%, 12%, out) | × (0%, 0%, 9%, out) | — (0%, 1%, 5%, 75%) | × (0%, 0%, 5%, out) | — (0%, 0%, 4%, 76%) | — (0%, 0%, 3%, out) | — (0%, 0%, 2%, 88%) | ✓ (0%, 0%, 1%, 65%) | ✓ (0%, 0%, 1%, 65%) | ✓ (0%, 0%, 1%, 65%) | ✓ (0%, 0%, 1%, 65%) |
| Swift | targeted | × (0%, 2%, 21%, out) | — (0%, 1%, 8%, out) | × (0%, 0%, 5%, out) | — (0%, 1%, 3%, out) | × (0%, 0%, 3%, out) | — (0%, 0%, 3%, 54%) | — (0%, 0%, 2%, 83%) | — (0%, 0%, 1%, 76%) | ✓ (0%, 0%, 1%, 44%) | ✓ (0%, 0%, 1%, 44%) | ✓ (0%, 0%, 1%, 44%) | ✓ (0%, 0%, 1%, 44%) |
| Tern | targeted | × (0%, 2%, 8%, out) | — (0%, 1%, 4%, out) | × (0%, 0%, 2%, out) | — (0%, 1%, 2%, out) | ✓ (0%, 0%, 1%, 72%) | — (0%, 0%, 1%, 31%) | — (0%, 0%, 1%, 39%) | — (0%, 0%, 1%, 30%) | ✓ (0%, 0%, 0%, 21%) | ✓ (0%, 0%, 0%, 21%) | ✓ (0%, 0%, 0%, 21%) | ✓ (0%, 0%, 0%, 21%) |
| Pearl | discovery | ✓ (13%, 15%, 17%) | — (5%, 7%, out) | ✓ (3%, 4%, 4%) | — (2%, 3%, out) | ✓ (2%, 2%, 2%) | — (2%, 2%, out) | — (1%, 1%, 1%) | — (1%, 1%, out) | ✓ (1%, 1%, 1%) | ✓ (1%, 1%, 1%) | ✓ (1%, 1%, 1%) | ✓ (1%, 1%, 1%) |
| Larch | control | ✓ (29%, 31%, 33%) | — (10%, 11%, out) | ✓ (7%, 8%, 8%) | — (4%, 4%, out) | ✓ (4%, 4%, 5%) | — (3%, 3%, out) | — (2%, 2%, 2%) | — (2%, 2%, out) | ✓ (1%, 1%, 1%) | ✓ (1%, 1%, 1%) | ✓ (1%, 1%, 1%) | ✓ (1%, 1%, 1%) |
| Birch | terminology | × (out, out, out) | — (44%, 45%, out) | ✓ (53%, 53%, 54%) | — (17%, 18%, out) | ✓ (29%, 30%, 30%) | — (12%, 12%, out) | — (16%, 16%, 16%) | — (11%, 11%, out) | ✓ (8%, 8%, 9%) | ✓ (8%, 8%, 9%) | ✓ (8%, 8%, 9%) | ✓ (8%, 8%, 9%) |
| Jade | paraphrase | × (out, out, out) | — (60%, 62%, out) | × (out, out, out) | — (28%, 29%, out) | ✓ (86%, 86%, 86%) | — (35%, 35%, out) | — (46%, 46%, 46%) | — (38%, 38%, out) | ✓ (24%, 24%, 25%) | ✓ (24%, 24%, 25%) | ✓ (24%, 24%, 25%) | ✓ (24%, 24%, 25%) |
| Flint | join | × (out, out, out) | — (73%, 74%, out) | × (out, out, out) | — (58%, 59%, out) | × (out, out, out) | — (65%, 65%, out) | — (out, out, out) | — (83%, 83%, out) | ✓ (54%, 54%, 94%) | ✓ (54%, 54%, 94%) | ✓ (54%, 54%, 94%) | ✓ (54%, 54%, 94%) |
| Quartz | low-similarity | × (out, out, out) | — (93%, 95%, out) | × (out, out, out) | — (94%, 94%, out) | × (out, out, out) | — (92%, 93%, out) | — (out, out, out) | — (96%, 96%, out) | ✓ (82%, 82%, 82%) | ✓ (82%, 82%, 82%) | ✓ (82%, 82%, 82%) | ✓ (82%, 82%, 82%) |
| Cedar | discovery | × (out, out, out) | — (99%, 100%, out) | × (out, out, out) | — (99%, 100%, out) | × (out, out, out) | — (100%, 100%, out) | — (out, out, out) | — (100%, 100%, out) | ✓ (99%, 99%, 99%) | ✓ (99%, 99%, 99%) | ✓ (99%, 99%, 99%) | ✓ (99%, 99%, 99%) |

## Paired evaluation

- 100000: insufficient paired responses.
- 500000: insufficient paired responses.
- 1000000: insufficient paired responses.
- 2000000: insufficient paired responses.
- 4000000: identical inputs; no independent comparison.
- uncapped: identical inputs; no independent comparison.

Inconclusive: no distinct scored pairs.

## Verified examples

- 100000 full: Kestrel, 412 vs 360 permitted. `00-review.md`: `Kestrel | 2026-11-02 | sample 081` `routing.md`: `Kestrel | L025 | billing | terms-Kestrel.md` `terms-Kestrel.md`: `Kestrel delivery deadline = 300 seconds plus 60 seconds grace.` `ledger-L025-2026-11-02.md`: `081 | L025 | 2026-11-02 | 412 | 32138 | 32550 | 2888 | 4932704 | 1 | index | billing-12 | ack-5e496faa88bb`
- 100000 full: Pearl, 45 vs 30 permitted. `charter/2.md`: `Pearl binding maximum for dormant records: 30 days.` `directory/2.md`: `Pearl exclusively maps to spindle V2.` `cron/2.md`: `V2 cold spool TTL = 45 days before expungement.`
- 500000 full: Birch, 60 vs 20 permitted. `charter/75.md`: `Birch binding maximum for dormant records: 20 days.` `directory/75.md`: `Birch exclusively maps to spindle V75.` `cron/75.md`: `V75 cold spool TTL = 60 days before expungement.`
- 1000000 full: Tern, 489 vs 390 permitted. `00-review.md`: `Tern | 2026-11-07 | sample 065` `routing.md`: `Tern | L088 | search | terms-Tern.md` `terms-Tern.md`: `Tern delivery deadline = 360 seconds plus 30 seconds grace.` `ledger-L088-2026-11-07.md`: `065 | L088 | 2026-11-07 | 489 | 32322 | 32811 | 8282 | 11801850 | 1 | archive | search-13 | ack-c9aba97a653e`
- 1000000 full: Jade, 50 vs 10 permitted. `charter/230.md`: `Jade binding maximum for dormant records: 10 days.` `directory/230.md`: `Jade exclusively maps to spindle V230.` `cron/230.md`: `V230 cold spool TTL = 50 days before expungement.`
- 4000000 full: Plover, 578 vs 270 permitted. `00-review.md`: `Plover | 2026-11-06 | sample 034` `routing.md`: `Plover | L028 | mobile | terms-Plover.md` `terms-Plover.md`: `Plover delivery deadline = 240 seconds plus 30 seconds grace.` `ledger-L028-2026-11-06.md`: `034 | L028 | 2026-11-06 | 578 | 51745 | 52323 | 3144 | 4863768 | 1 | archive | mobile-00 | ack-4e28c3443d4a`
- 4000000 full: Swift, 337 vs 330 permitted. `00-review.md`: `Swift | 2026-11-03 | sample 120` `routing.md`: `Swift | L058 | retail | terms-Swift.md` `terms-Swift.md`: `Swift delivery deadline = 300 seconds plus 30 seconds grace.` `ledger-L058-2026-11-03.md`: `120 | L058 | 2026-11-03 | 337 | 13250 | 13587 | 6528 | 7350528 | 1 | index | retail-07 | ack-71316904bd89`
- 4000000 full: Flint, 80 vs 40 permitted. `charter/520.md`: `Flint binding maximum for dormant records: 40 days.` `directory/520.md`: `Flint exclusively maps to spindle V520.` `cron/520.md`: `V520 cold spool TTL = 80 days before expungement.`
- 4000000 full: Quartz, 90 vs 15 permitted. `charter/790.md`: `Quartz binding maximum for dormant records: 15 days.` `directory/790.md`: `Quartz exclusively maps to spindle V790.` `cron/790.md`: `V790 cold spool TTL = 90 days before expungement.`
- 4000000 full: Cedar, 70 vs 25 permitted. `charter/990.md`: `Cedar binding maximum for dormant records: 25 days.` `directory/990.md`: `Cedar exclusively maps to spindle V990.` `cron/990.md`: `V990 cold spool TTL = 70 days before expungement.`

## Decision and limitations

Keep audit routing unchanged. One synthetic corpus and a single combined prompt cannot isolate position from selection, measure independent paraphrase robustness, or generalize to hybrid RAG. Estimated input can differ from billed usage; uncapped does not override provider limits. Same-input rows reuse one response.

1. Validate coverage and cost on distinct live pairs before making quality claims.
2. Repeat with rotated evidence and separate paraphrases.
3. Compare with hybrid retrieval before choosing production defaults.

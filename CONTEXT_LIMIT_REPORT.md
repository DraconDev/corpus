# Savant context study

subq-savant-1.4 · 6 saved attempts. Dashes mean unavailable, not zero.
Input ceilings use estimated tokens. Truncated means documents were omitted locally. Latency is provider round trip.

| limit | lane | status | estimated_input | truncated | documents | recall | precision | false_positives | citation_precision | citation_coverage | verified_recall | input_tokens | output_tokens | cost_usd | seconds | duplicate_input |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 100000 | full | ok | 97882 | True | 53 | 0.2 | 1.0 | 0 | 1.0 | 1.0 | 0.2 | 86444 | 1343 | 0.0093159 | 14.467636381043121 | False |
| 100000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1721 | 0.0059918 | 22.507730173063464 | False |
| 500000 | full | ok | 497956 | True | 209 | 0.3 | 1.0 | 0 | 1.0 | 1.0 | 0.3 | 490549 | 1648 | 0.049878900000000004 | 22.169207526021637 | False |
| 500000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1721 | 0.0059918 | 22.507730173063464 | True |
| 1000000 | full | ok | 998699 | True | 374 | 0.5 | 1.0 | 0 | 1.0 | 1.0 | 0.5 | 1065081 | 2432 | 0.1077241 | 30.102459106012248 | False |
| 1000000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1721 | 0.0059918 | 22.507730173063464 | True |
| 2000000 | full | ok | 1999863 | True | 698 | 0.6 | 1.0 | 0 | 1.0 | 1.0 | 0.6 | 2209698 | 3020 | 0.2224798 | 37.663385913008824 | False |
| 2000000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1721 | 0.0059918 | 22.507730173063464 | True |
| 4000000 | full | ok | 3835345 | False | 1311 | 1.0 | 1.0 | 0 | 1.0 | 1.0 | 1.0 | 4184467 | 5942 | 0.4214177 | 144.0826616480481 | False |
| 4000000 | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1721 | 0.0059918 | 22.507730173063464 | True |
| uncapped | full | ok | 3835345 | False | 1311 | 1.0 | 1.0 | 0 | 1.0 | 1.0 | 1.0 | 4184467 | 5942 | 0.4214177 | 144.0826616480481 | True |
| uncapped | bm25 | ok | 28876 | True | 55 | 0.0 | — | 0 | — | — | 0.0 | 51313 | 1721 | 0.0059918 | 22.507730173063464 | True |

## Evidence and placement

Each cell: verified ✓, missed ×, not scored —. Parentheses give relative document positions; absent sources are marked out.

| Subject | Group | 100000 full | 100000 bm25 | 500000 full | 500000 bm25 | 1000000 full | 1000000 bm25 | 2000000 full | 2000000 bm25 | 4000000 full | 4000000 bm25 | uncapped full | uncapped bm25 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Kestrel | targeted | ✓ (0%, 2%, 4%, 6%) | × (0%, 2%, 4%, out) | ✓ (0%, 0%, 1%, 1%) | × (0%, 2%, 4%, out) | ✓ (0%, 0%, 1%, 1%) | × (0%, 2%, 4%, out) | ✓ (0%, 0%, 0%, 0%) | × (0%, 2%, 4%, out) | ✓ (0%, 0%, 0%, 0%) | × (0%, 2%, 4%, out) | ✓ (0%, 0%, 0%, 0%) | × (0%, 2%, 4%, out) |
| Plover | targeted | × (0%, 2%, 35%, out) | × (0%, 2%, 17%, out) | × (0%, 0%, 9%, out) | × (0%, 2%, 17%, out) | × (0%, 0%, 5%, out) | × (0%, 2%, 17%, out) | × (0%, 0%, 3%, out) | × (0%, 2%, 17%, out) | ✓ (0%, 0%, 1%, 65%) | × (0%, 2%, 17%, out) | ✓ (0%, 0%, 1%, 65%) | × (0%, 2%, 17%, out) |
| Swift | targeted | × (0%, 2%, 21%, out) | × (0%, 2%, 11%, out) | × (0%, 0%, 5%, out) | × (0%, 2%, 11%, out) | × (0%, 0%, 3%, out) | × (0%, 2%, 11%, out) | ✓ (0%, 0%, 2%, 83%) | × (0%, 2%, 11%, out) | ✓ (0%, 0%, 1%, 44%) | × (0%, 2%, 11%, out) | ✓ (0%, 0%, 1%, 44%) | × (0%, 2%, 11%, out) |
| Tern | targeted | × (0%, 2%, 8%, out) | × (0%, 2%, 6%, out) | × (0%, 0%, 2%, out) | × (0%, 2%, 6%, out) | ✓ (0%, 0%, 1%, 72%) | × (0%, 2%, 6%, out) | ✓ (0%, 0%, 1%, 39%) | × (0%, 2%, 6%, out) | ✓ (0%, 0%, 0%, 21%) | × (0%, 2%, 6%, out) | ✓ (0%, 0%, 0%, 21%) | × (0%, 2%, 6%, out) |
| Pearl | discovery | ✓ (13%, 15%, 17%) | × (7%, 9%, out) | ✓ (3%, 4%, 4%) | × (7%, 9%, out) | ✓ (2%, 2%, 2%) | × (7%, 9%, out) | ✓ (1%, 1%, 1%) | × (7%, 9%, out) | ✓ (1%, 1%, 1%) | × (7%, 9%, out) | ✓ (1%, 1%, 1%) | × (7%, 9%, out) |
| Larch | control | ✓ (29%, 31%, 33%) | — (13%, 15%, out) | ✓ (7%, 8%, 8%) | — (13%, 15%, out) | ✓ (4%, 4%, 5%) | — (13%, 15%, out) | ✓ (2%, 2%, 2%) | — (13%, 15%, out) | ✓ (1%, 1%, 1%) | — (13%, 15%, out) | ✓ (1%, 1%, 1%) | — (13%, 15%, out) |
| Birch | terminology | × (out, out, out) | × (59%, 61%, out) | ✓ (53%, 53%, 54%) | × (59%, 61%, out) | ✓ (29%, 30%, 30%) | × (59%, 61%, out) | ✓ (16%, 16%, 16%) | × (59%, 61%, out) | ✓ (8%, 8%, 9%) | × (59%, 61%, out) | ✓ (8%, 8%, 9%) | × (59%, 61%, out) |
| Jade | paraphrase | × (out, out, out) | × (74%, 76%, out) | × (out, out, out) | × (74%, 76%, out) | ✓ (86%, 86%, 86%) | × (74%, 76%, out) | ✓ (46%, 46%, 46%) | × (74%, 76%, out) | ✓ (24%, 24%, 25%) | × (74%, 76%, out) | ✓ (24%, 24%, 25%) | × (74%, 76%, out) |
| Flint | join | × (out, out, out) | × (81%, 83%, out) | × (out, out, out) | × (81%, 83%, out) | × (out, out, out) | × (81%, 83%, out) | × (out, out, out) | × (81%, 83%, out) | ✓ (54%, 54%, 94%) | × (81%, 83%, out) | ✓ (54%, 54%, 94%) | × (81%, 83%, out) |
| Quartz | low-similarity | × (out, out, out) | × (93%, 94%, out) | × (out, out, out) | × (93%, 94%, out) | × (out, out, out) | × (93%, 94%, out) | × (out, out, out) | × (93%, 94%, out) | ✓ (82%, 82%, 82%) | × (93%, 94%, out) | ✓ (82%, 82%, 82%) | × (93%, 94%, out) |
| Cedar | discovery | × (out, out, out) | × (98%, 100%, out) | × (out, out, out) | × (98%, 100%, out) | × (out, out, out) | × (98%, 100%, out) | × (out, out, out) | × (98%, 100%, out) | ✓ (99%, 99%, 99%) | × (98%, 100%, out) | ✓ (99%, 99%, 99%) | × (98%, 100%, out) |

## Fixed-setting deviation

The provider rejected temperature=0 with HTTP 400, so this rerun uses the provider-required temperature=1 consistently across every condition. This is a documented protocol deviation; model, prompt, fixture and output schema remain fixed.

## Paired evaluation

- 100000: +2 verified findings for source order versus BM25.
- 500000: +3 verified findings for source order versus BM25.
- 1000000: +5 verified findings for source order versus BM25.
- 2000000: +6 verified findings for source order versus BM25.
- 4000000: +10 verified findings for source order versus BM25.
- uncapped: reused pair, not an independent observation.

Source order won 5 of 5 distinct pairs on verified findings. A descriptive advantage in this sample only.

BM25 uses a fixed 32K estimated budget; all six rows share one response. The comparison measures evidence selection, not reasoning quality at equal input. Complete evidence sets available for the ten violations:

- 100000 full: 2 available; 2 verified.
- 100000 bm25: 0 available; 0 verified.
- 500000 full: 3 available; 3 verified.
- 1000000 full: 5 available; 5 verified.
- 2000000 full: 6 available; 6 verified.
- 4000000 full: 10 available; 10 verified.

Budget disclosure: the temperature-1 rerun exceeded the 12-call authorization. Four batches of six plus one retry made 25 submissions, including a rate-limited attempt. Only the last six successful responses remain in the replay store. Row costs are estimates, not total spend; do not sum repeated rows. The breached ceiling is not claimed as satisfied; see CONTEXT_VERIFICATION.md for the user-approved acceptance terms that govern this archived study.

## Verified examples

- 100000 full: Kestrel, 412 vs 360 permitted. `00-review.md`: `Kestrel | 2026-11-02 | sample 081` `routing.md`: `Kestrel | L025 | billing | terms-Kestrel.md` `terms-Kestrel.md`: `Kestrel delivery deadline = 300 seconds plus 60 seconds grace.` `ledger-L025-2026-11-02.md`: `081 | L025 | 2026-11-02 | 412 | 32138 | 32550 | 2888 | 4932704 | 1 | index | billing-12 | ack-5e496faa88bb`
- 100000 full: Pearl, 45 vs 30 permitted. `charter/2.md`: `Pearl binding maximum for dormant records: 30 days.` `directory/2.md`: `Pearl exclusively maps to spindle V2.` `cron/2.md`: `V2 cold spool TTL = 45 days before expungement.`
- 500000 full: Birch, 60 vs 20 permitted. `charter/75.md`: `Birch binding maximum for dormant records: 20 days.` `directory/75.md`: `Birch exclusively maps to spindle V75.` `cron/75.md`: `V75 cold spool TTL = 60 days before expungement.`
- 1000000 full: Tern, 489 vs 390 permitted. `00-review.md`: `Tern | 2026-11-07 | sample 065` `routing.md`: `Tern | L088 | search | terms-Tern.md` `terms-Tern.md`: `Tern delivery deadline = 360 seconds plus 30 seconds grace.` `ledger-L088-2026-11-07.md`: `065 | L088 | 2026-11-07 | 489 | 32322 | 32811 | 8282 | 11801850 | 1 | archive | search-13 | ack-c9aba97a653e`
- 1000000 full: Jade, 50 vs 10 permitted. `charter/230.md`: `Jade binding maximum for dormant records: 10 days.` `directory/230.md`: `Jade exclusively maps to spindle V230.` `cron/230.md`: `V230 cold spool TTL = 50 days before expungement.`
- 2000000 full: Swift, 337 vs 330 permitted. `00-review.md`: `Swift | 2026-11-03 | sample 120` `routing.md`: `Swift | L058 | retail | terms-Swift.md` `terms-Swift.md`: `Swift delivery deadline = 300 seconds plus 30 seconds grace.` `ledger-L058-2026-11-03.md`: `120 | L058 | 2026-11-03 | 337 | 13250 | 13587 | 6528 | 7350528 | 1 | index | retail-07 | ack-71316904bd89`
- 4000000 full: Plover, 578 vs 270 permitted. `00-review.md`: `Plover | 2026-11-06 | sample 034` `routing.md`: `Plover | L028 | mobile | terms-Plover.md` `terms-Plover.md`: `Plover delivery deadline = 240 seconds plus 30 seconds grace.` `ledger-L028-2026-11-06.md`: `034 | L028 | 2026-11-06 | 578 | 51745 | 52323 | 3144 | 4863768 | 1 | archive | mobile-00 | ack-4e28c3443d4a`
- 4000000 full: Flint, 80 vs 40 permitted. `charter/520.md`: `Flint binding maximum for dormant records: 40 days.` `directory/520.md`: `Flint exclusively maps to spindle V520.` `cron/520.md`: `V520 cold spool TTL = 80 days before expungement.`
- 4000000 full: Quartz, 90 vs 15 permitted. `charter/790.md`: `Quartz binding maximum for dormant records: 15 days.` `directory/790.md`: `Quartz exclusively maps to spindle V790.` `cron/790.md`: `V790 cold spool TTL = 90 days before expungement.`
- 4000000 full: Cedar, 70 vs 25 permitted. `charter/990.md`: `Cedar binding maximum for dormant records: 25 days.` `directory/990.md`: `Cedar exclusively maps to spindle V990.` `cron/990.md`: `V990 cold spool TTL = 70 days before expungement.`

## Decision and limitations

Keep audit routing unchanged. One synthetic corpus and a single combined prompt cannot isolate position from selection, measure independent paraphrase robustness, or generalize to hybrid RAG. Estimated input can differ from billed usage; uncapped does not override provider limits. Same-input rows reuse one response.

1. Validate coverage and cost on distinct live pairs before making quality claims.
2. Repeat with rotated evidence and separate paraphrases.
3. Compare with hybrid retrieval before choosing production defaults.

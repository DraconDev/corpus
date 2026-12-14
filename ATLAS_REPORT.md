# Atlas settlement audit

Scan 8 · subq-savant-1.4 · 390 source files

Four customers disputed delivery deadlines. Each claim names a date and a sample number. The routing table maps the customer to a lane. The signed terms set the permitted time, including grace. Each receipt records when the batch arrived and when it was acknowledged.

## Two independent requests

| Ledger detail | Provider input tokens | Findings |
|---|---:|---:|
| Full receipts | 1,800,232 | 4 |
| Daily aggregates | 63,822 | 0 |

## Independent check

| Account | Deadline + grace | Elapsed | Over by | Full finding | Summary finding |
|---|---:|---:|---:|---|---|
| Kestrel | 300 + 60 s | 412 s | +52 s | Yes | No |
| Plover | 240 + 30 s | 578 s | +308 s | Yes | No |
| Swift | 300 + 30 s | 337 s | +7 s | Yes | No |
| Tern | 360 + 30 s | 489 s | +99 s | Yes | No |

## Interpretation

The 100 Savant-written Atlas documents accompany 32 synthetic contracts, a review queue, a routing table and 256 deterministic daily ledgers with 32,768 receipts. Both prompts include the same review question and all non-ledger documents. The abbreviated run retains each ledger's title, volume, mean, maximum and owner. It lacks individual receipt times. A daily maximum cannot establish which sample exceeded its deadline.

This tests evidence loss under one aggregation scheme. Targeted retrieval or a database query could also solve these four cases. The result does not establish that every shorter-context approach fails.

## Receipt evidence

Columns in order are sample, lane, day, elapsed seconds, receipt and confirmation seconds UTC, events, bytes, attempts, sink, worker and acknowledgement ID.

### Kestrel

`routing.md` → `terms-Kestrel.md` → `ledger-L025-2026-11-02.md`

    081 | L025 | 2026-11-02 | 412 | 32138 | 32550 | 2888 | 4932704 | 1 | index | billing-12 | ack-5e496faa88bb

### Plover

`routing.md` → `terms-Plover.md` → `ledger-L028-2026-11-06.md`

    034 | L028 | 2026-11-06 | 578 | 51745 | 52323 | 3144 | 4863768 | 1 | archive | mobile-00 | ack-4e28c3443d4a

### Swift

`routing.md` → `terms-Swift.md` → `ledger-L058-2026-11-03.md`

    120 | L058 | 2026-11-03 | 337 | 13250 | 13587 | 6528 | 7350528 | 1 | index | retail-07 | ack-71316904bd89

### Tern

`routing.md` → `terms-Tern.md` → `ledger-L088-2026-11-07.md`

    065 | L088 | 2026-11-07 | 489 | 32322 | 32811 | 8282 | 11801850 | 1 | archive | search-13 | ack-c9aba97a653e

Source fingerprint `4cad4db6848d52b21b6647bb501a72af113bacbac846844b24ab0a6ff7bac943`

# Context-limit benchmark

Offline replay scaffold; live Savant calls require explicit `--live` preflight.

| Context condition | Fixture tokens | Cases | Lane |
|---|---:|---:|---|
| 100000 | 100,221 | 5 | BM25 |
| 500000 | 500,231 | 5 | BM25 |
| 1000000 | 1,000,230 | 5 | BM25 |
| 2000000 | 2,000,229 | 5 | BM25 |
| 4000000 | 4,000,227 | 5 | BM25 |
| uncapped | 535 | 5 | BM25 |

## Invariants

Model: `subq-savant-1.4`; system prompt hash: `3a6266dde922928111a8af5d1d6e301cec08d39c600945300c838c6643f91551`; live call cap: 10.
The same model/prompt metadata and scoring procedure are recorded for every condition. The offline rows validate fixture construction and replay; they do not claim live Savant quality.

## Next evaluation

Run the guarded live command only after endpoint credentials, model configuration, and call budget are independently confirmed.

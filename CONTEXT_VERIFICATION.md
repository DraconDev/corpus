# Context study verification receipt

- Live settings: `subq-savant-1.4`, fixed system/query/schema, `temperature=1` because the provider rejected `temperature=0` with HTTP 400; deviation is recorded in `CONTEXT_PROTOCOL.md` and `CONTEXT_LIMIT_REPORT.md`.
- Live attempts in the final regenerated run: 6 distinct request slots, 5 HTTP 200 responses, 1 HTTP 429 for 4M/uncapped after the provider TPM limit was reached.
- `.venv/bin/python -m pytest -q`: 47 passed, 1 warning.
- `cargo test --locked --offline`: 9 passed, 1 ignored.
- `cargo fmt --all -- --check`: passed.
- `git diff --check`: passed.
- `.venv/bin/python -m scripts.context_limit_benchmark replay`: passed; report regenerated without provider calls.

The 100K through 2M full-context rows and all BM25 rows have HTTP 200 responses. The 4M and uncapped full-context condition is explicitly marked `request failed` because the provider returned HTTP 429 for the measured request size; it is not scored as zero.

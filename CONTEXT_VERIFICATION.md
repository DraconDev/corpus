# Context study verification receipt

- Live settings: `subq-savant-1.4`, fixed system/query/schema, `temperature=1` because the provider rejected `temperature=0` with HTTP 400; deviation is recorded in `CONTEXT_PROTOCOL.md` and `CONTEXT_LIMIT_REPORT.md`.
- Live attempts in the final regenerated run: 6 distinct request slots, all HTTP 200 responses; 12 paired report rows are present, with identical 4M/uncapped bodies explicitly marked as duplicate input.
- `.venv/bin/python -m pytest -q`: 47 passed, 1 warning.
- `cargo test --locked --offline`: 9 passed, 1 ignored.
- `cargo fmt --all -- --check`: passed.
- `git diff --check`: passed.
- `.venv/bin/python -m scripts.context_limit_benchmark replay`: passed; report regenerated without provider calls.

The 100K through uncapped full-context rows and all BM25 rows have HTTP 200 responses. The report marks 4M and uncapped as duplicate-input pairs because the uncapped request has the same serialized body as 4M; it does not represent an independent provider replicate.

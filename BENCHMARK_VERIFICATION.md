# Benchmark verification receipt

These commands were run from the repository root after generating `BENCHMARK_REPORT.md`.

```text
$ .venv/bin/python -m pytest -q
44 passed, 0 failed, 1 warning

$ cargo test --locked --offline
9 passed, 1 ignored, 0 failed

$ cargo fmt --all -- --check
passed

$ git diff --check
passed
```

The benchmark itself was regenerated with:

```text
$ PYTHONPATH=src .venv/bin/python scripts/rag_benchmark.py --output BENCHMARK_REPORT.md --top-k 3
5 cases generated: settlement, hidden, low-similarity, hidden-paraphrase, control; retrieval uses BM25 term-frequency/IDF/length normalization
```

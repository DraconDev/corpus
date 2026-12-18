# Demo corpora

Two committed corpora, no generator required.

## `atlas-work-graph/`

2,327 Markdown records, about **3.05M estimated tokens** — the whole point of the demo: one scan reads the entire work graph in a single pass. It contains three real cross-document contradictions:

- a customer call quoting a **60-day retention window** against a **30-day policy**;
- a regional-failover runbook naming `eu-west-1` as a **write promotion target** while the baseline keeps it a **read replica**;
- an SDK example allowing **12,000 events per request** against the **10,000** platform limit.

Run it with:

```bash
cargo run --bin corpus-launcher -- --demo
```

Open `http://127.0.0.1:8787`, the **Atlas heavy demo** project opens automatically, and **Run audit** returns those three contradictions with citations on both sides. `--demo` uses the deterministic offline analyzer, so it makes no network calls and needs no API key.

Rebuilding or extending the corpus is optional and separate from the demo:

```bash
python3 scripts/build_mega_corpus.py --target-tokens 3000000 --output demo/atlas-work-graph
```

## `port-mismatch/`

Three small files (`README.md`, `config.yaml`, `src/service.py`) where the documented port disagrees with the configuration. Use it to show a scan of something small enough to read in full, and it is the fixture several Rust tests pack.

Select it from **Samples → Demo files**, or ask from the terminal:

```bash
cargo run --bin corpus-launcher -- --smoke demo/port-mismatch
```

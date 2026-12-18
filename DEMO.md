# Corpus demo runbook

## Offline demo

Nothing to generate: the demo corpus is committed under `demo/`. This path needs no API key and exercises the browser, packer, background job, report, citations, and rescan storage.

1. With Rust and Cargo installed, run `cargo run --bin corpus-launcher -- --demo`.
2. Open `http://127.0.0.1:8787` (or set `CORPUS_PORT=8799` if the regular app is already running). The **Atlas heavy demo** project opens automatically with about 3.05M estimated tokens across 2,327 records. Loading the preview does not start an audit.
3. Choose **Run audit**. The offline analyzer returns three contradictions that exist in the packed corpus: a 60-day customer promise against the 30-day policy, a failover runbook that names `eu-west-1` as a write promotion target while the baseline keeps it a read replica, and an SDK example allowing 12,000 events per request against the 10,000 platform limit. Every evidence line quotes text from the cited records, so each citation opens a document that really says that.
4. Choose **Overview** to leave the project. The sidebar lets you return. Pass `CORPUS_DB` to keep demo scans in a separate database.

`--demo` selects the deterministic offline analyzer. Without it, a configured `SUBQ_API_KEY` sends the same pack to the provider for a live scan.

For the smaller port contradiction, select **Samples → Demo files** (the committed `demo/port-mismatch/` folder) and run an audit. The terminal equivalent is `cargo run --bin corpus-launcher -- --smoke demo/port-mismatch`.

## Live provider demo

1. Set `SUBQ_API_KEY` in the shell without committing it, or use the Pi key file.
2. Start the app with `cargo run --bin corpus-launcher -- --port 8787` (or `./run.sh`).
3. Open the browser and select `demo/port-mismatch`, or run the committed 3M corpus through the auto-opening demo project.
4. Run one analysis and show the cited findings.
5. Change a source file, run the scan again, and show the file and finding comparison.

The terminal equivalent is `SUBQ_API_KEY=... uv run corpus-smoke demo`.

The credentialed smoke test was verified against the configured Pi/SubQ key source. The key is read at runtime and is not stored in this repository.

## Other modes

- Choose `Repository` for source trees.
- Choose `Mail export` for `.eml`, `.mbox`, or `.mailbox` folders.
- Choose `Documents` for text, markdown, PDF, and DOCX files.

Corpus reads the selected source and stores scan artifacts in its local application data directory. It does not edit the selected source directory.

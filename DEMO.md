# Corpus demo runbook

## Offline demo

This path needs no API key and exercises the browser, packer, background job, report, citations, and rescan storage.

1. With Rust, Cargo and Python 3 installed, run `./demo.sh`. The local generator reuses existing Atlas records and fills in missing files up to roughly three million estimated tokens. It can build from the bundled policy alone.
2. Open `http://127.0.0.1:8787` or set `CORPUS_PORT=8799` before launch if the regular app is running. The Atlas heavy demo project opens automatically with about 3.05M estimated tokens across 2,327 records. Loading the preview does not start an audit.
3. Choose **Run audit**. The offline analyzer returns three contradictions that exist in the packed corpus: a 60-day customer promise against the 30-day policy, a failover runbook that names `eu-west-1` as a write promotion target while the baseline keeps it a read replica, and an SDK example allowing 12,000 events per request against the 10,000 platform limit. Every evidence line quotes text from the cited records, so each citation opens a document that really says that.
4. Choose **Overview** to leave the project. The sidebar lets you return. The demo uses a separate local database unless you set `CORPUS_DB`.

For the smaller port contradiction, select **Samples → Demo files** and run an audit. Try it from the terminal with `CORPUS_ANALYZER=fixture cargo run --bin corpus-launcher -- --smoke demo`.

## Savant demo

1. Set `SUBQ_API_KEY` in the shell without committing it, or use the Pi key file.
2. Start the app with `./run.sh`.
3. Open the browser and select `demo/`.
4. Run one analysis and show the cited findings.
5. Change a source file, run the scan again, and show the file and finding comparison.

The terminal equivalent is `SUBQ_API_KEY=... uv run corpus-smoke demo`.

The credentialed smoke test was verified against the configured Pi/SubQ key source. The key is read at runtime and is not stored in this repository.

## Other modes

- Choose `Repository` for source trees.
- Choose `Mail export` for `.eml`, `.mbox`, or `.mailbox` folders.
- Choose `Documents` for text, markdown, PDF, and DOCX files.

Corpus reads the selected source and stores scan artifacts in its local application data directory. It does not edit the selected source directory.

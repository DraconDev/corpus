# Corpus demo runbook

## Offline demo

This path needs no API key and exercises the browser, packer, background job, report, citations, and rescan storage.

1. With Rust, Cargo and Python 3 installed, run `./demo.sh`. The local generator reuses existing Atlas records and fills in missing files up to roughly three million estimated tokens. It can build from the bundled policy alone.
2. Open `http://127.0.0.1:8787` or set `CORPUS_PORT=8799` before launch if the regular app is running. The Atlas heavy demo project opens automatically. Loading the preview does not start an audit.
3. Choose **Run audit**. The offline analyzer uses a deterministic rule to flag a 60-day customer promise against the 30-day policy. Open both citations to inspect the source records.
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

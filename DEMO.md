# Corpus demo runbook

## Offline demo

This path needs no API key and exercises the browser, packer, background job, report, citations, and rescan storage.

1. Install dependencies with `uv sync`.
2. Start the app with `CORPUS_ANALYZER=fixture uv run corpus`.
3. Open `http://127.0.0.1:8000`.
4. Select the `demo/` directory and choose `Documents`.
5. Preview the corpus, then start analysis.
6. Show the high-severity port contradiction across `README.md`, `config.yaml`, and `src/service.py`.

The same result is available from the terminal with `CORPUS_ANALYZER=fixture uv run corpus-smoke demo`.

## Savant demo

1. Set `SUBQ_API_KEY` in the shell without committing it.
2. Start the app with `SUBQ_API_KEY=... uv run corpus`.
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

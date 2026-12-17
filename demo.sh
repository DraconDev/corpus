#!/usr/bin/env bash
set -euo pipefail

export CORPUS_ANALYZER=fixture
export CORPUS_DEMO_PROJECT=1
# Keep offline fixture history separate from live scans unless the caller
# explicitly supplies a database for an integration test.
export CORPUS_DB="${CORPUS_DB:-${XDG_STATE_HOME:-$HOME/.local/state}/corpus/demo-scans.sqlite3}"
exec cargo run --quiet --bin corpus-launcher -- --host "${CORPUS_HOST:-127.0.0.1}" --port "${CORPUS_PORT:-8787}"

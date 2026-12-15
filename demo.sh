#!/usr/bin/env bash
set -euo pipefail

export CORPUS_ANALYZER=fixture
exec cargo run --quiet --bin corpus-launcher -- --host "${CORPUS_HOST:-127.0.0.1}" --port "${CORPUS_PORT:-8787}"

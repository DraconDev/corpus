#!/usr/bin/env bash
set -euo pipefail

exec CORPUS_ANALYZER=fixture uv run corpus --host "${CORPUS_HOST:-127.0.0.1}" --port "${CORPUS_PORT:-8000}"

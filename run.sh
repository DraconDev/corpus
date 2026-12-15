#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${SUBQ_API_KEY:-}" && -r "${HOME}/.config/subq/key" ]]; then
  export SUBQ_API_KEY="$(cat "${HOME}/.config/subq/key")"
fi

exec cargo run --quiet --bin corpus-launcher -- --host "${CORPUS_HOST:-127.0.0.1}" --port "${CORPUS_PORT:-8787}"

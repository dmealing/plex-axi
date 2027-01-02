#!/usr/bin/env bash
# Run the pinned Blood compiler in blood/.toolchain/ with isolated home, store, and caches.
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
eval "$("$script_dir/fetch-toolchain.sh" --print-env)"
export BLOOD_CC BLOOD_HOME BLOOD_CACHE_DIR BLOOD_PKG_CACHE BLOOD_JOBS
export BLOOD_TOOLCHAIN=local
case "${1:-}" in
  pkg|guide|toolchain|cache|update|new|--version|-V|--help|--help-all)
    exec "$BLOOD_BIN" "$@"
    ;;
  *)
    exec "$BLOOD_BIN" --db "$BLOOD_DB" "$@"
    ;;
esac

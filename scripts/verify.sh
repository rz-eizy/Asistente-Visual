#!/usr/bin/env bash
set -euo pipefail

PHASE="${1:-p00}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
fi

RUFF_BIN="${RUFF_BIN:-ruff}"
if [[ -x "$ROOT_DIR/.venv/bin/ruff" ]]; then
  RUFF_BIN="$ROOT_DIR/.venv/bin/ruff"
fi

case "$PHASE" in
  p00)
    echo "[verify] phase=p00"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] python import"
    "$PYTHON_BIN" -c "import dms_visual_agent; print('import_ok')"
    echo "[verify] p00 OK"
    ;;
  *)
    echo "verify.sh: unsupported phase '$PHASE' (implemented phases: p00)" >&2
    exit 2
    ;;
esac

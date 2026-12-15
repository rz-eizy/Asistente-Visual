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
  p01)
    echo "[verify] phase=p01"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest tests/test_config.py"
    "$PYTHON_BIN" -m pytest tests/test_config.py
    echo "[verify] invalid config produces readable error"
    "$PYTHON_BIN" - <<'PY'
from dms_visual_agent.config import ConfigError, default_config, validate_config

cfg = default_config()
cfg["backend"] = "unknown"
try:
    validate_config(cfg)
except ConfigError as exc:
    print(f"readable_error:{exc}")
    raise SystemExit(0)
raise SystemExit("expected ConfigError")
PY
    echo "[verify] example config validates"
    "$PYTHON_BIN" - <<'PY'
import json
from pathlib import Path
from dms_visual_agent.config import validate_config

data = json.loads(Path("examples/config.example.json").read_text(encoding="utf-8"))
validate_config(data)
print("example_config_ok")
PY
    echo "[verify] p01 OK"
    ;;
  *)
    echo "verify.sh: unsupported phase '$PHASE' (implemented phases: p00, p01)" >&2
    exit 2
    ;;
esac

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
  p02)
    echo "[verify] phase=p02"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest tests/test_state.py"
    "$PYTHON_BIN" -m pytest tests/test_state.py
    echo "[verify] atomic write in XDG runtime dir"
    "$PYTHON_BIN" - <<'PY'
import json, os, tempfile
from pathlib import Path
from dms_visual_agent.state import default_state, save_state_atomic, default_state_path

with tempfile.TemporaryDirectory() as td:
    os.environ["XDG_RUNTIME_DIR"] = td
    p = default_state_path()
    st = default_state()
    st["state"] = "active"
    save_state_atomic(st, p)
    data = json.loads(p.read_text(encoding="utf-8"))
    assert p == Path(td) / "dms-visual-agent" / "state.json"
    assert data["state"] == "active"
    leftovers = list(p.parent.glob(".tmp-state-*"))
    assert leftovers == []
    print(f"atomic_write_ok:{p}")
PY
    echo "[verify] p02 OK"
    ;;
  p03)
    echo "[verify] phase=p03"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest tests/test_capture.py"
    "$PYTHON_BIN" -m pytest tests/test_capture.py
    echo "[verify] cli capture --dry-run"
    PYTHONPATH=src "$PYTHON_BIN" -m dms_visual_agent.cli capture --dry-run --config examples/config.example.json
    echo "[verify] p03 OK"
    ;;
  p04)
    echo "[verify] phase=p04"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest tests/test_workspace.py"
    "$PYTHON_BIN" -m pytest tests/test_workspace.py
    echo "[verify] cli workspace --dry-run"
    PYTHONPATH=src "$PYTHON_BIN" -m dms_visual_agent.cli workspace --dry-run \
      --config examples/config.example.json
    echo "[verify] snippets use confirmed Lua APIs"
    grep -q 'hl.dsp.workspace.toggle_special("gemini")' examples/binds-user.example.lua
    grep -q 'workspace = "special:gemini silent"' examples/hyprland-windowrule.example.lua
    echo "[verify] installer dry-run"
    bash scripts/install-workspace-snippets.sh --dry-run
    echo "[verify] p04 OK"
    ;;
  *)
    echo "verify.sh: unsupported phase '$PHASE' (implemented phases: p00, p01, p02, p03, p04)" >&2
    exit 2
    ;;
esac

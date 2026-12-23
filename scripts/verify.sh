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
    grep -q 'hl.dsp.workspace.toggle_special("gemini")' examples/asistente.example.lua
    grep -q 'workspace = "special:gemini silent"' examples/asistente.example.lua
    echo "[verify] installer dry-run"
    bash scripts/install-workspace-snippets.sh --dry-run
    echo "[verify] p04 OK"
    ;;
  p05)
    echo "[verify] phase=p05"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest tests/test_backend.py"
    "$PYTHON_BIN" -m pytest tests/test_backend.py
    echo "[verify] model comes from official docs"
    grep -q '"model": "gemini-3.5-flash-lite"' examples/config.example.json
    echo "[verify] prepare sample image"
    SAMPLE_PNG="$(mktemp "${TMPDIR:-/tmp/opencode}/dms-visual-agent-sample-XXXXXX.png")"
    trap 'rm -f "$SAMPLE_PNG"' EXIT
    "$PYTHON_BIN" - "$SAMPLE_PNG" <<'PY'
import base64
import sys
from pathlib import Path

png = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)
Path(sys.argv[1]).write_bytes(png)
print(f"sample_png_bytes:{len(png)}")
PY
    echo "[verify] mock backend response and configurable timeout"
    "$PYTHON_BIN" - "$SAMPLE_PNG" <<'PY'
import json
import os
import sys

from dms_visual_agent.backends import GeminiApiBackend
from dms_visual_agent.config import default_config

config = default_config()
config["timeout_seconds"] = 7
os.environ[config["gemini_api"]["api_key_env"]] = "verification-key-only"

captured = {}


def fake_request(url, body, headers, timeout):
    captured.update(url=url, timeout=timeout, header_name="x-goog-api-key")
    return json.dumps(
        {"candidates": [{"content": {"parts": [{"text": "A"}]}}]}
    ).encode("utf-8")


backend = GeminiApiBackend(config, request=fake_request)
text = backend.send(sys.argv[1], "Responde A")
assert text == "A"
assert captured["timeout"] == 7
assert captured["url"].endswith("/models/gemini-3.5-flash-lite:generateContent")
print(f"mock_response_len:{len(text)} timeout:{captured['timeout']}")
PY
    echo "[verify] cli ask --dry-run"
    PYTHONPATH=src "$PYTHON_BIN" -m dms_visual_agent.cli ask --dry-run \
      --image "$SAMPLE_PNG" --config examples/config.example.json
    echo "[verify] p05 OK"
    ;;
  p06)
    echo "[verify] phase=p06"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest tests/test_response.py"
    "$PYTHON_BIN" -m pytest tests/test_response.py
    echo "[verify] normalized short/long responses"
    "$PYTHON_BIN" - <<'PY'
from dms_visual_agent.response import build_response_payload

assert build_response_payload(" A ", 7)["text"] == "A"
assert build_response_payload("1,2", 7)["text"] == "1,2"
assert build_response_payload("A, B, C", 7)["text"] == "A, B, C"
long_payload = build_response_payload("Texto demasiado largo para badge", 7)
assert long_payload["alert"] is True
assert long_payload["text"] == ""
assert long_payload["full_text"] == "Texto demasiado largo para badge"
print("response_normalization_ok")
PY
    echo "[verify] cli respond dry-run notification"
    "$PYTHON_BIN" - <<'PY'
import json
import subprocess
from dms_visual_agent.cli import main

code = main([
    "respond",
    "--text", "Texto demasiado largo para badge",
    "--config", "examples/config.example.json",
    "--dry-run",
])
assert code == 0
PY
    echo "[verify] p06 OK"
    ;;
  p07)
    echo "[verify] phase=p07"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest tests/test_response.py tests/test_state.py tests/test_cli_toggle.py tests/test_capture.py"
    "$PYTHON_BIN" -m pytest tests/test_response.py tests/test_state.py tests/test_cli_toggle.py tests/test_capture.py
    echo "[verify] plugin manifest json"
    "$PYTHON_BIN" -m json.tool dms-widget/plugin.json >/dev/null
    echo "[verify] widget contract: direct pill action, no popout, FileView state source, supported Process signals"
    grep -q 'pillClickAction: () => root.handlePillClick()' dms-widget/VisualAgentWidget.qml
    grep -q 'FileView {' dms-widget/VisualAgentWidget.qml
    grep -q 'onStarted:' dms-widget/VisualAgentWidget.qml
    grep -q 'onRunningChanged:' dms-widget/VisualAgentWidget.qml
    grep -q 'onExited:' dms-widget/VisualAgentWidget.qml
    ! grep -q 'popoutContent' dms-widget/VisualAgentWidget.qml
    ! grep -q 'MouseArea {' dms-widget/VisualAgentWidget.qml
    ! grep -q 'onErrorOccurred' dms-widget/VisualAgentWidget.qml
    echo "[verify] qmllint (best-effort; DMS QML imports may be unresolved outside shell runtime)"
    set +e
    /usr/bin/qmllint dms-widget/VisualAgentWidget.qml >/tmp/opencode/p07-qmllint.out 2>&1
    QMLLINT_EXIT=$?
    set -e
    if [[ $QMLLINT_EXIT -eq 0 ]]; then
      echo "qmllint_ok"
    else
      echo "qmllint_exit:$QMLLINT_EXIT (expected when DMS imports are unavailable outside runtime)"
      sed -n '1,20p' /tmp/opencode/p07-qmllint.out || true
    fi
    echo "[verify] toggle/reset cli smoke (isolated runtime dir)"
    TMP_RUNTIME="$(mktemp -d "${TMPDIR:-/tmp/opencode}/dms-visual-agent-runtime-XXXXXX")"
    TMP_SCRIPT="$(mktemp "${TMPDIR:-/tmp/opencode}/dms-visual-agent-p07-XXXXXX.py")"
    trap 'rm -rf "$TMP_RUNTIME" "$TMP_SCRIPT"' EXIT
    cat > "$TMP_SCRIPT" <<'PY2'
import json, os, subprocess, sys
from pathlib import Path
runtime = sys.argv[1]
env=os.environ.copy(); env['XDG_RUNTIME_DIR']=runtime; env['PYTHONPATH']='src'
py=sys.executable
def run(*args):
    p=subprocess.run([py,'-m','dms_visual_agent.cli',*args], env=env, capture_output=True, text=True, check=True)
    return json.loads(p.stdout.strip())
s=run('status'); assert s['state']=='idle'
s=run('reset'); assert s['state']=='idle'
p=Path(runtime)/'dms-visual-agent'/'state.json'
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps({"state":"response","text":"A","alert":False,"updated_at":"2026-12-16T00:00:00Z","error":None}))
s=run('status'); assert s['state']=='response' and s['text']=='A'
s=run('toggle'); assert s['state']=='idle'
p.write_text(json.dumps({"state":"response","text":"","alert":True,"updated_at":"2026-12-16T00:00:00Z","error":None}))
s=run('status'); assert s['state']=='response' and s['alert'] is True
s=run('toggle'); assert s['state']=='idle'
p.write_text(json.dumps({"state":"error","text":"","alert":False,"updated_at":"2026-12-16T00:00:00Z","error":"prueba"}))
s=run('status'); assert s['state']=='error' and s['error']=='prueba'
s=run('toggle'); assert s['state']=='idle'
p.write_text(json.dumps({"state":"processing","text":"","alert":False,"updated_at":"2026-12-16T00:00:00Z","error":None}))
s=run('toggle'); assert s['ignored'] is True and s['state']=='processing'
print('cli_toggle_reset_ok')
PY2
    "$PYTHON_BIN" "$TMP_SCRIPT" "$TMP_RUNTIME" 
    echo "[verify] p07 OK"
    ;;
  p08)
    echo "[verify] phase=p08"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest hardening/cycle tests"
    "$PYTHON_BIN" -m pytest \
      tests/test_hardening.py \
      tests/test_cli_toggle.py \
      tests/test_capture.py \
      tests/test_backend.py \
      tests/test_response.py \
      tests/test_state.py
    echo "[verify] qmllint widget"
    /usr/bin/qmllint dms-widget/VisualAgentWidget.qml
    echo "qmllint_ok"
    echo "[verify] missing grim CLI failure + reset recovery"
    TMP_RUNTIME="$(mktemp -d "${TMPDIR:-/tmp/opencode}/dms-visual-agent-p08-runtime-XXXXXX")"
    TMP_CONFIG="$(mktemp -d "${TMPDIR:-/tmp/opencode}/dms-visual-agent-p08-config-XXXXXX")"
    TMP_BIN="$(mktemp -d "${TMPDIR:-/tmp/opencode}/dms-visual-agent-p08-bin-XXXXXX")"
    trap 'rm -rf "$TMP_RUNTIME" "$TMP_CONFIG" "$TMP_BIN"' EXIT
    cat > "$TMP_BIN/slurp" <<'SH'
#!/bin/sh
printf '0,0 10x10\n'
SH
    chmod +x "$TMP_BIN/slurp"
    set +e
    TOGGLE_OUT="$(env PATH="$TMP_BIN" XDG_RUNTIME_DIR="$TMP_RUNTIME" \
      XDG_CONFIG_HOME="$TMP_CONFIG" PYTHONPATH=src \
      "$PYTHON_BIN" -m dms_visual_agent.cli toggle 2>"$TMP_BIN/toggle.err")"
    TOGGLE_RC=$?
    set -e
    [[ $TOGGLE_RC -eq 1 ]]
    grep -q 'required command not found: grim' "$TMP_BIN/toggle.err"
    "$PYTHON_BIN" - "$TMP_RUNTIME/dms-visual-agent/state.json" <<'PY3'
import json, sys
from pathlib import Path
state = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert state["state"] == "error", state
assert "grim" in state["error"], state
print("missing_grim_error_state_ok")
PY3
    RESET_OUT="$(env XDG_RUNTIME_DIR="$TMP_RUNTIME" XDG_CONFIG_HOME="$TMP_CONFIG" \
      PYTHONPATH=src "$PYTHON_BIN" -m dms_visual_agent.cli reset)"
    "$PYTHON_BIN" - "$TMP_RUNTIME/dms-visual-agent/state.json" <<'PY3'
import json, sys
from pathlib import Path
state = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert state["state"] == "idle", state
print("error_reset_recovery_ok")
PY3
    echo "[verify] doctor json smoke"
    DOCTOR_OUT="$(env GEMINI_API_KEY=verify-dummy XDG_CONFIG_HOME="$TMP_CONFIG" \
      PYTHONPATH=src "$PYTHON_BIN" -m dms_visual_agent.cli doctor \
      --config examples/config.example.json)"
    "$PYTHON_BIN" - "$DOCTOR_OUT" <<'PY3'
import json, sys
report = json.loads(sys.argv[1])
assert report["ok"] is True, report
assert report["backend"] == "gemini_api", report
assert report["missing_required"] == [], report
print("doctor_json_ok")
PY3
    echo "[verify] p08 OK"
    ;;
  p09)
    echo "[verify] phase=p09"
    echo "[verify] git status --short"
    git status --short
    echo "[verify] required release docs and CI files"
    for f in \
      README.md \
      LICENSE \
      SECURITY.md \
      CHANGELOG.md \
      docs/ARCHITECTURE.md \
      docs/phases/P09-release.md \
      .github/workflows/ci.yml \
      scripts/install.sh \
      scripts/install-workspace-snippets.sh
    do
      test -f "$f"
    done
    grep -q "API oficial" README.md
    grep -q "evaluaciones académicas" README.md
    grep -q "127.0.0.1" SECURITY.md
    echo "release_docs_ok"

    echo "[verify] ruff check ."
    "$RUFF_BIN" check .
    echo "[verify] pytest full suite"
    "$PYTHON_BIN" -m pytest
    echo "[verify] shell syntax check"
    bash -n scripts/*.sh
    if command -v shellcheck >/dev/null 2>&1; then
      shellcheck scripts/*.sh
      echo "shellcheck_ok"
    else
      echo "shellcheck_not_installed (skipped locally; enabled in CI)"
    fi

    echo "[verify] check tracked files for personal /home/<user> paths and API keys"
    if git grep -nE '/home/[A-Za-z0-9._-]+' -- ':!AGENTS.md' ':!OPENCODE_PROMPT.md'; then
      echo "ERROR: personal /home/<user> path found in tracked files" >&2
      exit 1
    fi
    if git grep -nE 'AIza[0-9A-Za-z_-]{20,}' -- ':!tests/*'; then
      echo "ERROR: potential Google API key found in tracked files" >&2
      exit 1
    fi
    if command -v gitleaks >/dev/null 2>&1; then
      gitleaks detect --no-banner
      echo "gitleaks_ok"
    else
      echo "gitleaks_not_installed (pattern check passed)"
    fi
    echo "no_home_or_secrets_ok"

    echo "[verify] install.sh --dry-run"
    bash scripts/install.sh --dry-run >/dev/null
    echo "install_dry_run_ok"

    echo "[verify] install.sh clean-env idempotent test"
    TMP_HOME="$(mktemp -d "${TMPDIR:-/tmp/opencode}/dms-visual-agent-p09-home-XXXXXX")"
    TMP_CFG="$(mktemp -d "${TMPDIR:-/tmp/opencode}/dms-visual-agent-p09-cfg-XXXXXX")"
    trap 'rm -rf "$TMP_HOME" "$TMP_CFG"' EXIT
    HOME="$TMP_HOME" XDG_CONFIG_HOME="$TMP_CFG" bash scripts/install.sh --skip-pip >/dev/null
    test -f "$TMP_CFG/dms-visual-agent/config.json"
    test -f "$TMP_CFG/dms/plugins/dmsVisualAgent/plugin.json"
    test -f "$TMP_CFG/dms/plugins/dmsVisualAgent/VisualAgentWidget.qml"
    PYTHONPATH=src "$PYTHON_BIN" - "$TMP_CFG/dms-visual-agent/config.json" <<'PY4'
import sys
from dms_visual_agent.config import load_config
cfg = load_config(sys.argv[1])
assert cfg["backend"] == "gemini_api"
print("installed_config_valid_ok")
PY4
    printf '{"custom":true}\n' > "$TMP_CFG/dms-visual-agent/config.json"
    SECOND_OUT="$(HOME="$TMP_HOME" XDG_CONFIG_HOME="$TMP_CFG" bash scripts/install.sh --skip-pip)"
    grep -q "keep existing config" <<<"$SECOND_OUT"
    grep -q "unchanged: $TMP_CFG/dms/plugins/dmsVisualAgent/VisualAgentWidget.qml" <<<"$SECOND_OUT"
    grep -q '"custom":true' "$TMP_CFG/dms-visual-agent/config.json"
    echo "install_idempotent_ok"
    echo "[verify] p09 OK"
    ;;
  *)
    echo "verify.sh: unsupported phase '$PHASE' (implemented phases: p00, p01, p02, p03, p04, p05, p06, p07, p08, p09)" >&2
    exit 2
    ;;
esac

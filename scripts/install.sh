#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=0
SKIP_PIP=0
SKIP_CONFIG=0
SKIP_WIDGET=0
WITH_SNIPPETS=0
PREFIX=""
CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

usage() {
  cat <<'USAGE'
Usage: scripts/install.sh [options]

Idempotent installer for dms-visual-agent:
  1. Installs the Python package in editable mode (unless --skip-pip).
  2. Copies examples/config.example.json to $XDG_CONFIG_HOME/dms-visual-agent/config.json
     only if it does not already exist.
  3. Installs dms-widget files into $XDG_CONFIG_HOME/dms/plugins/dmsVisualAgent/.
  4. Never touches DMS-managed Hyprland files (binds.lua, binds-user.lua,
     windowrules.lua, colors.lua).

Options:
  --dry-run              Show actions without making changes
  --skip-pip             Skip pip installation (e.g. when using pipx or a venv)
  --skip-config          Do not create default config.json
  --skip-widget          Do not install DMS widget files
  --with-snippets        Also stage Hyprland snippet via install-workspace-snippets.sh
  --config-home <path>   Override XDG config home (default: $XDG_CONFIG_HOME or ~/.config)
  --python <path>        Python interpreter to use for pip install (default: python3)
  --prefix <path>        Optional prefix forwarded to pip install
  -h, --help             Show this help
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --skip-pip)
      SKIP_PIP=1
      shift
      ;;
    --skip-config)
      SKIP_CONFIG=1
      shift
      ;;
    --skip-widget)
      SKIP_WIDGET=1
      shift
      ;;
    --with-snippets)
      WITH_SNIPPETS=1
      shift
      ;;
    --config-home)
      CONFIG_HOME="${2:-}"
      if [[ -z "$CONFIG_HOME" ]]; then
        echo "--config-home requires a value" >&2
        exit 2
      fi
      shift 2
      ;;
    --python)
      PYTHON_BIN="${2:-}"
      if [[ -z "$PYTHON_BIN" ]]; then
        echo "--python requires a value" >&2
        exit 2
      fi
      shift 2
      ;;
    --prefix)
      PREFIX="${2:-}"
      if [[ -z "$PREFIX" ]]; then
        echo "--prefix requires a value" >&2
        exit 2
      fi
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run]'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

install_file_idempotent() {
  local mode="$1"
  local src="$2"
  local dst="$3"
  local dst_dir
  dst_dir="$(dirname "$dst")"

  if [[ -f "$dst" ]] && cmp -s "$src" "$dst"; then
    echo "[install] unchanged: $dst"
    return 0
  fi

  if [[ ! -d "$dst_dir" ]]; then
    run install -d -m 0755 "$dst_dir"
  fi
  run install -m "$mode" "$src" "$dst"
  if [[ "$DRY_RUN" -eq 0 ]]; then
    echo "[install] installed: $dst"
  fi
}

echo "[install] dry_run=$DRY_RUN config_home=$CONFIG_HOME"

if [[ "$SKIP_PIP" -eq 0 ]]; then
  pip_cmd=("$PYTHON_BIN" -m pip install -e .)
  if [[ -n "$PREFIX" ]]; then
    pip_cmd+=("--prefix=$PREFIX")
  fi
  run "${pip_cmd[@]}"
else
  echo "[install] skipped pip install (--skip-pip)"
fi

if [[ "$SKIP_CONFIG" -eq 0 ]]; then
  cfg_dir="${CONFIG_HOME}/dms-visual-agent"
  cfg_dst="${cfg_dir}/config.json"
  if [[ -e "$cfg_dst" ]]; then
    echo "[install] keep existing config: $cfg_dst"
  else
    if [[ ! -d "$cfg_dir" ]]; then
      run install -d -m 0700 "$cfg_dir"
    fi
    run install -m 0644 "${ROOT_DIR}/examples/config.example.json" "$cfg_dst"
    if [[ "$DRY_RUN" -eq 0 ]]; then
      echo "[install] created default config: $cfg_dst"
    fi
  fi
else
  echo "[install] skipped config (--skip-config)"
fi

if [[ "$SKIP_WIDGET" -eq 0 ]]; then
  plugin_dir="${CONFIG_HOME}/dms/plugins/dmsVisualAgent"
  install_file_idempotent 0644 "${ROOT_DIR}/dms-widget/plugin.json" "${plugin_dir}/plugin.json"
  install_file_idempotent 0644 "${ROOT_DIR}/dms-widget/VisualAgentWidget.qml" "${plugin_dir}/VisualAgentWidget.qml"
else
  echo "[install] skipped widget (--skip-widget)"
fi

if [[ "$WITH_SNIPPETS" -eq 1 ]]; then
  if [[ "$DRY_RUN" -eq 1 ]]; then
    XDG_CONFIG_HOME="$CONFIG_HOME" bash "${ROOT_DIR}/scripts/install-workspace-snippets.sh" --dry-run
  else
    XDG_CONFIG_HOME="$CONFIG_HOME" bash "${ROOT_DIR}/scripts/install-workspace-snippets.sh" --write
  fi
fi

echo "[install] next steps:"
echo "  1. Set GEMINI_API_KEY in ${CONFIG_HOME}/dms-visual-agent/.env (chmod 600)"
echo "  2. Reload DMS plugin: dms ipc call plugins reload dmsVisualAgent"
echo "  3. Verify setup: dms-visual-agent doctor"

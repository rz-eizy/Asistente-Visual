#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=1
WRITE=0
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_HOME="${XDG_CONFIG_HOME:-${HOME}/.config}"
DEST="${CONFIG_HOME}/dms-visual-agent/snippets"

usage() {
  cat <<'USAGE'
Usage: scripts/install-workspace-snippets.sh [--dry-run|--write] [--dest <path>]

Stage reviewed Hyprland snippets outside the repository. This script never
edits DMS-managed files (binds.lua, windowrules.lua, colors.lua).

Options:
  --dry-run       Show actions without writing (default)
  --write         Actually create/update files under DEST
  --dest <path>   Destination directory (default: $XDG_CONFIG_HOME/dms-visual-agent/snippets)
  -h, --help      Show this help
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      WRITE=0
      shift
      ;;
    --write)
      DRY_RUN=0
      WRITE=1
      shift
      ;;
    --dest)
      DEST="${2:-}"
      if [[ -z "$DEST" ]]; then
        echo "--dest requires a value" >&2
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

if [[ "$WRITE" -eq 0 ]]; then
  DRY_RUN=1
fi

stage_file() {
  local src="$1"
  local dst="$2"
  if [[ -f "$dst" ]] && cmp -s "$src" "$dst"; then
    echo "[install] unchanged: $dst"
    return 0
  fi
  if [[ "$DRY_RUN" -eq 1 ]]; then
    local rel_src="${src#"$ROOT_DIR/"}"
    printf '[dry-run] mkdir -p %q\n' "$DEST"
    printf '[dry-run] install -m 0644 %q %q\n' "$rel_src" "$dst"
    return 0
  fi
  mkdir -p "$DEST"
  install -m 0644 "$src" "$dst"
  echo "[install] wrote: $dst"
}

echo "[install] dry_run=$DRY_RUN dest=$DEST"
stage_file "$ROOT_DIR/examples/binds-user.example.lua" "${DEST}/binds-user.lua"
stage_file "$ROOT_DIR/examples/hyprland-windowrule.example.lua" "${DEST}/hyprland-windowrule.lua"
echo "[install] review the staged snippets before adding them to your Hyprland config"

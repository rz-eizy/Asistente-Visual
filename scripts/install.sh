#!/usr/bin/env bash
set -euo pipefail

DRY_RUN=0
PREFIX="${HOME}/.local"

usage() {
  cat <<'USAGE'
Usage: scripts/install.sh [--dry-run] [--prefix <path>]

Idempotent installer skeleton for dms-visual-agent.
P00 only installs the Python package in editable mode when not in dry-run.

Options:
  --dry-run          Show actions without making changes
  --prefix <path>    Install prefix (reserved for future phases; default: ~/.local)
  -h, --help         Show this help
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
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

echo "[install] dry_run=$DRY_RUN"
run python3 -m pip install -e ".[dev]"
echo "[install] done (P00 skeleton). Future phases will install config/widget assets."

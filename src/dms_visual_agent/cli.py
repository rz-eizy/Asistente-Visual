"""Command-line interface for dms-visual-agent."""

from __future__ import annotations

import argparse
import json
import sys

from .capture import CaptureError, run_capture
from .config import ConfigError, default_config_path, load_config
from .state import default_state, load_state


def _cmd_status() -> int:
    try:
        payload = load_state()
    except Exception:
        # Keep status resilient; real doctor/validation comes later.
        payload = default_state()
    print(json.dumps(payload, ensure_ascii=False))
    return 0


def _cmd_doctor() -> int:
    # Placeholder for later phases: real dependency/config checks.
    print("dms-visual-agent doctor: bootstrap placeholder (full checks in later phases)")
    return 0


def _cmd_not_implemented(name: str) -> int:
    print(f"dms-visual-agent: '{name}' is not implemented yet (bootstrap phase)", file=sys.stderr)
    return 2


def _cmd_capture(*, dry_run: bool, config_path: str | None) -> int:
    try:
        config = load_config(config_path) if config_path else load_config(default_config_path())
    except ConfigError:
        # Fallback to defaults for capture-only local use when no config file exists yet.
        # Explicit config path errors should still surface.
        if config_path:
            raise
        from .config import default_config

        config = default_config()

    result = run_capture(config, dry_run=dry_run)
    if not dry_run:
        if result.get("cancelled"):
            print("capture cancelled (state returned to idle)")
            return 0
        print(
            json.dumps(
                {"ok": True, "output_path": result["output_path"], "mode": result["mode"]}
            )
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dms-visual-agent", description="DMS visual agent")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("toggle", help="Start cycle or reset depending on current state")
    sub.add_parser("reset", help="Reset state to idle")
    capture = sub.add_parser("capture", help="Capture screen region/fullscreen")
    capture.add_argument("--dry-run", action="store_true", help="Print commands without executing")
    capture.add_argument(
        "--config",
        help="Path to config JSON (defaults to $XDG_CONFIG_HOME/dms-visual-agent/config.json)",
    )
    sub.add_parser("status", help="Print current JSON state")
    sub.add_parser("doctor", help="Check dependencies and configuration")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "status":
            return _cmd_status()
        if args.command == "doctor":
            return _cmd_doctor()
        if args.command == "capture":
            return _cmd_capture(dry_run=bool(args.dry_run), config_path=args.config)
        if args.command in {"toggle", "reset"}:
            return _cmd_not_implemented(args.command)
    except (ConfigError, CaptureError) as exc:
        print(f"dms-visual-agent: {exc}", file=sys.stderr)
        return 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

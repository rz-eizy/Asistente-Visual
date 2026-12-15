"""Command-line interface for dms-visual-agent."""

from __future__ import annotations

import argparse
import json
import sys


def _cmd_status() -> int:
    # Placeholder for P02: real state file reading.
    payload = {
        "state": "idle",
        "text": "",
        "alert": False,
        "updated_at": None,
        "error": None,
        "note": "placeholder status (implemented in later phases)",
    }
    print(json.dumps(payload, ensure_ascii=False))
    return 0


def _cmd_doctor() -> int:
    # Placeholder for later phases: real dependency/config checks.
    print("dms-visual-agent doctor: bootstrap placeholder (full checks in later phases)")
    return 0


def _cmd_not_implemented(name: str) -> int:
    print(f"dms-visual-agent: '{name}' is not implemented yet (bootstrap phase)", file=sys.stderr)
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dms-visual-agent", description="DMS visual agent")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("toggle", help="Start cycle or reset depending on current state")
    sub.add_parser("reset", help="Reset state to idle")
    capture = sub.add_parser("capture", help="Capture screen region/fullscreen")
    capture.add_argument("--dry-run", action="store_true", help="Print commands without executing")
    sub.add_parser("status", help="Print current JSON state")
    sub.add_parser("doctor", help="Check dependencies and configuration")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "status":
        return _cmd_status()
    if args.command == "doctor":
        return _cmd_doctor()
    if args.command in {"toggle", "reset", "capture"}:
        return _cmd_not_implemented(args.command)

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

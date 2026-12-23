"""Command-line interface for dms-visual-agent."""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

from .backends import BackendError, create_backend
from .capture import CaptureError, run_capture
from .config import ConfigError, default_config_path, load_config
from .notify import NotificationError, send_notification
from .response import ResponseError, build_response_payload
from .state import (
    StateError,
    TransitionError,
    default_state,
    default_state_path,
    load_state,
    save_state_atomic,
    transition_state,
)
from .workspace import (
    DEFAULT_CLASS_PATTERN,
    WorkspaceError,
    build_plan,
    fetch_clients,
    toggle_special_workspace,
    verify_layout,
)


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


def _load_config_or_default(config_path: str | None) -> dict:
    try:
        return load_config(config_path) if config_path else load_config(default_config_path())
    except ConfigError:
        # Fallback to defaults for local use when no config file exists yet.
        # Explicit config path errors should still surface.
        if config_path:
            raise
        from .config import default_config

        return default_config()


def _cmd_capture(*, dry_run: bool, config_path: str | None) -> int:
    config = _load_config_or_default(config_path)
    result = run_capture(config, dry_run=dry_run, state_path=default_state_path())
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


def _cmd_ask(
    *,
    image_path: str,
    prompt: str | None,
    dry_run: bool,
    timeout: int | None,
    config_path: str | None,
) -> int:
    config = _load_config_or_default(config_path)
    if timeout is not None:
        config = copy.deepcopy(config)
        config["timeout_seconds"] = timeout

    backend = create_backend(config)
    model_prompt = prompt if prompt is not None else config["prompt"]

    if dry_run:
        preview = getattr(backend, "preview", None)
        if preview is None:
            raise BackendError("selected backend does not support --dry-run")
        print(json.dumps(preview(image_path, model_prompt), ensure_ascii=False))
        return 0

    print(backend.send(image_path, model_prompt))
    return 0


def _load_response_text(*, text: str | None, text_file: str | None) -> str:
    if text is None and text_file is None:
        raise ResponseError("respond requires --text or --text-file")
    if text is not None and text_file is not None:
        raise ResponseError("use only one of --text or --text-file")
    if text_file is not None:
        try:
            return Path(text_file).expanduser().read_text(encoding="utf-8")
        except OSError as exc:
            raise ResponseError(f"response file could not be read: {exc}") from exc
    assert text is not None
    return text


def _cmd_respond(
    *,
    text: str | None,
    text_file: str | None,
    config_path: str | None,
    dry_run: bool,
    notify: bool,
    write_state: bool,
) -> int:
    config = _load_config_or_default(config_path)
    raw = _load_response_text(text=text, text_file=text_file)
    payload = build_response_payload(raw, config["max_badge_chars"])
    notification = None
    if payload["alert"] and notify:
        notification = send_notification(
            "dms-visual-agent",
            payload["full_text"],
            dry_run=dry_run,
        )

    state_path = None
    if write_state:
        current = load_state()
        if current["state"] != "processing":
            raise StateError("respond --write-state requires current state 'processing'")
        next_state = transition_state(
            current,
            "response",
            text=payload["text"],
            alert=payload["alert"],
        )
        state_path = str(save_state_atomic(next_state))

    print(
        json.dumps(
            {
                "state": "response",
                "text": payload["text"],
                "alert": payload["alert"],
                "normalized_length": len(payload["normalized"]),
                "notified": bool(notification and notification.get("sent")),
                "notification": notification,
                "state_path": state_path,
            },
            ensure_ascii=False,
        )
    )
    return 0


def _cleanup_capture_file(config_path: str | None) -> None:
    # Capture path is runtime-derived; keep cleanup best-effort and local.
    from .capture import default_capture_path

    path = default_capture_path()
    try:
        if path.exists():
            path.unlink()
    except OSError:
        # Best effort cleanup; reset still succeeds.
        pass


def _cmd_reset(*, config_path: str | None = None) -> int:
    current = load_state()
    if current["state"] == "idle":
        print(json.dumps(current, ensure_ascii=False))
        return 0
    if current["state"] in {"response", "error", "active"}:
        next_state = transition_state(current, "idle")
        save_state_atomic(next_state)
        _cleanup_capture_file(config_path)
        print(json.dumps(next_state, ensure_ascii=False))
        return 0
    # processing: avoid clobbering in-flight work.
    print(json.dumps({"ignored": True, "state": current["state"]}, ensure_ascii=False))
    return 0


def _cmd_toggle(*, config_path: str | None = None) -> int:
    current = load_state()
    state = current["state"]
    if state in {"response", "error"}:
        return _cmd_reset(config_path=config_path)
    if state == "idle":
        # Start capture flow; capture handles state transitions and cancellation.
        config = _load_config_or_default(config_path)
        result = run_capture(config, dry_run=False, state_path=default_state_path())
        if result.get("cancelled"):
            print(json.dumps({"ok": False, "cancelled": True, "state": "idle"}, ensure_ascii=False))
            return 0
        print(
            json.dumps(
                {
                    "ok": True,
                    "state": "active",
                    "output_path": result.get("output_path"),
                },
                ensure_ascii=False,
            )
        )
        return 0
    # active/processing: ignore to avoid duplicate work.
    print(json.dumps({"ignored": True, "state": state}, ensure_ascii=False))
    return 0


def _cmd_workspace(
    *,
    dry_run: bool,
    toggle: bool,
    verify: bool,
    class_pattern: str | None,
    title_pattern: str | None,
    config_path: str | None,
) -> int:
    config = _load_config_or_default(config_path)
    name = config.get("special_workspace")
    pattern = class_pattern or DEFAULT_CLASS_PATTERN

    if dry_run or not (toggle or verify):
        plan = build_plan(name, class_pattern=pattern)
        print(f"toggle: {plan['toggle']}")
        print(f"move: {plan['move']}")
        print("bind_lua:")
        print(plan["bind_lua"])
        print("window_rule_lua:")
        print(plan["window_rule_lua"])
        return 0

    if toggle:
        print(json.dumps(toggle_special_workspace(name), ensure_ascii=False))
    if verify:
        report = verify_layout(fetch_clients(), name, pattern, title_pattern)
        print(json.dumps(report, ensure_ascii=False))
        return 0 if report["ok"] else 1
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
    ask = sub.add_parser("ask", help="Send an image + prompt to the configured backend")
    ask.add_argument("--image", required=True, help="Path to the PNG/JPEG image to send")
    ask.add_argument("--prompt", help="Override config.prompt for this request")
    ask.add_argument(
        "--dry-run", action="store_true", help="Print request metadata without sending it"
    )
    ask.add_argument("--timeout", type=int, help="Override config.timeout_seconds for this run")
    ask.add_argument(
        "--config",
        help="Path to config JSON (defaults to $XDG_CONFIG_HOME/dms-visual-agent/config.json)",
    )

    respond = sub.add_parser(
        "respond", help="Normalize a response and optionally notify/write state"
    )
    respond_text = respond.add_mutually_exclusive_group(required=True)
    respond_text.add_argument("--text", help="Response text to normalize")
    respond_text.add_argument("--text-file", help="Path to a file containing response text")
    respond.add_argument("--dry-run", action="store_true", help="Do not send notifications")
    respond.add_argument(
        "--notify",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Send notify-send when the normalized response is longer than max_badge_chars",
    )
    respond.add_argument(
        "--write-state",
        action="store_true",
        help=f"Write normalized response into {default_state_path()} (requires state=processing)",
    )
    respond.add_argument(
        "--config",
        help="Path to config JSON (defaults to $XDG_CONFIG_HOME/dms-visual-agent/config.json)",
    )
    workspace = sub.add_parser("workspace", help="Inspect or toggle the Gemini special workspace")
    workspace.add_argument("--dry-run", action="store_true", help="Print commands and snippets")
    workspace.add_argument("--toggle", action="store_true", help="Toggle special workspace")
    workspace.add_argument("--verify", action="store_true", help="Check current window layout")
    workspace.add_argument(
        "--class",
        dest="class_pattern",
        help=f"Backend window class regex (default: {DEFAULT_CLASS_PATTERN})",
    )
    workspace.add_argument("--title", dest="title_pattern", help="Optional window title regex")
    workspace.add_argument(
        "--config",
        help="Path to config JSON (defaults to $XDG_CONFIG_HOME/dms-visual-agent/config.json)",
    )
    sub.add_parser("status", help="Print current status JSON")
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
        if args.command == "ask":
            return _cmd_ask(
                image_path=args.image,
                prompt=args.prompt,
                dry_run=bool(args.dry_run),
                timeout=args.timeout,
                config_path=args.config,
            )
        if args.command == "respond":
            return _cmd_respond(
                text=args.text,
                text_file=args.text_file,
                config_path=args.config,
                dry_run=bool(args.dry_run),
                notify=bool(args.notify),
                write_state=bool(args.write_state),
            )
        if args.command == "workspace":
            return _cmd_workspace(
                dry_run=bool(args.dry_run),
                toggle=bool(args.toggle),
                verify=bool(args.verify),
                class_pattern=args.class_pattern,
                title_pattern=args.title_pattern,
                config_path=args.config,
            )
        if args.command == "toggle":
            return _cmd_toggle(config_path=None)
        if args.command == "reset":
            return _cmd_reset(config_path=None)
        parser.error(f"unknown command: {args.command}")
        return 2
    except (
        BackendError,
        ConfigError,
        CaptureError,
        NotificationError,
        ResponseError,
        StateError,
        TransitionError,
        WorkspaceError,
    ) as exc:
        print(f"dms-visual-agent: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

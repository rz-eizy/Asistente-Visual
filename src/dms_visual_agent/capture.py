"""Screen capture helpers for dms-visual-agent."""

from __future__ import annotations

import os
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import get_xdg_config_home  # noqa: F401 (kept for symmetry/future use)
from .state import default_state, load_state, save_state_atomic, transition_state


class CaptureError(RuntimeError):
    """Raised when capture fails."""


@dataclass(frozen=True)
class CommandResult:
    argv: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""


def get_xdg_runtime_dir() -> Path:
    raw = os.environ.get("XDG_RUNTIME_DIR")
    if raw:
        return Path(raw)
    return Path("/tmp")


def default_capture_path() -> Path:
    return get_xdg_runtime_dir() / "dms-visual-agent" / "capture.png"


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _format_cmd(argv: list[str]) -> str:
    return " ".join(shlex.quote(part) for part in argv)


def build_capture_commands(
    *,
    mode: str,
    output_path: str | Path,
    geometry: str | None = None,
) -> dict[str, list[str]]:
    """Build command argv lists for the capture flow."""
    out = str(output_path)
    if mode == "fullscreen":
        return {
            "grim": ["grim", "-t", "png", out],
            "wl_copy": ["wl-copy", "--type", "image/png"],
        }
    if mode == "region":
        if not geometry:
            return {
                "slurp": ["slurp"],
                "grim": ["grim", "-g", "<geometry>", "-t", "png", out],
                "wl_copy": ["wl-copy", "--type", "image/png"],
            }
        return {
            "slurp": ["slurp"],
            "grim": ["grim", "-g", geometry, "-t", "png", out],
            "wl_copy": ["wl-copy", "--type", "image/png"],
        }
    raise CaptureError(f"unsupported capture mode: {mode}")


def _run(argv: list[str], *, input_bytes: bytes | None = None) -> CommandResult:
    # slurp 1.5 reads predefined rectangles from stdin whenever it is not a
    # TTY. When launched from DMS/Quickshell, inherited stdin is an open pipe
    # and slurp blocks waiting for input instead of opening the selector.
    # DEVNULL gives it immediate EOF so interactive selection starts normally.
    command = argv[0] if argv else "command"
    try:
        if input_bytes is None:
            proc = subprocess.run(
                argv, stdin=subprocess.DEVNULL, capture_output=True, check=False
            )
        else:
            proc = subprocess.run(argv, input=input_bytes, capture_output=True, check=False)
    except FileNotFoundError as exc:
        raise CaptureError(f"required command not found: {command}") from exc
    except OSError as exc:
        raise CaptureError(f"could not execute {command}: {exc.strerror or exc}") from exc
    stdout = proc.stdout.decode("utf-8", errors="replace") if proc.stdout else ""
    stderr = proc.stderr.decode("utf-8", errors="replace") if proc.stderr else ""
    return CommandResult(argv=argv, returncode=proc.returncode, stdout=stdout, stderr=stderr)


def _print_dry_run(commands: dict[str, list[str]]) -> None:
    for name in ("slurp", "grim", "wl_copy"):
        if name in commands:
            print(f"{name}: {_format_cmd(commands[name])}")


def _copy_png_to_clipboard(path: Path) -> None:
    # Use file stdin + DEVNULL stdio to avoid hanging when wl-copy forks.
    try:
        fh = path.open("rb")
    except OSError as exc:
        raise CaptureError(f"capture file could not be opened: {exc}") from exc
    with fh:
        try:
            proc = subprocess.run(
                ["wl-copy", "--type", "image/png"],
                stdin=fh,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        except FileNotFoundError as exc:
            raise CaptureError("required command not found: wl-copy") from exc
        except OSError as exc:
            raise CaptureError(f"could not execute wl-copy: {exc.strerror or exc}") from exc
    if proc.returncode != 0:
        raise CaptureError(
            f"failed to copy image to clipboard: wl-copy exited with code {proc.returncode}"
        )


def _load_or_default_state(state_path: Path | None) -> dict[str, Any]:
    if state_path is None:
        return default_state()
    return load_state(state_path)


def _save_state_if_path(state: dict[str, Any], state_path: Path | None) -> None:
    if state_path is not None:
        save_state_atomic(state, state_path)


def run_capture(
    config: dict[str, Any],
    *,
    dry_run: bool = False,
    output_path: str | Path | None = None,
    state_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run screen capture based on config.

    Returns a dict with keys: ok, cancelled, output_path, mode, commands.
    """
    mode = str(config.get("capture_mode", "region"))
    out_path = Path(output_path) if output_path is not None else default_capture_path()
    st_path = Path(state_path) if state_path is not None else None

    if mode not in {"region", "fullscreen"}:
        raise CaptureError(f"unsupported capture mode: {mode}")

    if dry_run:
        commands = build_capture_commands(mode=mode, output_path=out_path)
        _print_dry_run(commands)
        return {
            "ok": True,
            "cancelled": False,
            "dry_run": True,
            "mode": mode,
            "output_path": str(out_path),
            "commands": {k: _format_cmd(v) for k, v in commands.items()},
        }

    _ensure_parent(out_path)

    # Move to active (or keep compatible) before launching capture tools.
    current = _load_or_default_state(st_path)
    if current.get("state") == "idle":
        current = transition_state(current, "active")
        _save_state_if_path(current, st_path)
    elif current.get("state") != "active":
        # Capture command is allowed from idle/active; otherwise reject cleanly.
        state_name = current.get('state')
        raise CaptureError(
            f"capture cannot start from state '{state_name}' (expected 'idle' or 'active')"
        )

    geometry = None
    commands: dict[str, list[str]] = {}
    if mode == "region":
        slurp_cmd = ["slurp"]
        commands["slurp"] = slurp_cmd
        try:
            slurp_res = _run(slurp_cmd)
        except CaptureError as exc:
            err_state = transition_state(current, "error", error=str(exc))
            _save_state_if_path(err_state, st_path)
            raise
        geometry = slurp_res.stdout.strip()
        if slurp_res.returncode != 0:
            # Common case: user cancels selection (Esc / Ctrl+C in slurp) => non-zero exit.
            # Treat as a clean cancellation and return to idle.
            next_state = transition_state(current, "idle")
            _save_state_if_path(next_state, st_path)
            return {
                "ok": False,
                "cancelled": True,
                "dry_run": False,
                "mode": mode,
                "output_path": str(out_path),
                "commands": {k: _format_cmd(v) for k, v in commands.items()},
                "error": None,
            }
        if not geometry:
            next_state = transition_state(current, "idle")
            _save_state_if_path(next_state, st_path)
            return {
                "ok": False,
                "cancelled": True,
                "dry_run": False,
                "mode": mode,
                "output_path": str(out_path),
                "commands": {k: _format_cmd(v) for k, v in commands.items()},
                "error": None,
            }

    grim_cmd = (
        ["grim", "-g", geometry, "-t", "png", str(out_path)]
        if mode == "region"
        else ["grim", "-t", "png", str(out_path)]
    )
    commands["grim"] = grim_cmd
    try:
        grim_res = _run(grim_cmd)
    except CaptureError as exc:
        err_state = transition_state(current, "error", error=str(exc))
        _save_state_if_path(err_state, st_path)
        raise
    if grim_res.returncode != 0:
        stderr = grim_res.stderr.strip() or grim_res.stdout.strip()
        msg = stderr or f"grim exited with code {grim_res.returncode}"
        err_state = transition_state(current, "error", error=msg)
        _save_state_if_path(err_state, st_path)
        raise CaptureError(f"grim capture failed: {msg}")

    if not out_path.exists() or out_path.stat().st_size <= 0:
        msg = f"capture file was not created or is empty: {out_path}"
        err_state = transition_state(current, "error", error=msg)
        _save_state_if_path(err_state, st_path)
        raise CaptureError(msg)

    wl_copy_cmd = ["wl-copy", "--type", "image/png"]
    commands["wl_copy"] = wl_copy_cmd
    try:
        _copy_png_to_clipboard(out_path)
    except CaptureError as exc:
        err_state = transition_state(current, "error", error=str(exc))
        _save_state_if_path(err_state, st_path)
        raise

    # Capture succeeded; keep state active so pipeline can move it to processing.
    _save_state_if_path(current, st_path)
    return {
        "ok": True,
        "cancelled": False,
        "dry_run": False,
        "mode": mode,
        "output_path": str(out_path),
        "commands": {k: _format_cmd(v) for k, v in commands.items()},
        "bytes": out_path.stat().st_size,
    }

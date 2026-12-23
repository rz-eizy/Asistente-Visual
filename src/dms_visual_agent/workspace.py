"""Hyprland special workspace helpers."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
from typing import Any

SPECIAL_PREFIX = "special:"
DEFAULT_WORKSPACE = "gemini"
DEFAULT_CLASS_PATTERN = r"^dms-visual-agent-gemini$"
class WorkspaceError(RuntimeError):
    """Raised when a workspace command or query fails."""


def _lua_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"'


def normalize_workspace_name(name: str | None) -> str:
    """Return the bare special workspace name (without ``special:``)."""
    raw = (DEFAULT_WORKSPACE if name is None else name).strip()
    if raw.startswith(SPECIAL_PREFIX):
        raw = raw[len(SPECIAL_PREFIX) :].strip()
    if not raw:
        raise WorkspaceError("workspace name must not be empty")
    if any(char in raw for char in ('"', "'", "\n", "\r")):
        raise WorkspaceError("workspace name contains unsupported characters")
    return raw


def special_workspace_id(name: str | None = None) -> str:
    """Return the Hyprland workspace id, e.g. ``special:gemini``."""
    return f"{SPECIAL_PREFIX}{normalize_workspace_name(name)}"


def build_toggle_command(name: str | None = None) -> list[str]:
    """Build the hyprctl command that toggles the special workspace.

    Hyprland 0.57.2 parses ``hyprctl dispatch`` arguments as Lua dispatcher calls.
    """
    dispatcher = f"hl.dsp.workspace.toggle_special({_lua_quote(normalize_workspace_name(name))})"
    return ["hyprctl", "dispatch", dispatcher]


def build_move_command(
    name: str | None = None,
    *,
    window_selector: str | None = None,
) -> list[str]:
    """Build the command that moves a window into the special workspace.

    Without ``window_selector`` the currently focused window is moved.
    """
    target = f"hl.dsp.window.move({{ workspace = {_lua_quote(special_workspace_id(name))} }})"
    if window_selector is None:
        return ["hyprctl", "dispatch", target]
    if not window_selector.strip():
        raise WorkspaceError("window selector must not be empty")
    focus = f"hl.dsp.focus({{ window = {_lua_quote(window_selector)} }})"
    return ["hyprctl", "--batch", f"dispatch {focus}", f"dispatch {target}"]


def build_bind_snippet(keys: str = "SUPER + CTRL + 0", name: str | None = None) -> str:
    """Return the Lua keybind snippet for ``~/.config/hypr/dms/asistente.lua``."""
    if not keys.strip():
        raise WorkspaceError("keybind must not be empty")
    return (
        f"hl.bind({_lua_quote(keys)}, "
        f"hl.dsp.workspace.toggle_special({_lua_quote(normalize_workspace_name(name))}))"
    )


def build_window_rule_snippet(
    class_pattern: str = DEFAULT_CLASS_PATTERN,
    name: str | None = None,
    *,
    silent: bool = True,
) -> str:
    """Return the Lua window-rule snippet for ``~/.config/hypr/dms/asistente.lua``."""
    if not class_pattern.strip():
        raise WorkspaceError("class pattern must not be empty")
    suffix = " silent" if silent else ""
    target = f"{special_workspace_id(name)}{suffix}"
    return (
        "hl.window_rule({\n"
        f"  match = {{ class = {_lua_quote(class_pattern)} }},\n"
        f"  workspace = {_lua_quote(target)},\n"
        "})"
    )


def parse_clients_json(raw: str) -> list[dict[str, Any]]:
    """Parse ``hyprctl clients -j`` into a small, stable projection."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise WorkspaceError(f"invalid hyprctl clients JSON: {exc}") from exc
    if not isinstance(data, list):
        raise WorkspaceError("hyprctl clients JSON must be an array")

    windows: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        workspace = item.get("workspace")
        if not isinstance(workspace, dict):
            workspace = {}
        windows.append(
            {
                "address": str(item.get("address", "")),
                "class": str(item.get("class", "")),
                "title": str(item.get("title", "")),
                "workspace_id": workspace.get("id"),
                "workspace_name": str(workspace.get("name", "")),
            }
        )
    return windows


def is_special_window(window: dict[str, Any], name: str | None = None) -> bool:
    """Return True when the window belongs to the configured special workspace."""
    return window.get("workspace_name") == special_workspace_id(name)


def is_normal_workspace_window(window: dict[str, Any]) -> bool:
    """Return True when the window is in one of the regular workspaces 1–9."""
    workspace_name = str(window.get("workspace_name", ""))
    if workspace_name.startswith(SPECIAL_PREFIX):
        return False
    workspace_id = window.get("workspace_id")
    return isinstance(workspace_id, int) and 1 <= workspace_id <= 9


def _matches_field(window: dict[str, Any], field: str, pattern: str) -> bool:
    try:
        return re.search(pattern, str(window.get(field, ""))) is not None
    except re.error as exc:
        raise WorkspaceError(f"invalid {field} pattern: {exc}") from exc


def matches_class(window: dict[str, Any], class_pattern: str) -> bool:
    """Match a window class against a regular expression."""
    return _matches_field(window, "class", class_pattern)


def matches_title(window: dict[str, Any], title_pattern: str) -> bool:
    """Match a window title against a regular expression."""
    return _matches_field(window, "title", title_pattern)


def verify_layout(
    clients_json: str,
    name: str | None = None,
    class_pattern: str = DEFAULT_CLASS_PATTERN,
    title_pattern: str | None = None,
) -> dict[str, Any]:
    """Check that matching windows are hidden and absent from workspaces 1–9."""
    windows = parse_clients_json(clients_json)
    matches = [
        window
        for window in windows
        if matches_class(window, class_pattern)
        and (title_pattern is None or matches_title(window, title_pattern))
    ]
    special = [window for window in matches if is_special_window(window, name)]
    normal = [window for window in matches if is_normal_workspace_window(window)]
    return {
        "ok": bool(special) and not normal,
        "special_workspace": special_workspace_id(name),
        "class_pattern": class_pattern,
        "title_pattern": title_pattern,
        "special_matches": special,
        "normal_matches": normal,
    }


def _run_hyprctl(args: list[str]) -> str:
    try:
        result = subprocess.run(args, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise WorkspaceError(f"cannot execute {args[0]}: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "no output"
        raise WorkspaceError(f"{shlex.join(args)} failed: {detail}")
    return result.stdout


def toggle_special_workspace(name: str | None = None, *, dry_run: bool = False) -> dict[str, Any]:
    """Toggle visibility of the special workspace."""
    command = build_toggle_command(name)
    if dry_run:
        return {"dry_run": True, "command": shlex.join(command)}
    stdout = _run_hyprctl(command)
    return {"dry_run": False, "command": shlex.join(command), "stdout": stdout.strip()}


def fetch_clients() -> str:
    """Return raw JSON from ``hyprctl clients -j``."""
    return _run_hyprctl(["hyprctl", "clients", "-j"])


def build_plan(
    name: str | None = None,
    *,
    keys: str = "SUPER + CTRL + 0",
    class_pattern: str = DEFAULT_CLASS_PATTERN,
) -> dict[str, str]:
    """Return all commands and snippets needed by an installer."""
    return {
        "toggle": shlex.join(build_toggle_command(name)),
        "move": shlex.join(build_move_command(name)),
        "bind_lua": build_bind_snippet(keys, name),
        "window_rule_lua": build_window_rule_snippet(class_pattern, name),
    }

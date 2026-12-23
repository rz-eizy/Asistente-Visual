"""Tests for the Hyprland special workspace helpers."""

from __future__ import annotations

import json

import pytest

from dms_visual_agent import cli, workspace
from dms_visual_agent.workspace import (
    DEFAULT_CLASS_PATTERN,
    WorkspaceError,
    build_bind_snippet,
    build_move_command,
    build_plan,
    build_toggle_command,
    build_window_rule_snippet,
    fetch_clients,
    is_normal_workspace_window,
    is_special_window,
    normalize_workspace_name,
    parse_clients_json,
    special_workspace_id,
    toggle_special_workspace,
    verify_layout,
)


def _clients_payload() -> str:
    return json.dumps(
        [
            {
                "address": "0x1",
                "class": "dms-visual-agent-gemini",
                "title": "Gemini",
                "workspace": {"id": -99, "name": "special:gemini"},
            },
            {
                "address": "0x2",
                "class": "kitty",
                "title": "terminal",
                "workspace": {"id": 1, "name": "1"},
            },
        ]
    )


def test_normalize_workspace_name_accepts_prefixed_and_bare() -> None:
    assert normalize_workspace_name("gemini") == "gemini"
    assert normalize_workspace_name(" special:gemini ") == "gemini"
    assert normalize_workspace_name(None) == "gemini"
    assert special_workspace_id("gemini") == "special:gemini"


@pytest.mark.parametrize("bad", ["", "   ", "special:", 'bad"name', "bad\nname"])
def test_normalize_workspace_name_rejects_invalid(bad: str) -> None:
    with pytest.raises(WorkspaceError):
        normalize_workspace_name(bad)


def test_build_commands_use_lua_dispatchers() -> None:
    assert build_toggle_command("gemini") == [
        "hyprctl",
        "dispatch",
        'hl.dsp.workspace.toggle_special("gemini")',
    ]
    assert build_move_command("gemini") == [
        "hyprctl",
        "dispatch",
        'hl.dsp.window.move({ workspace = "special:gemini" })',
    ]
    assert build_move_command("gemini", window_selector="address:0x1") == [
        "hyprctl",
        "--batch",
        'dispatch hl.dsp.focus({ window = "address:0x1" })',
        'dispatch hl.dsp.window.move({ workspace = "special:gemini" })',
    ]
    with pytest.raises(WorkspaceError):
        build_move_command("gemini", window_selector="   ")


def test_snippets_use_confirmed_lua_api() -> None:
    assert build_bind_snippet() == (
        'hl.bind("SUPER + CTRL + 0", hl.dsp.workspace.toggle_special("gemini"))'
    )
    rule = build_window_rule_snippet()
    assert "hl.window_rule({" in rule
    assert f'class = "{DEFAULT_CLASS_PATTERN}"' in rule
    assert 'workspace = "special:gemini silent"' in rule
    with pytest.raises(WorkspaceError):
        build_bind_snippet("   ")
    with pytest.raises(WorkspaceError):
        build_window_rule_snippet("   ")


def test_parse_clients_json_projects_fields() -> None:
    windows = parse_clients_json(_clients_payload())
    assert len(windows) == 2
    assert windows[0]["address"] == "0x1"
    assert windows[0]["workspace_name"] == "special:gemini"
    assert windows[1]["workspace_id"] == 1


def test_parse_clients_json_rejects_non_array() -> None:
    with pytest.raises(WorkspaceError):
        parse_clients_json('{"workspace": "special:gemini"}')


def test_window_filters() -> None:
    windows = parse_clients_json(_clients_payload())
    assert is_special_window(windows[0], "gemini")
    assert not is_special_window(windows[1], "gemini")
    assert not is_normal_workspace_window(windows[0])
    assert is_normal_workspace_window(windows[1])


def test_verify_layout_ok_when_window_only_in_special() -> None:
    report = verify_layout(_clients_payload(), "gemini")
    assert report["ok"] is True
    assert len(report["special_matches"]) == 1
    assert report["normal_matches"] == []


def test_verify_layout_fails_when_backend_window_in_normal_workspace() -> None:
    payload = json.dumps(
        [
            {
                "address": "0x9",
                "class": "dms-visual-agent-gemini",
                "title": "Gemini",
                "workspace": {"id": 3, "name": "3"},
            }
        ]
    )
    report = verify_layout(payload, "gemini")
    assert report["ok"] is False
    assert report["special_matches"] == []
    assert len(report["normal_matches"]) == 1


def test_verify_layout_can_filter_by_title() -> None:
    payload = json.dumps(
        [
            {
                "address": "0x3",
                "class": "kitty",
                "title": "dms-visual-agent-p04",
                "workspace": {"id": -99, "name": "special:gemini"},
            },
            {
                "address": "0x4",
                "class": "kitty",
                "title": "user terminal",
                "workspace": {"id": 1, "name": "1"},
            },
        ]
    )
    report = verify_layout(
        payload,
        "gemini",
        class_pattern="^kitty$",
        title_pattern="^dms-visual-agent-p04$",
    )
    assert report["ok"] is True
    assert report["special_matches"][0]["address"] == "0x3"
    assert report["normal_matches"] == []


def test_verify_layout_rejects_invalid_regex() -> None:
    with pytest.raises(WorkspaceError):
        verify_layout(_clients_payload(), "gemini", "[")


def test_toggle_dry_run_does_not_call_hyprctl(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("hyprctl must not run in dry-run")

    monkeypatch.setattr(workspace.subprocess, "run", fail)
    result = toggle_special_workspace("gemini", dry_run=True)
    assert result == {
        "dry_run": True,
        "command": "hyprctl dispatch 'hl.dsp.workspace.toggle_special(\"gemini\")'",
    }


def test_toggle_real_uses_dispatcher(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_run(args: list[str], **_kwargs: object) -> object:
        seen["args"] = args
        return type("Result", (), {"returncode": 0, "stdout": "ok\n", "stderr": ""})()

    monkeypatch.setattr(workspace.subprocess, "run", fake_run)
    result = toggle_special_workspace("gemini")
    assert seen["args"] == [
        "hyprctl",
        "dispatch",
        'hl.dsp.workspace.toggle_special("gemini")',
    ]
    assert result["stdout"] == "ok"


def test_fetch_clients_calls_json_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(workspace, "_run_hyprctl", lambda args: "[]" if "-j" in args else "")
    assert fetch_clients() == "[]"


def test_build_plan_contains_all_assets() -> None:
    plan = build_plan("gemini")
    assert plan["toggle"].startswith("hyprctl dispatch 'hl.dsp.workspace.toggle_special")
    assert "special:gemini" in plan["move"]
    assert "toggle_special" in plan["bind_lua"]
    assert "window_rule" in plan["window_rule_lua"]


def test_cli_workspace_dry_run(capsys: pytest.Capsys) -> None:
    code = cli.main(
        ["workspace", "--dry-run", "--config", "examples/config.example.json"]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert 'hl.dsp.workspace.toggle_special("gemini")' in out
    assert "hl.dsp.workspace.toggle_special" in out

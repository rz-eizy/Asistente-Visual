from __future__ import annotations

import json
from pathlib import Path

import pytest

from dms_visual_agent.cli import main
from dms_visual_agent.config import default_config
from dms_visual_agent.notify import NotificationError, send_notification
from dms_visual_agent.response import ResponseError, build_response_payload, normalize_response
from dms_visual_agent.state import (
    default_state_path,
    load_state,
    save_state_atomic,
    transition_state,
)


def test_normalize_response_collapses_whitespace() -> None:
    assert normalize_response("  A,\n  B,\tC  ") == "A, B, C"


def test_short_responses_are_shown_as_badge() -> None:
    assert build_response_payload(" A ", 7)["text"] == "A"
    assert build_response_payload("1,2", 7)["text"] == "1,2"
    assert build_response_payload("A, B, C", 7)["text"] == "A, B, C"


def test_long_response_produces_alert_and_keeps_full_text() -> None:
    payload = build_response_payload("Respuesta larga", 7)

    assert payload["alert"] is True
    assert payload["text"] == ""
    assert payload["full_text"] == "Respuesta larga"


def test_exact_limit_is_not_alert() -> None:
    payload = build_response_payload("ABCDEFG", 7)

    assert payload["alert"] is False
    assert payload["text"] == "ABCDEFG"


def test_empty_response_is_rejected() -> None:
    with pytest.raises(ResponseError, match="must not be empty"):
        normalize_response(" \n\t ")


def test_send_notification_dry_run_does_not_execute_runner() -> None:
    calls: list[list[str]] = []

    def runner(command: list[str]):
        calls.append(command)
        raise AssertionError("runner should not run in dry-run")

    result = send_notification("dms-visual-agent", "hola", runner=runner, dry_run=True)

    assert calls == []
    assert result["sent"] is False
    assert result["dry_run"] is True
    assert result["body_length"] == 4
    assert result["command"][0].endswith("notify-send")
    assert result["command"][1] == "--app-name=dms-visual-agent"


def test_send_notification_failure_is_reported() -> None:
    class Completed:
        returncode = 1
        stderr = "boom"
        stdout = ""

    with pytest.raises(NotificationError, match="notify-send failed"):
        send_notification("dms-visual-agent", "hola", runner=lambda _cmd: Completed())


def test_cli_respond_short_text_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = tmp_path / "config.json"
    config.write_text(json.dumps(default_config()), encoding="utf-8")

    code = main(["respond", "--text", "A, B, C", "--config", str(config), "--no-notify"])

    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out["state"] == "response"
    assert out["text"] == "A, B, C"
    assert out["alert"] is False
    assert out["notification"] is None


def test_cli_respond_long_text_triggers_notification_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "config.json"
    config.write_text(json.dumps(default_config()), encoding="utf-8")

    calls: list[list[str]] = []

    def fake_send(title: str, body: str, *, dry_run: bool = False, **_kwargs):
        calls.append([title, body, str(dry_run)])
        return {
            "sent": False,
            "dry_run": dry_run,
            "command": ["notify-send"],
            "body_length": len(body),
        }

    monkeypatch.setattr("dms_visual_agent.cli.send_notification", fake_send)

    code = main(
        [
            "respond",
            "--text",
            "Texto demasiado largo para badge",
            "--config",
            str(config),
            "--dry-run",
        ]
    )
    out = json.loads(capsys.readouterr().out)

    assert code == 0
    assert out["alert"] is True
    assert out["text"] == ""
    assert out["notification"]["dry_run"] is True
    assert calls == [["dms-visual-agent", "Texto demasiado largo para badge", "True"]]


def test_cli_respond_writes_response_state_atomically(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "config.json"
    config.write_text(json.dumps(default_config()), encoding="utf-8")
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "runtime"))
    state_path = default_state_path()
    save_state_atomic(transition_state(load_state(state_path), "active"), state_path)
    save_state_atomic(transition_state(load_state(state_path), "processing"), state_path)

    code = main(
        [
            "respond",
            "--text",
            "A",
            "--config",
            str(config),
            "--no-notify",
            "--write-state",
        ]
    )
    state = load_state(state_path)

    assert code == 0
    assert state["state"] == "response"
    assert state["text"] == "A"
    assert state["alert"] is False

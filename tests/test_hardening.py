from __future__ import annotations

import json
from pathlib import Path

import pytest

from dms_visual_agent.backends.base import BackendError
from dms_visual_agent.backends.gemini_api import GeminiApiBackend
from dms_visual_agent.cli import main
from dms_visual_agent.config import default_config
from dms_visual_agent.notify import NotificationError, send_notification
from dms_visual_agent.state import load_state


class FakeCompleted:
    def __init__(self, returncode: int = 0, stdout: str = "", stderr: str = ""):
        self.returncode = returncode
        self.stdout = stdout.encode("utf-8")
        self.stderr = stderr.encode("utf-8")


class FakeBackend:
    def __init__(self, response: str = "A", error: Exception | None = None):
        self.response = response
        self.error = error

    def send(self, image_path: str, prompt: str) -> str:
        if self.error is not None:
            raise self.error
        return self.response


def _set_runtime(monkeypatch, tmp_path: Path) -> Path:
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    return runtime


def _state_path(runtime: Path) -> Path:
    return runtime / "dms-visual-agent" / "state.json"


def _write_config(tmp_path: Path, **changes) -> Path:
    path = tmp_path / "config" / "dms-visual-agent" / "config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    config = default_config()
    config.update(changes)
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def _install_fake_capture(monkeypatch, runtime: Path, *, missing: str | None = None) -> Path:
    out_path = runtime / "dms-visual-agent" / "capture.png"

    def fake_run(
        argv,
        input=None,
        capture_output=True,
        check=False,
        stdin=None,
        stdout=None,
        stderr=None,
    ):
        if argv[0] == missing:
            raise FileNotFoundError(argv[0])
        if argv[0] == "slurp":
            return FakeCompleted(stdout="10,20 30x40\n")
        if argv[0] == "grim":
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(b"\x89PNG\r\n\x1a\nfake")
            return FakeCompleted()
        if argv[0] == "wl-copy":
            assert stdin is not None
            assert stdin.read() == out_path.read_bytes()
            return FakeCompleted()
        raise AssertionError(f"unexpected command: {argv}")

    monkeypatch.setattr("dms_visual_agent.capture.subprocess.run", fake_run)
    return out_path


def _patch_backend(monkeypatch, response: str = "A", error: Exception | None = None) -> None:
    backend = FakeBackend(response=response, error=error)
    monkeypatch.setattr(
        "dms_visual_agent.pipeline.create_backend", lambda config: backend
    )


def test_missing_grim_sets_error_and_reset_recovers(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime, missing="grim")

    code = main(["toggle"])
    assert code == 1
    assert "required command not found: grim" in capsys.readouterr().err
    state = load_state(_state_path(runtime))
    assert state["state"] == "error"
    assert "grim" in state["error"]

    code = main(["reset"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["state"] == "idle"
    assert load_state(_state_path(runtime))["state"] == "idle"


def test_missing_slurp_is_error_not_cancellation(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime, missing="slurp")

    code = main(["toggle"])
    assert code == 1
    assert "required command not found: slurp" in capsys.readouterr().err
    state = load_state(_state_path(runtime))
    assert state["state"] == "error"
    assert "slurp" in state["error"]


def test_missing_wl_copy_sets_error(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime, missing="wl-copy")

    code = main(["toggle"])
    assert code == 1
    assert "required command not found: wl-copy" in capsys.readouterr().err
    state = load_state(_state_path(runtime))
    assert state["state"] == "error"
    assert "wl-copy" in state["error"]


def test_backend_network_error_sets_error_and_reset_recovers(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime)
    _patch_backend(
        monkeypatch,
        error=BackendError("gemini api request failed: network error"),
    )

    code = main(["toggle"])
    assert code == 1
    assert "network error" in capsys.readouterr().err
    state = load_state(_state_path(runtime))
    assert state["state"] == "error"
    assert state["error"] == "gemini api request failed: network error"

    code = main(["reset"])
    assert code == 0
    assert load_state(_state_path(runtime))["state"] == "idle"


def test_missing_api_key_sets_error_state(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(
        "dms_visual_agent.backends.gemini_api.load_env_file", lambda: []
    )

    code = main(["toggle"])
    assert code == 1
    assert "GEMINI_API_KEY" in capsys.readouterr().err
    state = load_state(_state_path(runtime))
    assert state["state"] == "error"
    assert "GEMINI_API_KEY is not set" in state["error"]


def test_cdp_brave_unavailable_sets_error_state(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime)
    _write_config(tmp_path, backend="cdp_brave")

    code = main(["toggle"])
    assert code == 1
    assert "cdp_brave" in capsys.readouterr().err
    state = load_state(_state_path(runtime))
    assert state["state"] == "error"
    assert "not implemented in P05" in state["error"]


def test_toggle_long_response_sets_alert_and_notifies(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime)
    _patch_backend(monkeypatch, response="A, B, C, D")
    notified: list[tuple[str, str]] = []

    def fake_notify(title: str, body: str) -> dict:
        notified.append((title, body))
        return {"sent": True}

    monkeypatch.setattr("dms_visual_agent.pipeline.send_notification", fake_notify)

    code = main(["toggle"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["state"] == "response"
    assert payload["alert"] is True
    assert payload["text"] == ""
    assert payload["notified"] is True
    assert notified == [("dms-visual-agent", "A, B, C, D")]
    saved = load_state(_state_path(runtime))
    assert saved["state"] == "response"
    assert saved["alert"] is True
    assert saved["text"] == ""


def test_notification_failure_keeps_response_state(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime)
    _patch_backend(monkeypatch, response="A, B, C, D")

    def failing_notify(title: str, body: str) -> dict:
        raise NotificationError("notify-send failed")

    monkeypatch.setattr("dms_visual_agent.pipeline.send_notification", failing_notify)

    code = main(["toggle"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["state"] == "response"
    assert payload["alert"] is True
    assert payload["notification_error"] == "notify-send failed"
    saved = load_state(_state_path(runtime))
    assert saved["state"] == "response"
    assert saved["alert"] is True


def test_reset_recovers_corrupt_state_file(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    path = _state_path(runtime)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not valid json", encoding="utf-8")

    code = main(["reset"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["state"] == "idle"
    assert load_state(path)["state"] == "idle"


def test_malformed_default_config_is_not_masked(monkeypatch, tmp_path, capsys):
    _set_runtime(monkeypatch, tmp_path)
    config_path = tmp_path / "config" / "dms-visual-agent" / "config.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text("{broken", encoding="utf-8")

    code = main(["toggle"])
    assert code == 1
    assert "config" in capsys.readouterr().err.lower()


def test_doctor_reports_missing_and_passes(monkeypatch, tmp_path, capsys):
    _set_runtime(monkeypatch, tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("dms_visual_agent.doctor.load_env_file", lambda: [])
    monkeypatch.setattr("dms_visual_agent.doctor.shutil.which", lambda name: None)

    code = main(["doctor"])
    assert code == 1
    report = json.loads(capsys.readouterr().out.strip())
    assert report["ok"] is False
    assert set(report["missing_required"]) >= {
        "slurp",
        "grim",
        "wl-copy",
        "notify-send",
        "api_key",
    }

    monkeypatch.setattr(
        "dms_visual_agent.doctor.shutil.which", lambda name: f"/usr/bin/{name}"
    )
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")

    code = main(["doctor"])
    assert code == 0
    out = capsys.readouterr().out.strip()
    report = json.loads(out)
    assert report["ok"] is True
    assert report["missing_required"] == []
    assert "secret-test-key" not in out


def test_doctor_flags_invalid_config(monkeypatch, tmp_path, capsys):
    _set_runtime(monkeypatch, tmp_path)
    config_path = tmp_path / "config" / "dms-visual-agent" / "config.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text("{broken", encoding="utf-8")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr("dms_visual_agent.doctor.load_env_file", lambda: [])
    monkeypatch.setattr(
        "dms_visual_agent.doctor.shutil.which", lambda name: f"/usr/bin/{name}"
    )

    code = main(["doctor"])
    assert code == 1
    report = json.loads(capsys.readouterr().out.strip())
    assert report["ok"] is False
    assert "config" in report["missing_required"]


def test_notify_missing_executable_becomes_notification_error():
    def failing_runner(command):
        raise FileNotFoundError(command[0])

    with pytest.raises(NotificationError, match="notify-send"):
        send_notification("dms-visual-agent", "texto", runner=failing_runner)


def test_gemini_backend_oserror_becomes_network_error(monkeypatch, tmp_path):
    config = default_config()
    config["gemini_api"]["api_key_env"] = "TEST_GEMINI_KEY"
    monkeypatch.setenv("TEST_GEMINI_KEY", "secret-test-key")
    monkeypatch.setattr(
        "dms_visual_agent.backends.gemini_api.load_env_file", lambda: []
    )
    image = tmp_path / "sample.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\nfake")

    def failing_request(url, body, headers, timeout):
        raise OSError("connection reset")

    backend = GeminiApiBackend(config, request=failing_request)
    with pytest.raises(BackendError, match="network error"):
        backend.send(str(image), "prompt")


def test_toggle_ignores_when_single_instance_lock_held(monkeypatch, tmp_path, capsys, caplog):
    import fcntl
    import logging

    runtime = _set_runtime(monkeypatch, tmp_path)
    lock_path = runtime / "dms-visual-agent" / "toggle.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    with lock_path.open("w", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            with caplog.at_level(logging.INFO, logger="dms_visual_agent.cli"):
                code = main(["toggle"])
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)

    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["ignored"] is True
    assert payload["reason"] == "locked"
    assert "toggle ignored" in caplog.text


def test_toggle_with_explicit_config_uses_custom_prompt(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    _install_fake_capture(monkeypatch, runtime)
    cfg_path = _write_config(tmp_path, prompt="CUSTOM_PROMPT", max_badge_chars=5)
    seen_prompts: list[str] = []

    class CapturingBackend:
        def send(self, image_path: str, prompt: str) -> str:
            seen_prompts.append(prompt)
            return "B"

    monkeypatch.setattr(
        "dms_visual_agent.pipeline.create_backend", lambda config: CapturingBackend()
    )

    code = main(["toggle", "--config", str(cfg_path)])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["text"] == "B"
    assert seen_prompts == ["CUSTOM_PROMPT"]

    code = main(["reset", "--config", str(cfg_path)])
    assert code == 0
    assert json.loads(capsys.readouterr().out.strip())["state"] == "idle"

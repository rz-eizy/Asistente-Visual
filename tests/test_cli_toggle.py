import json
import subprocess
from pathlib import Path

from dms_visual_agent.cli import main
from dms_visual_agent.state import default_state, load_state, save_state_atomic


class FakeCompleted:
    def __init__(self, returncode: int = 0, stdout: str = "", stderr: str = ""):
        self.returncode = returncode
        self.stdout = stdout.encode("utf-8")
        self.stderr = stderr.encode("utf-8")


def _set_runtime(monkeypatch, tmp_path: Path) -> Path:
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    return runtime


def test_toggle_resets_response_state(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    state_path = runtime / "dms-visual-agent" / "state.json"
    state = default_state()
    state["state"] = "response"
    state["text"] = "A"
    save_state_atomic(state, state_path)

    code = main(["toggle"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["state"] == "idle"


def test_reset_is_idempotent_for_idle(monkeypatch, tmp_path, capsys):
    _set_runtime(monkeypatch, tmp_path)
    code = main(["reset"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["state"] == "idle"


def test_reset_active_returns_idle(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    state_path = runtime / "dms-visual-agent" / "state.json"
    state = default_state()
    state["state"] = "active"
    save_state_atomic(state, state_path)

    code = main(["reset"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["state"] == "idle"
    assert load_state(state_path)["state"] == "idle"


def test_toggle_ignored_during_processing(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    state_path = runtime / "dms-visual-agent" / "state.json"
    state = default_state()
    state["state"] = "processing"
    save_state_atomic(state, state_path)

    code = main(["toggle"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["ignored"] is True
    assert payload["state"] == "processing"


class FakeBackend:
    def send(self, image_path: str, prompt: str) -> str:
        return "A"


def test_toggle_from_idle_captures_and_stores_response(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    state_path = runtime / "dms-visual-agent" / "state.json"
    out_path = runtime / "dms-visual-agent" / "capture.png"
    monkeypatch.setattr(
        "dms_visual_agent.pipeline.create_backend", lambda config: FakeBackend()
    )

    def fake_run(
        argv,
        input=None,
        capture_output=True,
        check=False,
        stdin=None,
        stdout=None,
        stderr=None,
    ):
        if argv[0] == "slurp":
            return FakeCompleted(stdout="10,20 30x40\n")
        if argv[0] == "grim":
            out_path.write_bytes(b"\x89PNG\r\n\x1a\nfake")
            return FakeCompleted()
        if argv[0] == "wl-copy":
            assert stdin is not None
            assert stdin.read() == out_path.read_bytes()
            return FakeCompleted()
        raise AssertionError(f"unexpected command: {argv}")

    monkeypatch.setattr("dms_visual_agent.capture.subprocess.run", fake_run)

    code = main(["toggle"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["ok"] is True
    assert payload["state"] == "response"
    assert payload["text"] == "A"
    saved = load_state(state_path)
    assert saved["state"] == "response"
    assert saved["text"] == "A"
    assert saved["alert"] is False


def test_toggle_from_idle_cancel_returns_idle(monkeypatch, tmp_path, capsys):
    runtime = _set_runtime(monkeypatch, tmp_path)
    state_path = runtime / "dms-visual-agent" / "state.json"

    def fake_run(
        argv,
        input=None,
        capture_output=True,
        check=False,
        stdin=None,
        stdout=None,
        stderr=None,
    ):
        if argv[0] == "slurp":
            assert stdin == subprocess.DEVNULL
            return FakeCompleted(returncode=1, stderr="cancelled")
        raise AssertionError(f"unexpected command: {argv}")

    monkeypatch.setattr("dms_visual_agent.capture.subprocess.run", fake_run)

    code = main(["toggle"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out.strip())
    assert payload["cancelled"] is True
    assert load_state(state_path)["state"] == "idle"

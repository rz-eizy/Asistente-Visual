import json
from pathlib import Path

from dms_visual_agent.cli import main
from dms_visual_agent.state import default_state, save_state_atomic


def _set_runtime(monkeypatch, tmp_path: Path) -> Path:
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(runtime))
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

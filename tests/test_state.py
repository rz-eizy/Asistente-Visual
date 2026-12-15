from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from dms_visual_agent.state import (
    STATES,
    TransitionError,
    can_transition,
    default_state,
    default_state_path,
    load_state,
    normalize_state,
    save_state_atomic,
    transition_state,
)


def test_default_state_is_valid_idle() -> None:
    state = default_state()
    normalized = normalize_state(state)
    assert normalized["state"] == "idle"
    assert normalized["text"] == ""
    assert normalized["alert"] is False
    assert normalized["error"] is None


@pytest.mark.parametrize(
    ("current", "target"),
    [
        ("idle", "active"),
        ("active", "processing"),
        ("active", "error"),
        ("active", "idle"),
        ("processing", "response"),
        ("processing", "error"),
        ("response", "idle"),
        ("error", "idle"),
    ],
)
def test_valid_transitions(current: str, target: str) -> None:
    assert can_transition(current, target) is True
    state = default_state()
    state["state"] = current
    if current == "error":
        state["error"] = "boom"
    if current == "response":
        state["text"] = "A"
    nxt = transition_state(state, target, text="A" if target == "response" else None,
                           alert=False, error="boom" if target == "error" else None)
    assert nxt["state"] == target


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (current, target)
        for current in STATES
        for target in STATES
        if target not in {
            "active" if current == "idle" else None,
            *({
                "processing", "error", "idle"
            } if current == "active" else set()),
            *({"response", "error"} if current == "processing" else set()),
            *({"idle"} if current == "response" else set()),
            *({"idle"} if current == "error" else set()),
        }
        and not (current == "idle" and target == "active")
    ],
)
def test_invalid_transitions_raise(current: str, target: str) -> None:
    # Build a minimal valid current state for each case.
    state = default_state()
    state["state"] = current
    if current == "error":
        state["error"] = "boom"
    if current == "response":
        state["text"] = "A"
        state["alert"] = False
    if current == target:
        # self-transition is not allowed by our explicit table
        pass
    assert can_transition(current, target) is False
    with pytest.raises(TransitionError):
        transition_state(state, target)


def test_invalid_transition_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    state = default_state()
    with caplog.at_level("WARNING"):
        with pytest.raises(TransitionError):
            transition_state(state, "processing")
    assert any("invalid_state_transition" in rec.message for rec in caplog.records)


def test_save_state_atomic_writes_json(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    state = default_state()
    state["state"] = "response"
    state["text"] = "A,B"
    state["alert"] = False
    saved = save_state_atomic(state, path)
    assert saved == path
    assert path.exists()
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["state"] == "response"
    assert loaded["text"] == "A,B"
    # no temp files left behind
    leftovers = list(tmp_path.glob(".tmp-state-*"))
    assert leftovers == []


def test_save_state_atomic_replaces_existing_file(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    first = default_state()
    first["state"] = "active"
    save_state_atomic(first, path)
    second = default_state()
    second["state"] = "processing"
    save_state_atomic(second, path)
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["state"] == "processing"


def test_load_state_missing_returns_default(tmp_path: Path) -> None:
    path = tmp_path / "missing.json"
    loaded = load_state(path)
    assert loaded["state"] == "idle"


def test_load_state_rejects_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "state.json"
    path.write_text("{bad", encoding="utf-8")
    with pytest.raises(Exception) as exc:
        load_state(path)
    assert "not valid JSON" in str(exc.value)


def test_default_state_path_uses_xdg_runtime_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    p = default_state_path()
    assert p == tmp_path / "dms-visual-agent" / "state.json"


def test_error_state_requires_error_message() -> None:
    bad = default_state()
    bad["state"] = "error"
    bad["error"] = None
    with pytest.raises(Exception) as exc:
        normalize_state(bad)
    assert "state.error must be set" in str(exc.value)


def test_atomic_write_cleans_temp_on_replace_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "state.json"
    state = default_state()

    real_replace = os.replace

    def boom(src: str, dst: str) -> None:
        raise OSError("simulated replace failure")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        save_state_atomic(state, path)

    # restore just in case (monkeypatch will also restore)
    monkeypatch.setattr(os, "replace", real_replace)
    leftovers = list(tmp_path.glob(".tmp-state-*"))
    assert leftovers == []
    assert not path.exists()

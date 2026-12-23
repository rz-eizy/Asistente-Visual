from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from dms_visual_agent.capture import CaptureError, build_capture_commands, run_capture
from dms_visual_agent.config import default_config
from dms_visual_agent.state import default_state, load_state, save_state_atomic


class FakeCompleted:
    def __init__(
        self,
        returncode: int = 0,
        stdout: str = "",
        stderr: str = "",
        stdout_bytes: bytes | None = None,
    ):
        self.returncode = returncode
        self.stdout = (
            stdout_bytes if stdout_bytes is not None else stdout.encode("utf-8")
        )
        self.stderr = stderr.encode("utf-8")


def test_build_capture_commands_region() -> None:
    cmds = build_capture_commands(mode="region", output_path="/tmp/x.png", geometry="1,2 3x4")
    assert cmds["slurp"] == ["slurp"]
    assert cmds["grim"] == ["grim", "-g", "1,2 3x4", "-t", "png", "/tmp/x.png"]
    assert cmds["wl_copy"] == ["wl-copy", "--type", "image/png"]


def test_build_capture_commands_fullscreen() -> None:
    cmds = build_capture_commands(mode="fullscreen", output_path="/tmp/x.png")
    assert "slurp" not in cmds
    assert cmds["grim"][0] == "grim"


def test_run_capture_dry_run_prints_commands(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    cfg = default_config()
    cfg["capture_mode"] = "region"
    res = run_capture(cfg, dry_run=True, output_path=tmp_path / "cap.png")
    out = capsys.readouterr().out
    assert "slurp:" in out
    assert "grim:" in out
    assert "wl_copy:" in out
    assert res["dry_run"] is True


def test_run_capture_region_success(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cfg = default_config()
    cfg["capture_mode"] = "region"
    out_path = tmp_path / "cap.png"
    state_path = tmp_path / "state.json"
    save_state_atomic(default_state(), state_path)

    calls: list[list[str]] = []
    captured_stdin: list[tuple[list[str], object, object]] = []

    def fake_run(
        argv,
        input=None,
        capture_output=True,
        check=False,
        stdin=None,
        stdout=None,
        stderr=None,
    ):
        calls.append(argv)
        captured_stdin.append((argv, input, stdin))
        if argv[0] == "slurp":
            return FakeCompleted(returncode=0, stdout="10,20 30x40\n")
        if argv[0] == "grim":
            out_path.write_bytes(b"\x89PNG\r\n\x1a\nfake")
            return FakeCompleted(returncode=0)
        if argv[0] == "wl-copy":
            if input is not None:
                data = input
            else:
                assert stdin is not None
                data = stdin.read()
            assert data == out_path.read_bytes()
            return FakeCompleted(returncode=0)
        raise AssertionError(f"unexpected command: {argv}")

    monkeypatch.setattr("dms_visual_agent.capture.subprocess.run", fake_run)
    res = run_capture(cfg, dry_run=False, output_path=out_path, state_path=state_path)

    assert res["ok"] is True
    assert res["cancelled"] is False
    assert out_path.exists()
    assert out_path.stat().st_size > 0
    assert calls[0] == ["slurp"]
    assert calls[1][:3] == ["grim", "-g", "10,20 30x40"]
    assert calls[2] == ["wl-copy", "--type", "image/png"]
    for argv, input_bytes, stdin in captured_stdin[:2]:
        assert argv[0] in {"slurp", "grim"}
        assert input_bytes is None
        assert stdin == subprocess.DEVNULL
    st = load_state(state_path)
    assert st["state"] == "active"


def test_run_capture_region_cancel_returns_idle(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg = default_config()
    cfg["capture_mode"] = "region"
    out_path = tmp_path / "cap.png"
    state_path = tmp_path / "state.json"
    save_state_atomic(default_state(), state_path)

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
            return FakeCompleted(returncode=1, stderr="cancelled")
        raise AssertionError("grim/wl-copy should not run when slurp is cancelled")

    monkeypatch.setattr("dms_visual_agent.capture.subprocess.run", fake_run)
    res = run_capture(cfg, dry_run=False, output_path=out_path, state_path=state_path)

    assert res["ok"] is False
    assert res["cancelled"] is True
    assert not out_path.exists()
    st = load_state(state_path)
    assert st["state"] == "idle"
    assert st["error"] is None


def test_run_capture_grim_failure_sets_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg = default_config()
    cfg["capture_mode"] = "fullscreen"
    out_path = tmp_path / "cap.png"
    state_path = tmp_path / "state.json"
    save_state_atomic(default_state(), state_path)

    def fake_run(
        argv,
        input=None,
        capture_output=True,
        check=False,
        stdin=None,
        stdout=None,
        stderr=None,
    ):
        if argv[0] == "grim":
            return FakeCompleted(returncode=1, stderr="grim failed")
        raise AssertionError("unexpected command")

    monkeypatch.setattr("dms_visual_agent.capture.subprocess.run", fake_run)
    with pytest.raises(CaptureError):
        run_capture(cfg, dry_run=False, output_path=out_path, state_path=state_path)

    st = load_state(state_path)
    assert st["state"] == "error"
    assert "grim failed" in (st["error"] or "")

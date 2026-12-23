"""State machine and shared state persistence for dms-visual-agent."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

STATES = ("idle", "active", "processing", "response", "error")
TERMINAL_RESET_STATES = {"response", "error"}
STATE_FILE_NAME = "state.json"
STATE_DIR_NAME = "dms-visual-agent"

VALID_TRANSITIONS: dict[str, set[str]] = {
    "idle": {"active"},
    "active": {"processing", "error", "idle"},  # idle on user cancel/cleanup path
    "processing": {"response", "error"},
    "response": {"idle"},
    "error": {"idle"},
}

logger = logging.getLogger(__name__)


class StateError(ValueError):
    """Raised when state data is invalid."""


class TransitionError(StateError):
    """Raised when a state transition is not allowed."""


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def get_xdg_runtime_dir() -> Path:
    raw = os.environ.get("XDG_RUNTIME_DIR")
    if raw:
        return Path(raw)
    # Fallback keeps tool usable in tests/dev; production should provide XDG_RUNTIME_DIR.
    return Path("/tmp")


def default_state_path() -> Path:
    return get_xdg_runtime_dir() / STATE_DIR_NAME / STATE_FILE_NAME


def default_state() -> dict[str, Any]:
    return {
        "state": "idle",
        "text": "",
        "alert": False,
        "updated_at": utc_now_iso(),
        "error": None,
    }


def _expect_bool(value: Any, *, ctx: str) -> bool:
    if not isinstance(value, bool):
        raise StateError(f"{ctx} must be a boolean")
    return value


def _expect_str(value: Any, *, ctx: str) -> str:
    if not isinstance(value, str):
        raise StateError(f"{ctx} must be a string")
    return value


def normalize_state(data: Any) -> dict[str, Any]:
    """Validate and normalize a state payload."""
    if not isinstance(data, dict):
        raise StateError("state payload must be a JSON object")

    allowed = {"state", "text", "alert", "updated_at", "error"}
    unknown = sorted(set(data.keys()) - allowed)
    if unknown:
        raise StateError(f"state payload has unknown keys: {', '.join(unknown)}")
    missing = sorted(allowed - set(data.keys()))
    if missing:
        raise StateError(f"state payload missing keys: {', '.join(missing)}")

    state_name = _expect_str(data["state"], ctx="state.state")
    if state_name not in STATES:
        raise StateError(f"state.state must be one of: {', '.join(STATES)}")

    text = _expect_str(data["text"], ctx="state.text")
    alert = _expect_bool(data["alert"], ctx="state.alert")
    updated_at = _expect_str(data["updated_at"], ctx="state.updated_at")
    if not updated_at.strip():
        raise StateError("state.updated_at must not be empty")

    error = data["error"]
    if error is not None and not isinstance(error, str):
        raise StateError("state.error must be a string or null")
    if state_name == "error" and not error:
        raise StateError("state.error must be set when state is 'error'")
    if state_name != "error" and error is not None:
        raise StateError("state.error must be null unless state is 'error'")
    if state_name != "response" and alert:
        raise StateError("state.alert may be true only in 'response' state")

    return {
        "state": state_name,
        "text": text,
        "alert": alert,
        "updated_at": updated_at,
        "error": error,
    }


def can_transition(current: str, target: str) -> bool:
    if current not in STATES or target not in STATES:
        return False
    return target in VALID_TRANSITIONS[current]


def transition_state(
    current: dict[str, Any],
    target: str,
    *,
    text: str | None = None,
    alert: bool | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    """Return a new normalized state after validating the transition."""
    cur = normalize_state(current)
    current_name = cur["state"]
    if target not in STATES:
        raise StateError(f"target state must be one of: {', '.join(STATES)}")
    if not can_transition(current_name, target):
        logger.warning("invalid_state_transition current=%s target=%s", current_name, target)
        raise TransitionError(f"invalid transition: {current_name} -> {target}")

    next_state: dict[str, Any] = {
        "state": target,
        "text": "" if text is None else text,
        "alert": False if alert is None else alert,
        "updated_at": utc_now_iso(),
        "error": error,
    }

    # Defaults for known states when caller omits fields.
    if target == "response":
        next_state["text"] = cur["text"] if text is None else text
        next_state["alert"] = cur["alert"] if alert is None else alert
        next_state["error"] = None
    elif target == "error":
        next_state["text"] = "" if text is None else text
        next_state["alert"] = False
        if error is None or not str(error).strip():
            next_state["error"] = "unknown error"
        else:
            next_state["error"] = str(error)
    elif target == "idle":
        next_state["text"] = "" if text is None else text
        next_state["alert"] = False
        next_state["error"] = None
    elif target in {"active", "processing"}:
        next_state["text"] = "" if text is None else text
        next_state["alert"] = False
        next_state["error"] = None

    return normalize_state(next_state)


def load_state(path: str | Path | None = None) -> dict[str, Any]:
    """Load state JSON from disk. Returns default state when file does not exist."""
    state_path = Path(path) if path is not None else default_state_path()
    try:
        raw = state_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return default_state()
    except OSError as exc:
        raise StateError(f"state file could not be read: {state_path}: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise StateError(
            f"state file is not valid JSON: {state_path}: line {exc.lineno}, column {exc.colno}"
        ) from exc
    return normalize_state(data)


def save_state_atomic(state: dict[str, Any], path: str | Path | None = None) -> Path:
    """Atomically write normalized state JSON to disk (temp file + fsync + rename)."""
    state_path = Path(path) if path is not None else default_state_path()
    normalized = normalize_state(state)
    state_path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-state-", dir=str(state_path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(normalized, fh, ensure_ascii=False, separators=(",", ":"))
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, state_path)
        # Best effort to persist directory entry metadata.
        try:
            dir_fd = os.open(state_path.parent, os.O_RDONLY)
        except OSError:
            dir_fd = None
        if dir_fd is not None:
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise
    return state_path

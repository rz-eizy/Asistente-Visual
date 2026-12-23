"""End-to-end capture processing pipeline."""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .backends import BackendError, create_backend
from .config import ConfigError
from .notify import NotificationError, send_notification
from .response import ResponseError, build_response_payload
from .state import (
    StateError,
    TransitionError,
    default_state_path,
    load_state,
    save_state_atomic,
    transition_state,
)

logger = logging.getLogger(__name__)

Notifier = Callable[[str, str], dict[str, Any]]


def process_capture(
    config: dict[str, Any],
    image_path: str | Path,
    *,
    state_path: str | Path | None = None,
    backend: Any | None = None,
    notifier: Notifier | None = None,
    notify: bool = True,
) -> dict[str, Any]:
    """Send a captured image to the configured backend and store the response.

    Valid transitions: active -> processing -> response (or processing -> error).
    A notification failure for a long response is logged as a warning and does
    not discard the response state.
    """
    st_path = Path(state_path) if state_path is not None else default_state_path()
    current = load_state(st_path)
    if current["state"] != "active":
        raise StateError(
            f"process_capture requires current state 'active', got '{current['state']}'"
        )

    processing = transition_state(current, "processing")
    save_state_atomic(processing, st_path)

    try:
        backend_impl = backend if backend is not None else create_backend(config)
        raw_text = backend_impl.send(str(image_path), config["prompt"])
        payload = build_response_payload(raw_text, config["max_badge_chars"])
    except (BackendError, ResponseError, ConfigError, StateError, TransitionError) as exc:
        message = str(exc) or type(exc).__name__
        error_state = transition_state(processing, "error", error=message)
        save_state_atomic(error_state, st_path)
        raise
    except OSError as exc:
        message = f"processing I/O error: {exc.strerror or exc}"
        error_state = transition_state(processing, "error", error=message)
        save_state_atomic(error_state, st_path)
        raise BackendError(message) from exc
    except Exception as exc:
        message = f"processing failed: {exc}"
        error_state = transition_state(processing, "error", error=message)
        save_state_atomic(error_state, st_path)
        raise BackendError(message) from exc

    response_state = transition_state(
        processing,
        "response",
        text=payload["text"],
        alert=payload["alert"],
    )
    save_state_atomic(response_state, st_path)

    notification = None
    notification_error = None
    if payload["alert"] and notify:
        send = notifier if notifier is not None else send_notification
        try:
            notification = send("dms-visual-agent", payload["full_text"])
        except NotificationError as exc:
            notification_error = str(exc)
            logger.warning("notification failed for long response: %s", notification_error)

    return {
        "ok": True,
        "state": "response",
        "text": payload["text"],
        "alert": payload["alert"],
        "normalized_length": len(payload["normalized"]),
        "notified": bool(notification and notification.get("sent")),
        "notification_error": notification_error,
        "state_path": str(st_path),
    }

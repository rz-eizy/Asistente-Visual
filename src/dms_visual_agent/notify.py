"""Notification helpers for dms-visual-agent."""

from __future__ import annotations

import logging
import shutil
import subprocess
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

Runner = Callable[[list[str]], subprocess.CompletedProcess[str]]


class NotificationError(RuntimeError):
    """Raised when a notification cannot be delivered."""


def _default_runner(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=False, capture_output=True, text=True)


def send_notification(
    title: str,
    body: str,
    *,
    runner: Runner | None = None,
    dry_run: bool = False,
    notify_send_path: str | None = None,
) -> dict[str, Any]:
    """Send a desktop notification using notify-send.

    The notification body may contain the full model response, so this function
    never logs or returns the body content.
    """
    if not isinstance(title, str) or not title.strip():
        raise NotificationError("notification title must be a non-empty string")
    if not isinstance(body, str) or not body.strip():
        raise NotificationError("notification body must be a non-empty string")

    executable = notify_send_path or shutil.which("notify-send") or "notify-send"
    command = [executable, "--app-name=dms-visual-agent", title, body]
    result: dict[str, Any] = {
        "sent": False,
        "dry_run": dry_run,
        "command": command[:3],
        "body_length": len(body),
    }

    if dry_run:
        logger.info("notification dry-run body_length=%s", len(body))
        return result

    run = runner or _default_runner
    try:
        completed = run(command)
    except FileNotFoundError as exc:
        raise NotificationError("required command not found: notify-send") from exc
    except OSError as exc:
        raise NotificationError(
            f"could not execute notify-send: {exc.strerror or exc}"
        ) from exc
    result["returncode"] = completed.returncode
    if completed.returncode != 0:
        stderr = (completed.stderr or "").strip()
        detail = f": {stderr}" if stderr else ""
        logger.warning(
            "notification failed returncode=%s body_length=%s",
            completed.returncode,
            len(body),
        )
        raise NotificationError(f"notify-send failed with exit code {completed.returncode}{detail}")

    logger.info("notification sent body_length=%s", len(body))
    result["sent"] = True
    return result

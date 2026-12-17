"""Response normalization and badge/alert decision logic."""

from __future__ import annotations

from typing import Any


class ResponseError(ValueError):
    """Raised when a response cannot be normalized or applied."""


def normalize_response(text: str) -> str:
    """Normalize model output: strip and collapse whitespace."""
    if not isinstance(text, str):
        raise ResponseError("response text must be a string")
    normalized = " ".join(text.split())
    if not normalized:
        raise ResponseError("response text must not be empty")
    return normalized


def build_response_payload(text: str, max_badge_chars: int) -> dict[str, Any]:
    """Build the badge/alert payload for a normalized response.

    Returns a dict with:
    - normalized: full normalized text
    - text: text to show in the badge (full text when short, empty when alert)
    - alert: whether a notification should be used
    - full_text: full normalized text (for notifications)
    """
    if isinstance(max_badge_chars, bool) or not isinstance(max_badge_chars, int):
        raise ResponseError("max_badge_chars must be an integer")
    if max_badge_chars < 1:
        raise ResponseError("max_badge_chars must be >= 1")

    normalized = normalize_response(text)
    alert = len(normalized) > max_badge_chars
    return {
        "normalized": normalized,
        "text": "" if alert else normalized,
        "alert": alert,
        "full_text": normalized,
    }

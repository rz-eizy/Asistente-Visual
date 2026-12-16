"""Brave + CDP backend (not selected in P05)."""

from __future__ import annotations

from typing import Any

from .base import BackendError


class CdpBraveBackend:
    """Placeholder for the alternative browser-based backend."""

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config = config or {}

    def send(self, image_path: str, prompt: str) -> str:
        raise BackendError(
            "cdp_brave backend was not implemented in P05; selected backend is gemini_api"
        )

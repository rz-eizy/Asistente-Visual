"""Backend implementations for dms-visual-agent."""

from __future__ import annotations

from typing import Any

from .base import Backend, BackendError
from .cdp_brave import CdpBraveBackend
from .gemini_api import GeminiApiBackend, RequestCallable


def create_backend(config: dict[str, Any], *, request: RequestCallable | None = None) -> Backend:
    """Create the backend selected by config.json."""
    name = config.get("backend")
    if name == "gemini_api":
        return GeminiApiBackend(config, request=request)
    if name == "cdp_brave":
        return CdpBraveBackend(config)
    raise BackendError(f"unknown backend: {name}")


__all__ = [
    "Backend",
    "BackendError",
    "CdpBraveBackend",
    "GeminiApiBackend",
    "RequestCallable",
    "create_backend",
]

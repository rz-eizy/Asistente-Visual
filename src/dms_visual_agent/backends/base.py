"""Backend interface for dms-visual-agent."""

from __future__ import annotations

from typing import Protocol


class BackendError(RuntimeError):
    """Raised when a backend cannot complete a request."""


class Backend(Protocol):
    """Interface for assistant backends."""

    def send(self, image_path: str, prompt: str) -> str:
        """Send an image + prompt and return the model response text."""
        raise NotImplementedError

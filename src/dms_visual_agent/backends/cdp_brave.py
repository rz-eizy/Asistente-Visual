"""Brave + CDP backend (stub for P05)."""

from __future__ import annotations


class CdpBraveBackend:
    """Backend implementation using a local Brave CDP session."""

    def send(self, image_path: str, prompt: str) -> str:
        raise NotImplementedError("CDP backend is implemented in phase P05")

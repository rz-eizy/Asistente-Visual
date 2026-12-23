"""Gemini API backend using the official HTTPS endpoint."""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..config import load_env_file
from .base import BackendError

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
ALLOWED_MIME_TYPES = {"image/png", "image/jpeg", "image/webp"}
RequestCallable = Callable[[str, bytes, dict[str, str], int], bytes]


def _http_request(url: str, body: bytes, headers: dict[str, str], timeout: int) -> bytes:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _decode_response(payload: bytes) -> str:
    try:
        data: Any = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackendError("gemini api returned invalid JSON") from exc

    candidates = data.get("candidates") if isinstance(data, dict) else None
    if not isinstance(candidates, list) or not candidates:
        raise BackendError("gemini api returned no candidates")

    first = candidates[0]
    content = first.get("content") if isinstance(first, dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        raise BackendError("gemini api response has no content parts")

    texts = [
        part["text"]
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ]
    text = "\n".join(value for value in texts if value.strip()).strip()
    if not text:
        raise BackendError("gemini api returned empty text")
    return text


class GeminiApiBackend:
    """Backend implementation using the official Gemini API."""

    def __init__(self, config: dict[str, Any], *, request: RequestCallable | None = None) -> None:
        gemini = config.get("gemini_api")
        if not isinstance(gemini, dict):
            raise BackendError("config.gemini_api must be an object")

        self.model = gemini.get("model")
        self.api_key_env = gemini.get("api_key_env")
        self.timeout = config.get("timeout_seconds")

        if not isinstance(self.model, str) or not self.model.strip():
            raise BackendError("config.gemini_api.model must be a non-empty string")
        if not isinstance(self.api_key_env, str) or not self.api_key_env.strip():
            raise BackendError("config.gemini_api.api_key_env must be a non-empty string")
        if isinstance(self.timeout, bool) or not isinstance(self.timeout, int) or self.timeout < 1:
            raise BackendError("config.timeout_seconds must be an integer >= 1")

        self._request = request or _http_request

    def _image_data(self, image_path: str) -> tuple[bytes, str]:
        path = Path(image_path).expanduser()
        if not path.is_file():
            raise BackendError(f"image file not found: {path.name}")

        mime_type, _ = mimetypes.guess_type(path.name)
        if mime_type not in ALLOWED_MIME_TYPES:
            raise BackendError(f"unsupported image type: {path.suffix or path.name}")

        try:
            data = path.read_bytes()
        except OSError as exc:
            raise BackendError(f"image file could not be read: {path.name}") from exc
        if not data:
            raise BackendError(f"image file is empty: {path.name}")
        return data, mime_type

    def _endpoint(self) -> str:
        return f"{API_BASE}/models/{self.model}:generateContent"

    def _build_body(self, data: bytes, mime_type: str, prompt: str) -> bytes:
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inlineData": {
                                "mimeType": mime_type,
                                "data": base64.b64encode(data).decode("ascii"),
                            }
                        },
                    ]
                }
            ]
        }
        return json.dumps(payload, ensure_ascii=False).encode("utf-8")

    def preview(self, image_path: str, prompt: str) -> dict[str, Any]:
        """Describe the request without revealing the API key or image payload."""
        if not isinstance(prompt, str) or not prompt.strip():
            raise BackendError("prompt must be a non-empty string")
        data, mime_type = self._image_data(image_path)
        return {
            "method": "POST",
            "url": self._endpoint(),
            "model": self.model,
            "timeout_seconds": self.timeout,
            "mime_type": mime_type,
            "image_bytes": len(data),
            "prompt_chars": len(prompt),
            "payload_bytes": len(self._build_body(data, mime_type, prompt)),
        }

    def send(self, image_path: str, prompt: str) -> str:
        """Send an image + prompt and return the response text."""
        if not isinstance(prompt, str) or not prompt.strip():
            raise BackendError("prompt must be a non-empty string")

        load_env_file()
        api_key = os.environ.get(self.api_key_env)
        if not api_key:
            raise BackendError(f"environment variable {self.api_key_env} is not set")

        data, mime_type = self._image_data(image_path)
        body = self._build_body(data, mime_type, prompt)
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }

        try:
            raw = self._request(self._endpoint(), body, headers, self.timeout)
        except urllib.error.HTTPError as exc:
            raise BackendError(f"gemini api request failed: HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise BackendError("gemini api request failed: network error") from exc
        except TimeoutError as exc:
            raise BackendError("gemini api request timed out") from exc
        except OSError as exc:
            raise BackendError("gemini api request failed: network error") from exc

        return _decode_response(raw)

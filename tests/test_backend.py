from __future__ import annotations

import base64
import json
import urllib.error
from pathlib import Path
from typing import Any

import pytest

from dms_visual_agent.backends import (
    BackendError,
    CdpBraveBackend,
    GeminiApiBackend,
    create_backend,
)
from dms_visual_agent.cli import main
from dms_visual_agent.config import default_config, load_env_file

SAMPLE_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)


class FakeTransport:
    def __init__(self, response: bytes, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def __call__(self, url: str, body: bytes, headers: dict[str, str], timeout: int) -> bytes:
        self.calls.append(
            {"url": url, "body": body, "headers": headers, "timeout": timeout}
        )
        if self.error is not None:
            raise self.error
        return self.response


def _sample_image(tmp_path: Path, name: str = "sample.png") -> Path:
    path = tmp_path / name
    path.write_bytes(SAMPLE_PNG)
    return path


def _test_config(*, timeout: int = 60) -> dict[str, Any]:
    config = default_config()
    config["gemini_api"]["api_key_env"] = "TEST_GEMINI_KEY"
    config["timeout_seconds"] = timeout
    return config


def _api_response(text: str = "A, B") -> bytes:
    payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": text},
                        {"text": ""},
                    ]
                }
            }
        ]
    }
    return json.dumps(payload).encode("utf-8")


def test_default_config_creates_gemini_backend() -> None:
    backend = create_backend(default_config())
    assert isinstance(backend, GeminiApiBackend)


def test_cdp_backend_raises_clear_error() -> None:
    with pytest.raises(BackendError, match="not implemented in P05"):
        CdpBraveBackend().send("sample.png", "Responde A")


def test_send_builds_request_and_parses_response(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = _sample_image(tmp_path)
    monkeypatch.setenv("TEST_GEMINI_KEY", "key-value")
    transport = FakeTransport(_api_response("A, B"))
    backend = GeminiApiBackend(_test_config(), request=transport)

    text = backend.send(str(image), "Responde solo A o B")

    assert text == "A, B"
    assert len(transport.calls) == 1
    call = transport.calls[0]
    assert call["url"].endswith("/models/gemini-3.5-flash-lite:generateContent")
    assert call["timeout"] == 60
    assert call["headers"]["x-goog-api-key"] == "key-value"

    body = json.loads(call["body"])
    parts = body["contents"][0]["parts"]
    assert parts[0] == {"text": "Responde solo A o B"}
    assert parts[1]["inlineData"]["mimeType"] == "image/png"
    assert parts[1]["inlineData"]["data"] == base64.b64encode(SAMPLE_PNG).decode("ascii")


def test_missing_api_key_is_reported_without_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = _sample_image(tmp_path)
    monkeypatch.delenv("TEST_GEMINI_KEY", raising=False)
    transport = FakeTransport(_api_response())
    backend = GeminiApiBackend(_test_config(), request=transport)

    with pytest.raises(BackendError, match="TEST_GEMINI_KEY is not set"):
        backend.send(str(image), "Responde A")
    assert transport.calls == []


def test_api_key_is_loaded_from_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = _sample_image(tmp_path)
    env_file = tmp_path / ".env"
    env_file.write_text("TEST_GEMINI_KEY=from-file\n", encoding="utf-8")
    monkeypatch.delenv("TEST_GEMINI_KEY", raising=False)
    monkeypatch.setattr(
        "dms_visual_agent.backends.gemini_api.load_env_file",
        lambda: load_env_file(env_file),
    )
    transport = FakeTransport(_api_response("A"))
    backend = GeminiApiBackend(_test_config(), request=transport)

    text = backend.send(str(image), "Responde A")

    assert text == "A"
    assert transport.calls[0]["headers"]["x-goog-api-key"] == "from-file"


def test_http_error_is_readable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    image = _sample_image(tmp_path)
    monkeypatch.setenv("TEST_GEMINI_KEY", "key-value")
    error = urllib.error.HTTPError(
        "https://example.invalid", 429, "Too Many Requests", {}, None
    )
    transport = FakeTransport(b"", error)
    backend = GeminiApiBackend(_test_config(), request=transport)

    with pytest.raises(BackendError, match="HTTP 429"):
        backend.send(str(image), "Responde A")


def test_network_error_is_readable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    image = _sample_image(tmp_path)
    monkeypatch.setenv("TEST_GEMINI_KEY", "key-value")
    transport = FakeTransport(b"", urllib.error.URLError("offline"))
    backend = GeminiApiBackend(_test_config(), request=transport)

    with pytest.raises(BackendError, match="network error"):
        backend.send(str(image), "Responde A")


def test_empty_response_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    image = _sample_image(tmp_path)
    monkeypatch.setenv("TEST_GEMINI_KEY", "key-value")
    transport = FakeTransport(
        json.dumps({"candidates": [{"content": {"parts": []}}]}).encode("utf-8")
    )
    backend = GeminiApiBackend(_test_config(), request=transport)

    with pytest.raises(BackendError, match="empty text"):
        backend.send(str(image), "Responde A")


def test_timeout_is_configurable_and_reaches_transport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = _sample_image(tmp_path)
    monkeypatch.setenv("TEST_GEMINI_KEY", "key-value")
    config = _test_config(timeout=7)
    transport = FakeTransport(_api_response("A"))
    backend = GeminiApiBackend(config, request=transport)

    backend.send(str(image), "Responde A")

    assert transport.calls[0]["timeout"] == 7
    assert backend.preview(str(image), "Responde A")["timeout_seconds"] == 7


def test_preview_hides_api_key_and_base64_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = _sample_image(tmp_path)
    monkeypatch.setenv("TEST_GEMINI_KEY", "super-secret-value")
    backend = GeminiApiBackend(_test_config(), request=FakeTransport(_api_response()))

    preview = backend.preview(str(image), "Responde A")

    rendered = json.dumps(preview)
    assert "super-secret-value" not in rendered
    assert base64.b64encode(SAMPLE_PNG).decode("ascii") not in rendered
    assert preview["method"] == "POST"
    assert preview["mime_type"] == "image/png"
    assert preview["image_bytes"] == len(SAMPLE_PNG)


def test_unsupported_image_type_is_rejected(tmp_path: Path) -> None:
    image = tmp_path / "sample.txt"
    image.write_text("not an image", encoding="utf-8")
    backend = GeminiApiBackend(_test_config(), request=FakeTransport(_api_response()))

    with pytest.raises(BackendError, match="unsupported image type"):
        backend.preview(str(image), "Responde A")


def test_cli_ask_dry_run_prints_preview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    image = _sample_image(tmp_path)
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(default_config()), encoding="utf-8")
    monkeypatch.setenv("TEST_GEMINI_KEY", "must-not-appear")

    code = main(
        [
            "ask",
            "--image",
            str(image),
            "--dry-run",
            "--config",
            str(config_path),
        ]
    )
    out = capsys.readouterr().out

    assert code == 0
    assert "/models/gemini-3.5-flash-lite:generateContent" in out
    assert '"timeout_seconds": 60' in out
    assert "must-not-appear" not in out

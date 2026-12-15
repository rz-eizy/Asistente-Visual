from __future__ import annotations

import json
from pathlib import Path

import pytest

from dms_visual_agent.config import ConfigError, default_config, load_config, validate_config


def test_default_config_is_valid() -> None:
    cfg = default_config()
    validated = validate_config(cfg)
    assert validated["backend"] == "cdp_brave"
    assert validated["capture_mode"] == "region"
    assert validated["cdp"]["host"] == "127.0.0.1"


def test_example_config_file_is_valid() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    example_path = repo_root / "examples" / "config.example.json"
    data = json.loads(example_path.read_text(encoding="utf-8"))
    validated = validate_config(data)
    assert validated["max_badge_chars"] == 7
    assert validated["gemini_api"]["api_key_env"] == "GEMINI_API_KEY"


def test_load_config_from_path(tmp_path: Path) -> None:
    cfg = default_config()
    cfg["prompt"] = "Responde solo A o B"
    path = tmp_path / "config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")

    loaded = load_config(path)
    assert loaded["prompt"] == "Responde solo A o B"


def test_invalid_backend_raises_readable_error() -> None:
    cfg = default_config()
    cfg["backend"] = "unknown"
    with pytest.raises(ConfigError) as exc:
        validate_config(cfg)
    assert "config.backend must be one of" in str(exc.value)


def test_invalid_capture_mode_raises_readable_error() -> None:
    cfg = default_config()
    cfg["capture_mode"] = "window"
    with pytest.raises(ConfigError) as exc:
        validate_config(cfg)
    assert "config.capture_mode must be one of" in str(exc.value)


def test_missing_key_raises_readable_error() -> None:
    cfg = default_config()
    del cfg["timeout_seconds"]
    with pytest.raises(ConfigError) as exc:
        validate_config(cfg)
    assert "config: missing keys: timeout_seconds" in str(exc.value)


def test_secret_value_in_json_is_rejected() -> None:
    cfg = default_config()
    cfg["gemini_api"]["api_key"] = "SECRET"
    with pytest.raises(ConfigError) as exc:
        validate_config(cfg)
    assert "must not contain secret values" in str(exc.value)


def test_invalid_json_raises_readable_error(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_text("{bad json", encoding="utf-8")
    with pytest.raises(ConfigError) as exc:
        load_config(path)
    assert "not valid JSON" in str(exc.value)


def test_non_local_cdp_host_is_rejected() -> None:
    cfg = default_config()
    cfg["cdp"]["host"] = "0.0.0.0"
    with pytest.raises(ConfigError) as exc:
        validate_config(cfg)
    assert "config.cdp.host must be 127.0.0.1" in str(exc.value)

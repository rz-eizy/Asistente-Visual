from __future__ import annotations

import json
from pathlib import Path

import pytest

import dms_visual_agent.config as config_module
from dms_visual_agent.config import (
    PENDING_MODEL_PLACEHOLDER,
    ConfigError,
    default_config,
    load_config,
    load_env_file,
    validate_config,
)


def test_default_config_is_valid() -> None:
    cfg = default_config()
    validated = validate_config(cfg)
    assert validated["backend"] == "gemini_api"
    assert validated["capture_mode"] == "region"
    assert validated["cdp"]["host"] == "127.0.0.1"
    assert validated["gemini_api"]["model"] == "gemini-3.5-flash-lite"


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


def test_pending_model_placeholder_is_rejected() -> None:
    cfg = default_config()
    cfg["gemini_api"]["model"] = PENDING_MODEL_PLACEHOLDER
    with pytest.raises(ConfigError) as exc:
        validate_config(cfg)
    assert "must be set to a real model" in str(exc.value)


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


def test_env_file_is_under_xdg_config_home(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", "/tmp/opencode/xdg-config")
    assert config_module.env_file_path().as_posix() == (
        "/tmp/opencode/xdg-config/dms-visual-agent/.env"
    )


def test_load_env_file_parses_lines_without_overriding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comentario\n\n"
        "export FOO=bar\n"
        'QUOTED="secret value"\n'
        "SINGLE='otro'\n"
        "BAD-KEY=ignored\n"
        "NOEQUALS\n"
        "EXISTING=replaced\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(config_module.os, "environ", {"EXISTING": "keep"})

    loaded = load_env_file(env_file)

    assert loaded == ["FOO", "QUOTED", "SINGLE"]
    assert config_module.os.environ["FOO"] == "bar"
    assert config_module.os.environ["QUOTED"] == "secret value"
    assert config_module.os.environ["SINGLE"] == "otro"
    assert config_module.os.environ["EXISTING"] == "keep"


def test_missing_env_file_is_not_an_error(tmp_path: Path) -> None:
    assert load_env_file(tmp_path / "absent.env") == []

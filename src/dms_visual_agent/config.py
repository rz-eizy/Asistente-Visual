"""Configuration loading and validation for dms-visual-agent."""

from __future__ import annotations

import copy
import json
import os
import re
from pathlib import Path
from typing import Any

DEFAULT_PROMPT = (
    "Analiza la imagen y responde únicamente con la letra o número de la opción correcta, "
    "separados por coma si hay más de una."
)

DEFAULT_CONFIG: dict[str, Any] = {
    "prompt": DEFAULT_PROMPT,
    "max_badge_chars": 7,
    "capture_mode": "region",
    "backend": "gemini_api",
    "special_workspace": "gemini",
    "timeout_seconds": 60,
    "cdp": {
        "host": "127.0.0.1",
        "port": 9222,
        "profile_dir": "~/.config/dms-visual-agent/brave-profile",
        "url": "https://gemini.google.com/app",
    },
    "gemini_api": {
        "api_key_env": "GEMINI_API_KEY",
        "model": "gemini-3.5-flash-lite",
    },
}

ALLOWED_CAPTURE_MODES = {"region", "fullscreen"}
ALLOWED_BACKENDS = {"cdp_brave", "gemini_api"}
PENDING_MODEL_PLACEHOLDER = "definir-en-p05-tras-consultar-la-documentacion-oficial"


class ConfigError(ValueError):
    """Raised when configuration is missing, malformed, or invalid."""


def _is_plain_object(value: Any) -> bool:
    return isinstance(value, dict)


def _require_keys(obj: dict[str, Any], allowed: set[str], *, ctx: str) -> None:
    unknown = sorted(set(obj.keys()) - allowed)
    if unknown:
        raise ConfigError(f"{ctx}: unknown keys: {', '.join(unknown)}")
    missing = sorted(allowed - set(obj.keys()))
    if missing:
        raise ConfigError(f"{ctx}: missing keys: {', '.join(missing)}")


def _expect_str(obj: dict[str, Any], key: str, *, ctx: str, non_empty: bool = False) -> str:
    value = obj.get(key)
    if not isinstance(value, str):
        raise ConfigError(f"{ctx}.{key} must be a string")
    if non_empty and not value.strip():
        raise ConfigError(f"{ctx}.{key} must not be empty")
    return value


def _expect_int(
    obj: dict[str, Any],
    key: str,
    *,
    ctx: str,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{ctx}.{key} must be an integer")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{ctx}.{key} must be >= {minimum}")
    if maximum is not None and value > maximum:
        raise ConfigError(f"{ctx}.{key} must be <= {maximum}")
    return value


def default_config() -> dict[str, Any]:
    """Return a deep copy of the default configuration."""
    return copy.deepcopy(DEFAULT_CONFIG)


def get_xdg_config_home() -> Path:
    """Resolve XDG config home using environment variables only."""
    raw = os.environ.get("XDG_CONFIG_HOME")
    if raw:
        return Path(raw).expanduser()
    return Path.home() / ".config"


def default_config_path() -> Path:
    """Return the default config path under XDG config home."""
    return get_xdg_config_home() / "dms-visual-agent" / "config.json"


def env_file_path() -> Path:
    """Return the private env file path under XDG config home."""
    return get_xdg_config_home() / "dms-visual-agent" / ".env"


_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def project_env_file_path() -> Path:
    """Return the repo-local .env path (development convenience, gitignored)."""
    return Path(__file__).resolve().parents[2] / ".env"


def load_env_file(path: str | Path | None = None) -> list[str]:
    """Load KEY=VALUE lines into os.environ without overriding existing vars.

    Returns only the names of the keys that were set, never their values.
    A missing file is not an error: environment variables remain the source
    of truth when present. By default the XDG env file takes precedence and
    the repo-local .env is used as a fallback.
    """
    if path is not None:
        env_paths = [Path(path).expanduser()]
    else:
        env_paths = [env_file_path(), project_env_file_path()]

    loaded: list[str] = []
    for env_path in env_paths:
        try:
            raw = env_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ConfigError(f"env file could not be read: {env_path}: {exc}") from exc

        for line in raw.splitlines():
            entry = line.strip()
            if not entry or entry.startswith("#"):
                continue
            if entry.startswith("export "):
                entry = entry[len("export ") :].lstrip()
            if "=" not in entry:
                continue
            key, value = entry.split("=", 1)
            key = key.strip()
            if not _ENV_KEY_RE.match(key):
                continue
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            if key in os.environ:
                continue
            os.environ[key] = value
            loaded.append(key)
    return loaded


def validate_config(data: Any) -> dict[str, Any]:
    """Validate a config object and return a normalized copy."""
    if not _is_plain_object(data):
        raise ConfigError("config must be a JSON object")

    allowed_top = {
        "prompt",
        "max_badge_chars",
        "capture_mode",
        "backend",
        "special_workspace",
        "timeout_seconds",
        "cdp",
        "gemini_api",
    }
    _require_keys(data, allowed_top, ctx="config")

    cfg: dict[str, Any] = {}
    cfg["prompt"] = _expect_str(data, "prompt", ctx="config", non_empty=True)
    cfg["max_badge_chars"] = _expect_int(data, "max_badge_chars", ctx="config", minimum=1)
    cfg["capture_mode"] = _expect_str(data, "capture_mode", ctx="config")
    if cfg["capture_mode"] not in ALLOWED_CAPTURE_MODES:
        allowed = ", ".join(sorted(ALLOWED_CAPTURE_MODES))
        raise ConfigError(f"config.capture_mode must be one of: {allowed}")

    cfg["backend"] = _expect_str(data, "backend", ctx="config")
    if cfg["backend"] not in ALLOWED_BACKENDS:
        allowed = ", ".join(sorted(ALLOWED_BACKENDS))
        raise ConfigError(f"config.backend must be one of: {allowed}")

    cfg["special_workspace"] = _expect_str(data, "special_workspace", ctx="config", non_empty=True)
    cfg["timeout_seconds"] = _expect_int(data, "timeout_seconds", ctx="config", minimum=1)

    cdp = data["cdp"]
    if not _is_plain_object(cdp):
        raise ConfigError("config.cdp must be an object")
    _require_keys(cdp, {"host", "port", "profile_dir", "url"}, ctx="config.cdp")
    cfg["cdp"] = {
        "host": _expect_str(cdp, "host", ctx="config.cdp", non_empty=True),
        "port": _expect_int(cdp, "port", ctx="config.cdp", minimum=1, maximum=65535),
        "profile_dir": _expect_str(cdp, "profile_dir", ctx="config.cdp", non_empty=True),
        "url": _expect_str(cdp, "url", ctx="config.cdp", non_empty=True),
    }
    if cfg["cdp"]["host"] != "127.0.0.1":
        raise ConfigError("config.cdp.host must be 127.0.0.1 for security")
    if not (
        cfg["cdp"]["url"].startswith("https://gemini.google.com/")
        or cfg["cdp"]["url"] == "https://gemini.google.com"
    ):
        raise ConfigError("config.cdp.url must start with https://gemini.google.com/")

    gemini_api = data["gemini_api"]
    if not _is_plain_object(gemini_api):
        raise ConfigError("config.gemini_api must be an object")
    # Security: never allow secret values in config JSON.
    for forbidden in ("api_key", "key", "token", "secret"):
        if forbidden in gemini_api:
            raise ConfigError(
                "config.gemini_api must not contain secret values; use api_key_env only"
            )
    _require_keys(gemini_api, {"api_key_env", "model"}, ctx="config.gemini_api")
    cfg["gemini_api"] = {
        "api_key_env": _expect_str(
            gemini_api, "api_key_env", ctx="config.gemini_api", non_empty=True
        ),
        "model": _expect_str(gemini_api, "model", ctx="config.gemini_api", non_empty=True),
    }
    if cfg["gemini_api"]["model"] == PENDING_MODEL_PLACEHOLDER:
        raise ConfigError("config.gemini_api.model must be set to a real model from the docs")

    return cfg


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load and validate config JSON from disk."""
    config_path = Path(path).expanduser() if path is not None else default_config_path()
    try:
        raw = config_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {config_path}") from exc
    except OSError as exc:
        raise ConfigError(f"config file could not be read: {config_path}: {exc}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"config file is not valid JSON: {config_path}: line {exc.lineno}, column {exc.colno}"
        ) from exc

    return validate_config(data)

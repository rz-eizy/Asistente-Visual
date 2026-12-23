"""Dependency and configuration diagnostics for dms-visual-agent."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

from .config import (
    ConfigError,
    default_config,
    default_config_path,
    load_config,
    load_env_file,
)


def _command_check(name: str, *, required: bool) -> dict[str, Any]:
    path = shutil.which(name)
    return {
        "name": name,
        "kind": "command",
        "required": required,
        "ok": path is not None,
        "detail": path if path is not None else f"command not found: {name}",
    }


def build_doctor_report(*, config_path: str | Path | None = None) -> dict[str, Any]:
    """Build a structured report of tools, config and API credentials."""
    checks: list[dict[str, Any]] = []

    explicit_path = Path(config_path).expanduser() if config_path is not None else None
    config_file = explicit_path if explicit_path is not None else default_config_path()
    config_ok = True
    if config_file.exists():
        try:
            config = load_config(config_file)
        except ConfigError as exc:
            config = default_config()
            config_ok = False
            checks.append(
                {
                    "name": "config",
                    "kind": "config",
                    "required": True,
                    "ok": False,
                    "detail": str(exc),
                }
            )
        else:
            checks.append(
                {
                    "name": "config",
                    "kind": "config",
                    "required": True,
                    "ok": True,
                    "detail": f"loaded {config_file}",
                }
            )
    elif explicit_path is not None:
        config = default_config()
        config_ok = False
        checks.append(
            {
                "name": "config",
                "kind": "config",
                "required": True,
                "ok": False,
                "detail": f"config file not found: {config_file}",
            }
        )
    else:
        config = default_config()
        checks.append(
            {
                "name": "config",
                "kind": "config",
                "required": True,
                "ok": True,
                "detail": "using built-in defaults (no config file)",
            }
        )

    if config["capture_mode"] == "region":
        checks.append(_command_check("slurp", required=True))
    checks.append(_command_check("grim", required=True))
    checks.append(_command_check("wl-copy", required=True))
    checks.append(_command_check("notify-send", required=True))
    checks.append(_command_check("hyprctl", required=False))
    checks.append(_command_check("dms", required=False))
    checks.append(_command_check("jq", required=False))

    if config["backend"] == "cdp_brave":
        checks.append(_command_check("brave", required=True))
    else:
        checks.append(_command_check("brave", required=False))
        api_key_env = config["gemini_api"]["api_key_env"]
        env_ok = False
        env_detail = f"{api_key_env} is not set"
        try:
            load_env_file()
        except ConfigError as exc:
            env_detail = f"could not load .env file: {exc}"
        else:
            if os.environ.get(api_key_env):
                env_ok = True
                env_detail = f"{api_key_env} is set"
            else:
                env_detail = (
                    f"{api_key_env} is not set; export it or add it to "
                    "$XDG_CONFIG_HOME/dms-visual-agent/.env"
                )
        checks.append(
            {
                "name": "api_key",
                "kind": "env",
                "required": True,
                "ok": env_ok,
                "detail": env_detail,
            }
        )

    missing_required = [
        check["name"] for check in checks if check["required"] and not check["ok"]
    ]
    missing_optional = [
        check["name"] for check in checks if not check["required"] and not check["ok"]
    ]
    return {
        "ok": config_ok and not missing_required,
        "backend": config["backend"],
        "capture_mode": config["capture_mode"],
        "checks": checks,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
    }

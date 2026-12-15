"""Configuration loading/validation (stub for P01)."""

from __future__ import annotations

DEFAULT_PROMPT = (
    "Analiza la imagen y responde únicamente con la letra o número de la opción correcta, "
    "separados por coma si hay más de una."
)

DEFAULT_CONFIG = {
    "prompt": DEFAULT_PROMPT,
    "max_badge_chars": 7,
    "capture_mode": "region",
    "backend": "cdp_brave",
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
        "model": "definir-en-p05-tras-consultar-la-documentacion-oficial",
    },
}

# Security Policy

## Reporting a Vulnerability

If you discover a security issue, do **not** open a public issue with exploit details, secrets, or personal system traces.
Report it privately to the repository maintainer so it can be investigated and patched before public disclosure.

## Project Security Guarantees and Warnings

- **Official API keys**: `config.json` must never contain secret values; `gemini_api.api_key_env` only references an environment variable name (e.g. `GEMINI_API_KEY`). Private `.env` files must stay outside git (`chmod 600`) under `$XDG_CONFIG_HOME/dms-visual-agent/.env`.
- **CDP port binding (alternative `cdp_brave` backend)**: `cdp.host` is strictly validated to `127.0.0.1` so any local browser debugging port is never exposed to the network. Verify with `ss -ltnp` if you ever enable or implement a CDP-based backend.
- **Google session & browser profile isolation**: Any dedicated browser profile (`brave-profile/`) or session cookies must remain outside the repository (`~/.config/dms-visual-agent/`) and are blocked in `.gitignore`.
- **Logs and temporary captures**: Runtime logs and `--dry-run` output must never print API keys, raw image payloads, or full model responses. Captures are stored in `$XDG_RUNTIME_DIR/dms-visual-agent/` (tmpfs) and removed on `reset`.
- **Terms of service**: Automating the Gemini web UI may violate third-party terms of service; the official `gemini_api` backend is the implemented and recommended default.

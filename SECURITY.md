# Security Policy

## Reporting

If you discover a security issue, do **not** open a public issue with exploit details.
Report it privately to the repository maintainer.

## Project-specific security notes

- The CDP backend (planned) must bind only to `127.0.0.1`.
- Never commit API keys, browser profiles, session cookies, screenshots, or personal paths.
- `config.json` must not contain secret values; API credentials must be referenced by environment variable name only.
- Automation of web UIs may violate third-party terms of service; prefer the official API backend when available.

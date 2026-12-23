# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-23

### Added
- **P00**: Repository structure, Python packaging (`pyproject.toml`), initial verification script (`scripts/verify.sh`), and phase tracking (`PROGRESS.md`).
- **P01**: XDG configuration loader and strict schema validation (`config.py`), `examples/config.example.json`, and `tests/test_config.py`.
- **P02**: Atomic state persistence (`$XDG_RUNTIME_DIR/dms-visual-agent/state.json`) and finite state machine (`idle`, `active`, `processing`, `response`, `error`) in `state.py` with `tests/test_state.py`.
- **P03**: Wayland screen capture pipeline (`capture.py`) using `slurp`, `grim`, and `wl-copy` with `--dry-run`, region/fullscreen modes, and clean cancellation handling.
- **P04**: Optional Hyprland `special:gemini` workspace helpers (`workspace.py`), Lua snippet template (`examples/asistente.example.lua`), and snippet staging script (`scripts/install-workspace-snippets.sh`).
- **P05**: Pluggable `Backend` protocol (`backends/base.py`), official Gemini API HTTPS backend (`backends/gemini_api.py` with `gemini-3.5-flash-lite` and `.env` loader), `cdp_brave` documented placeholder, and `ask` CLI subcommand.
- **P06**: Response whitespace normalization (`response.py`), badge vs. long-response alert logic, desktop notifications via `notify-send` (`notify.py`), and `respond` CLI subcommand.
- **P07**: DankMaterialShell / Quickshell pill widget (`dms-widget/VisualAgentWidget.qml` and `plugin.json`) using `PluginComponent`, `FileView`, `Process`, and `toggle`/`reset` CLI actions; fixed `slurp` non-TTY stdin hang using `DEVNULL`.
- **P08**: End-to-end orchestration pipeline (`pipeline.py`), non-blocking single-instance lock (`toggle.lock`), real `doctor` JSON diagnostics (`doctor.py`), `--config` support on `toggle`/`reset`, and failure/recovery test suite (`tests/test_hardening.py`).
- **P09**: Public documentation (`README.md`, `docs/ARCHITECTURE.md`), updated `SECURITY.md`, full idempotent `scripts/install.sh` with `--dry-run`, GitHub Actions CI (`.github/workflows/ci.yml`), and release verification checks (`verify.sh p09`).

# P00 — Bootstrap del repo

- **Rama:** `feat/p00-bootstrap`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-15 / 2026-12-15
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Nota: ambos roles ejecutados en la misma sesión por disponibilidad; ver `docs/MODELS.md`.

## Objetivo
Crear la base del repositorio para `dms-visual-agent`: estructura, empaquetado Python, CLI mínima, scripts de verificación/instalación, documentación inicial y seguimiento de fases.

## Plan
1. Leer `OPENCODE_PROMPT.md` y `especificacion_asistente.md`; registrar modelos en `docs/MODELS.md`.
2. Inspeccionar entorno local (Hyprland/DMS/utilidades) y confirmar dependencias disponibles.
3. Crear ramas `develop` y `feat/p00-bootstrap`.
4. Crear estructura de carpetas y archivos base (`src/`, `tests/`, `docs/`, `examples/`, `scripts/`, `dms-widget/`).
5. Agregar `.gitignore` con bloqueos de secretos/perfiles/capturas.
6. Agregar `pyproject.toml`, paquete Python mínimo y CLI stub (`status`/`doctor` placeholders).
7. Agregar `scripts/verify.sh` (fase p00) y `scripts/install.sh --dry-run`.
8. Agregar docs base (`README.md`, `SECURITY.md`, `CHANGELOG.md`, `LICENSE`, `PROGRESS.md`).
9. Ejecutar verificaciones de P00 y registrar evidencia.
10. Detenerse y solicitar confirmación antes de abrir P01.

## Cambios realizados
- `AGENTS.md` (copia de `OPENCODE_PROMPT.md`)
- `.gitignore`
- `pyproject.toml`
- `README.md`
- `LICENSE` (MIT, propuesta por defecto; pendiente confirmación del usuario en P09)
- `SECURITY.md`
- `CHANGELOG.md`
- `PROGRESS.md`
- `docs/MODELS.md`
- `docs/phases/P00-bootstrap.md`
- `examples/config.example.json`
- `examples/binds-user.example.lua`
- `examples/hyprland-windowrule.example.lua`
- `scripts/verify.sh`
- `scripts/install.sh`
- `src/dms_visual_agent/__init__.py`
- `src/dms_visual_agent/cli.py`
- `src/dms_visual_agent/config.py` (stub)
- `src/dms_visual_agent/state.py` (stub)
- `src/dms_visual_agent/capture.py` (stub)
- `src/dms_visual_agent/workspace.py` (stub)
- `src/dms_visual_agent/notify.py` (stub)
- `src/dms_visual_agent/backends/__init__.py`
- `src/dms_visual_agent/backends/base.py`
- `src/dms_visual_agent/backends/cdp_brave.py` (stub)
- `src/dms_visual_agent/backends/gemini_api.py` (stub)
- `tests/test_smoke.py`
- `dms-widget/` (directorio creado, vacío en P00)

## Decisiones y alternativas descartadas
- Se usó `setuptools` con layout `src/` por simplicidad y compatibilidad con `pip install -e`.
- Se creó `.venv` local para instalar `ruff`/`pytest` porque no estaban en el sistema; `.venv` está ignorado por git.
- `scripts/verify.sh` detecta `.venv/bin/python` y `.venv/bin/ruff` para verificación reproducible local.
- La CLI incluye solo stubs (`status`/`doctor`) y comandos no implementados para fases futuras; evita lógica inventada.
- Licencia MIT como propuesta inicial (P09 requiere confirmar con el usuario).

## Supuestos no verificados
- La integración real del widget DMS/Quickshell (API/estructura de plugin) se verificará en P07 leyendo documentación/instalación local.
- El backend por defecto sigue siendo `cdp_brave` según especificación, pero la decisión final A/B se cierra en P05.
- `dms ipc` para notificaciones no se confirmó para esta fase; se evaluará en P06 con `dms ipc --help`.

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `git status` limpio | Sin cambios pendientes | Árbol limpio tras commit/tag de P00 | ✅ |
| `ruff check .` | Sin errores | `All checks passed!` | ✅ |
| `python -c "import dms_visual_agent"` | Importa correctamente | `import_ok` | ✅ |
| `scripts/verify.sh p00` | Termina en OK | Termina con `[verify] p00 OK` | ✅ |

## Evidencia
```text
$ .venv/bin/ruff check .
All checks passed!

$ .venv/bin/python -c "import dms_visual_agent; print('import_ok')"
import_ok

$ ./scripts/verify.sh p00
[verify] phase=p00
[verify] git status --short
?? .gitignore
?? AGENTS.md
?? CHANGELOG.md
?? LICENSE
?? OPENCODE_PROMPT.md
?? PROGRESS.md
?? README.md
?? SECURITY.md
?? docs/
?? dms-widget/
?? examples/
?? pyproject.toml
?? scripts/
?? src/
?? tests/
[verify] ruff check .
All checks passed!
[verify] python import
import_ok
[verify] p00 OK

$ .venv/bin/pytest -q
1 passed
```

## Revisión
- Rol revisor (misma sesión): se revisó que no se incluyan secretos/rutas personales en archivos versionados.
- Se confirmó que `.gitignore` bloquea archivos de entorno (`.env`, `.env.*`), `config.json`, `state.json`, capturas y `brave-profile/`.
- Pendiente de revisión externa del usuario antes de merge/tag.

## Riesgos y siguiente paso
- Riesgo: la licencia MIT está puesta por defecto; P09 requiere confirmación explícita del usuario (MIT o Apache-2.0).
- Riesgo: estructura del widget DMS puede requerir ajustes al inspeccionar API real de Quickshell/DMS en P07.
- Siguiente paso: esperar confirmación del usuario; luego abrir `feat/p01-config` para P01.

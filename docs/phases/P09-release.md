# P09 — Documentación pública y release

- **Rama:** `docs/readme-public`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-23 / 2026-12-23
- **Modelo planificador / implementador:** Gemini Hydrogen (High) — rol planificador e implementador en pasos separados en la misma sesión.

## Objetivo
Preparar el repositorio para publicación pública y release `v0.1.0`: documentación de usuario y arquitectura, avisos legales y de uso responsable, política de seguridad revisada, instalador idempotente completo con `--dry-run`, flujo de CI en GitHub Actions y verificación integral de ausencia de secretos y rutas personales.

## Plan
1. Abrir la rama `docs/readme-public` desde `develop` (tras el merge `--no-ff` de `feat/p08-hardening`) y registrar este plan antes de editar.
2. Crear `docs/ARCHITECTURE.md` con el diagrama de estados (`idle`, `active`, `processing`, `response`, `error`), arquitectura de módulos, flujo de datos (`toggle` -> `slurp`/`grim`/`wl-copy` -> `pipeline` -> `GeminiApiBackend` -> `state.json` / `notify-send` -> `VisualAgentWidget.qml`), bloqueo de instancia única (`toggle.lock`) y estrategia de recuperación ante errores.
3. Actualizar `README.md` (sustituyendo el borrador de P00) con descripción completa, flujo visual de la píldora, requisitos del sistema, instalación mediante `scripts/install.sh`, uso de CLI y widget, configuración (`config.json` y `.env`), integración opcional de Hyprland (`special:gemini`), solución de problemas (`doctor`), aviso legal sobre automatización web frente a API oficial y aviso de uso responsable.
4. Actualizar `CHANGELOG.md` en formato *Keep a Changelog* resumiendo todo lo implementado desde P00 hasta P09, y revisar `SECURITY.md` para asegurar cobertura completa de puerto CDP `127.0.0.1`, sesión de Google, secretos en variables de entorno y reporte de vulnerabilidades.
5. Completar `scripts/install.sh` (idempotente, con `--dry-run`) para instalar el paquete Python, copiar `examples/config.example.json` a `$XDG_CONFIG_HOME/dms-visual-agent/config.json` solo si no existe, instalar los archivos de `dms-widget/` en `$XDG_CONFIG_HOME/dms/plugins/dmsVisualAgent/` y mostrar pasos siguientes sin tocar archivos autogenerados por DMS (`binds.lua`, `windowrules.lua`, `colors.lua`).
6. Añadir `.github/workflows/ci.yml` (`ruff check .`, `pytest`, `shellcheck scripts/*.sh`, chequeo de rutas `/home/`) y la fase `p09` en `scripts/verify.sh` (incluyendo prueba de `install.sh --dry-run` e instalación real en un entorno temporal aislado).
7. Ejecutar `scripts/verify.sh p09`, `ruff check .`, `pytest`, comprobación de rutas personales/secretos y registrar la evidencia real; confirmar `LICENSE` (`MIT`) con el usuario, alinear versión `0.1.0` y cerrar la fase a `✅`.

## Cambios realizados
- `docs/ARCHITECTURE.md`: diagrama de estados (`mermaid`), tabla de representación de la píldora, flujo de datos (`toggle` -> `slurp`/`grim`/`wl-copy` -> `pipeline` -> `GeminiApiBackend` -> `state.json`/`notify-send` -> `VisualAgentWidget.qml`), bloqueo de instancia única (`toggle.lock`), resumen de backends y recuperación ante fallos.
- `README.md`: documentación pública completa (estados de la píldora, requisitos Wayland/DMS, instalación idempotente con `scripts/install.sh`, configuración de `config.json` y `GEMINI_API_KEY`, comandos CLI, integración opcional con Hyprland, solución de problemas, aviso legal sobre automatización web frente a API oficial y aviso de uso responsable).
- `CHANGELOG.md`: historial completo en formato *Keep a Changelog* desde `P00` hasta `P09` (`[0.1.0] - 2026-12-23`).
- `SECURITY.md`: garantías de seguridad revisadas (clave por variable de entorno, puerto CDP solo en `127.0.0.1`, perfil aislado, no registrar capturas/respuestas en logs, recomendación de API oficial).
- `scripts/install.sh`: instalador idempotente completo con `--dry-run`, `--skip-pip`, `--skip-config`, `--skip-widget`, `--with-snippets`, `--config-home`, `--python` y `--prefix`; instala paquete Python, copia `examples/config.example.json` solo si no existe `config.json`, instala `dms-widget/` en `$XDG_CONFIG_HOME/dms/plugins/dmsVisualAgent/` y nunca modifica archivos autogenerados por DMS.
- `.github/workflows/ci.yml`: workflow de GitHub Actions con `ruff check .`, `pytest`, `shellcheck scripts/*.sh`, `bash scripts/install.sh --dry-run` y comprobación de rutas personales `/home/<user>`.
- `scripts/verify.sh`: fase `p09` añadida (archivos requeridos, avisos legales/uso responsable, `ruff`, `pytest`, `bash -n`, `shellcheck` si está disponible, chequeo de `/home/<user>` y claves en archivos rastreados, `gitleaks` si está disponible, `install.sh --dry-run` y prueba idempotente de `install.sh --skip-pip` en un `HOME`/`XDG_CONFIG_HOME` temporal limpio).
- `PROGRESS.md`: fila P09 marcada como `✅` tras confirmación de licencia MIT y cierre de verificación.
- `pyproject.toml`, `src/dms_visual_agent/__init__.py` y `README.md`: versión alineada a `0.1.0` y licencia `MIT` explícita en `README.md`.

## Decisiones y alternativas descartadas
- **Licencia (`MIT`)**: confirmada por el usuario frente a `Apache-2.0` para simplificar uso, implementación y diversificación; se mantiene `LICENSE` (MIT) y `license = { text = "MIT" }` en `pyproject.toml`.
- **Backend `cdp_brave`**: se mantiene documentado como alternativa/placeholder por decisión del usuario (usa `gemini_api`).
- **Detección de rutas personales**: se usa el patrón `/home/[A-Za-z0-9._-]+` excluyendo `AGENTS.md` y `OPENCODE_PROMPT.md` para detectar rutas reales de usuario sin falsos positivos por menciones genéricas de `/home/` en scripts o docs de revisión.
- **Instalador idempotente con `--skip-pip`**: permite ejecutar el instalador en sistemas con PEP 668 (`pipx` o `.venv` ya instalado) y verificar la instalación de config/widget en entornos aislados sin acceso de red.

## Supuestos no verificados
- `gitleaks` y `shellcheck` no están instalados localmente en `PATH` en este equipo; la verificación local ejecutó `bash -n scripts/*.sh` y comprobación por regex de claves/rutas personales, mientras que `shellcheck scripts/*.sh` queda configurado en `.github/workflows/ci.yml`.
- No se realizó captura de GIF nueva de la barra; la tabla de estados y el flujo de la píldora reflejan la validación visual ya completada en P07 y confirmada funcional por el usuario en P08/P09.

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `bash scripts/verify.sh p09` | Docs + avisos + ruff + pytest + bash -n + sin `/home/<user>` ni secretos + `install.sh --dry-run` + prueba limpia idempotente | `release_docs_ok`, `All checks passed!`, `118 passed in 0.15s`, `no_home_or_secrets_ok`, `install_dry_run_ok`, `installed_config_valid_ok`, `install_idempotent_ok`, `p09 OK` | ✅ |
| `bash scripts/install.sh --dry-run` | Muestra acciones sin modificar el sistema | Muestra `pip install -e .`, `config.json`, widget `unchanged` | ✅ |
| `git log -p \| grep -nE '/home/[A-Za-z0-9._-]+'` | Sin rutas personales de usuario en historial | Sin coincidencias (`git_log_no_personal_home_ok`) | ✅ |
| `gitleaks detect` / `shellcheck scripts/*.sh` | Sin hallazgos | No instalados en el equipo local (`shellcheck` en CI) | ⚠️ |

## Evidencia
```text
$ bash scripts/verify.sh p09
[verify] phase=p09
[verify] required release docs and CI files
release_docs_ok
[verify] ruff check .
All checks passed!
[verify] pytest full suite
........................................................................ [ 61%]
..............................................                           [100%]
118 passed in 0.15s
[verify] shell syntax check
shellcheck_not_installed (skipped locally; enabled in CI)
[verify] check tracked files for personal /home/<user> paths and API keys
gitleaks_not_installed (pattern check passed)
no_home_or_secrets_ok
[verify] install.sh --dry-run
install_dry_run_ok
[verify] install.sh clean-env idempotent test
installed_config_valid_ok
install_idempotent_ok
[verify] p09 OK

$ git log -p | grep -nE '/home/[A-Za-z0-9._-]+'
(sin coincidencias; exit 1)
```

## Revisión
- Revisión (`git diff develop...HEAD`): licencia `MIT` confirmada por el usuario; versión alineada a `0.1.0` en `pyproject.toml`, `__init__.py`, `plugin.json` y `CHANGELOG.md`; sin secretos ni rutas personales en archivos rastreados o historial; `scripts/install.sh` idempotente sin tocar archivos autogenerados de DMS; sin observaciones bloqueantes.

## Riesgos y siguiente paso
- Instalar `gitleaks` y `shellcheck` si se desea validar localmente antes de hacer push; GitHub Actions ejecutará `shellcheck`, `ruff`, `pytest` y comprobación de rutas en cada push a `develop`/`main`.
- Fase P09 cerrada (`✅`) y lista para integrar en `develop` (y opcionalmente `main` / tag `v0.1.0` cuando el usuario lo indique).

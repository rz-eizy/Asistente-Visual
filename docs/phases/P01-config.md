# P01 — Configuración

- **Rama:** `feat/p01-config`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-15 / 2026-12-15
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Misma sesión (roles separados por paso); ver `docs/MODELS.md`.

## Objetivo
Implementar carga y validación de configuración (`config.json`) con valores por defecto, rutas XDG y errores legibles. Asegurar que `examples/config.example.json` sea válido.

## Plan
1. Definir esquema/valores por defecto en `src/dms_visual_agent/config.py` (alineado a §5.1).
2. Implementar validación estricta y legible (`ConfigError`) para tipos/rangos/enums.
3. Implementar resolución de ruta XDG (`$XDG_CONFIG_HOME/dms-visual-agent/config.json`) y carga de JSON.
4. Rechazar claves sensibles no permitidas (`api_key` en JSON); solo `api_key_env`.
5. Agregar `tests/test_config.py` (válido, inválido, ejemplo).
6. Actualizar `scripts/verify.sh` para soportar `p01`.
7. Ejecutar verificaciones y registrar evidencia.

## Cambios realizados
- `src/dms_visual_agent/config.py` (implementación real: defaults, validación, carga XDG, `ConfigError`)
- `tests/test_config.py` (casos válidos/invalidos/ejemplo/JSON inválido/host CDP no local/secreto prohibido)
- `scripts/verify.sh` (agrega fase `p01`)
- `docs/phases/P01-config.md`
- `PROGRESS.md` (estado P01)

## Decisiones y alternativas descartadas
- Validación manual estricta (sin dependencias nuevas) para mantener bootstrap liviano y errores legibles.
- Se rechazan claves desconocidas para evitar typos silenciosos en config.
- Se rechaza `config.cdp.host` distinto de `127.0.0.1` por seguridad (alineado a §5.5).
- Se rechaza cualquier secreto embebido en `gemini_api` (`api_key`/`key`/`token`/`secret`); solo `api_key_env`.
- Se valida que `cdp.url` apunte a `https://gemini.google.com/` para reducir errores de configuración.

## Supuestos no verificados
- El esquema mínimo de P01 puede necesitar campos adicionales en fases futuras (se extenderá con tests).
- No se valida aún la existencia real del perfil de Brave ni conectividad CDP (corresponde a fases posteriores).

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `pytest tests/test_config.py` | Tests pasan | `9 passed` | ✅ |
| Config inválido produce error legible | Mensaje legible | `readable_error:config.backend must be one of: cdp_brave, gemini_api` | ✅ |
| `examples/config.example.json` valida contra el esquema | Validación OK | `example_config_ok` | ✅ |
| `./scripts/verify.sh p01` | Termina OK | `[verify] p01 OK` | ✅ |

## Evidencia
```text
$ .venv/bin/pytest tests/test_config.py -q
.........                                                                [100%]
9 passed in 0.01s

$ .venv/bin/python - <<'PY'
from dms_visual_agent.config import ConfigError, default_config, validate_config
cfg = default_config()
cfg["backend"] = "unknown"
try:
    validate_config(cfg)
except ConfigError as exc:
    print(f"readable_error:{exc}")
PY
readable_error:config.backend must be one of: cdp_brave, gemini_api

$ ./scripts/verify.sh p01
[verify] phase=p01
[verify] git status --short
 M scripts/verify.sh
 M src/dms_visual_agent/config.py
?? docs/phases/P01-config.md
?? tests/test_config.py
[verify] ruff check .
All checks passed!
[verify] pytest tests/test_config.py
.........                                                                [100%]
9 passed in 0.01s
[verify] invalid config produces readable error
readable_error:config.backend must be one of: cdp_brave, gemini_api
[verify] example config validates
example_config_ok
[verify] p01 OK
```

## Revisión
- Revisión (rol planificador, misma sesión): diff limitado a config/tests/verify/docs; sin secretos ni rutas personales.
- Se confirmó que el ejemplo de config no contiene API keys, solo `api_key_env`.
- Sin observaciones bloqueantes.

## Riesgos y siguiente paso
- Riesgo: validación estricta de `cdp.url` puede requerir ajuste si se soportan variantes de URL en P05.
- Siguiente paso: esperar confirmación del usuario para merge/tag de P01 en `develop`; luego abrir P02.

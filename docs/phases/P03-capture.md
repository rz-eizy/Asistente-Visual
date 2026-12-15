# P03 — Captura de pantalla

- **Rama:** `feat/p03-capture`
- **Estado:** 🟨
- **Fecha de inicio / cierre:** 2026-12-15 / -
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Misma sesión (roles separados por paso); ver `docs/MODELS.md`.

## Objetivo
Implementar captura de pantalla (`slurp` + `grim`) con copia al portapapeles (`wl-copy --type image/png`), modo dry-run, y manejo limpio de cancelación de `slurp` (retorno a `idle` sin error).

## Plan
1. Implementar `src/dms_visual_agent/capture.py`:
   - resolución de ruta temporal en `$XDG_RUNTIME_DIR/dms-visual-agent/capture.png`
   - construcción de comandos para `region` (`slurp` + `grim -g`) y `fullscreen` (`grim`)
   - ejecución real con subprocess, copia a portapapeles con `wl-copy --type image/png`
   - manejo de cancelación de `slurp` como resultado no-error (`cancelled=True`) y estado `idle`
2. Integrar subcomando `capture [--dry-run]` en CLI (usa config, imprime comandos en dry-run).
3. Hacer `status` lea el estado real desde `state.json` (integración con P02).
4. Agregar tests `tests/test_capture.py` con mocks (sin depender de Wayland real).
5. Actualizar `scripts/verify.sh` para `p03` (tests + dry-run).
6. Ejecutar verificaciones y registrar evidencia. Documentar límites de pruebas interactivas Wayland.

## Cambios realizados
- `src/dms_visual_agent/capture.py` (captura real/dry-run, slurp+grim+wl-copy, cancelación -> idle, errores -> `error`)
- `src/dms_visual_agent/cli.py` (`capture --dry-run --config`, `status` lee estado real)
- `tests/test_capture.py` (6 tests: comandos, dry-run, éxito, cancelación slurp, fallo grim)
- `scripts/verify.sh` (fase `p03`)
- `docs/phases/P03-capture.md`
- `PROGRESS.md`

## Decisiones y alternativas descartadas
- `wl-copy` se invoca con `stdin=<png file>` y `stdout/stderr=DEVNULL` para evitar cuelgues cuando `wl-copy` permanece en background sirviendo el portapapeles.
- La cancelación de `slurp` (exit code no-cero / geometría vacía) se trata como cancelación limpia: retorna `cancelled=True` y estado vuelve a `idle` (sin `error`).
- `capture` usa estado compartido (`state.json`): pasa `idle -> active` al iniciar; en error pasa a `error`; en éxito mantiene `active` (el envío a backend en fases futuras moverá a `processing`).
- CLI `capture` hace fallback a config por defecto si falta el config por defecto (para pruebas locales); si se pasa `--config` explícito, el error se reporta.
- Pruebas reales Wayland: captura `fullscreen` real y verificación de clipboard real. Cancelación `slurp` validada por test automatizado y por ejecución real terminando `slurp` con SIGTERM (equivalente a cancelación/abort del selector).

## Supuestos no verificados
- La cancelación con tecla `Esc` fue simulada terminando `slurp` con SIGTERM durante una captura real; el comportamiento observado fue el esperado (`cancelled=true`, estado `idle`). No se automatizó pulsación de tecla real.
- `wl-paste --type image/png` puede depender del foco/cliente Wayland; la verificación de portapapeles se hizo en esta misma sesión Wayland.

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `dms-visual-agent capture --dry-run` | Imprime los comandos | Imprime `slurp`, `grim -g '<geometry>' ...`, `wl-copy --type image/png` | ✅ |
| Captura real genera PNG > 0 bytes | PNG generado | `fullscreen` real via módulo: PNG 649089 bytes (`1920 x 1080`) | ✅ |
| `wl-paste --type image/png \| file -` | Indica PNG | `/dev/stdin: PNG image data, 1920 x 1080, 8-bit/color RGB, non-interlaced` (manual) y tras captura real (rc=0, PNG) | ✅ |
| Cancelar `slurp` vuelve a `idle` sin error | Estado idle, sin error | Test automatizado PASS + prueba real: se lanzó captura real `region`, se terminó `slurp` (SIGTERM, simulando cancelación) y el flujo retornó `cancelled=true`, estado `idle`, sin error, sin PNG | ✅ |

## Evidencia
```text
$ ./scripts/verify.sh p03
[verify] phase=p03
[verify] git status --short
 M scripts/verify.sh
 M src/dms_visual_agent/capture.py
 M src/dms_visual_agent/cli.py
?? docs/phases/P03-capture.md
?? tests/test_capture.py
[verify] ruff check .
All checks passed!
[verify] pytest tests/test_capture.py
......                                                                   [100%]
6 passed in 0.02s
[verify] cli capture --dry-run
slurp: slurp
grim: grim -g '<geometry>' -t png /run/user/1000/dms-visual-agent/capture.png
wl_copy: wl-copy --type image/png
[verify] p03 OK

$ PYTHONPATH=src timeout 20 .venv/bin/python /tmp/run.py  (captura real fullscreen, paths temporales)
OK True 649089 True
STATE active
CLIP_RC 0 CLIP_SIZE 649089
/tmp/tmpfplzq5q5/clip.png: PNG image data, 1920 x 1080, 8-bit/color RGB, non-interlaced

$ timeout 20 env PYTHONPATH=src .venv/bin/python /tmp/p03_cancel_test.py (captura real region + terminación de slurp)
{"slurp_pid": 13870, "child_status": 0, "child_data": "{"ok": true, "res": {"ok": false, "cancelled": true, "dry_run": false, "mode": "region", "output_path": "/tmp/tmp.831rkGl2iu/cap.png", "commands": {"slurp": "slurp"}, "error": null}}", "state": {"state": "idle", "text": "", "alert": false, "updated_at": "2026-12-15T05:01:02Z", "error": null}, "out_exists": false}

$ grim /tmp/.../a.png && timeout 3 wl-copy --type image/png < /tmp/.../a.png; echo "RC=$?"; timeout 2 wl-paste --type image/png | file - | head -c 60
RC=0
/dev/stdin: PNG image data, 1920 x 1080, 8-bit/color RGB, no

$ .venv/bin/pytest tests/test_capture.py -q
......                                                                   [100%]
```

## Revisión
- Revisión (rol planificador, misma sesión): diff limitado a captura/CLI/tests/script/docs; sin secretos/rutas personales hardcodeadas (usa XDG runtime).
- Se observó y corrigió un cuelgue por `wl-copy` al capturar stdout/stderr; corregido con stdin file + DEVNULL.
- Pendiente confirmación manual del usuario para la cancelación interactiva real de `slurp` (Esc) si desea cerrar P03 como ✅.

## Riesgos y siguiente paso
- Riesgo: `wl-copy` puede comportarse distinto según compositor/portapapeles; se validó en la sesión Wayland actual.
- Riesgo: `capture` deja estado en `active` tras captura exitosa (diseño intencional para P05/P06); falta orquestación completa en `toggle`.
- Siguiente paso: esperar confirmación del usuario (y opcionalmente prueba manual de cancelar `slurp`) para tag/merge de P03 en `develop`; luego abrir P04.

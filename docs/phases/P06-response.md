# P06 — Normalización de respuesta y notificaciones

- **Rama:** `feat/p06-response`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-16 / 2026-12-16
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Misma sesión (roles separados por paso); ver `docs/MODELS.md`.

## Objetivo
Normalizar la respuesta del backend según la regla de `max_badge_chars`, mostrar texto corto en la píldora (estado `response`) y, si es largo, activar alerta y emitir una notificación con el texto completo. No registrar respuestas completas en logs.

## Plan
1. Confirmar APIs locales antes de codificar: `notify-send --help` (presente), `dms ipc notifications --help` (no expone envío de notificaciones; solo DND/clear/dismiss), contrato de estado en `state.py` (`response` permite `alert` y `text`).
2. Implementar `src/dms_visual_agent/response.py`: `normalize_response(text)` (strip + colapso de saltos/espacios múltiples) y `build_response_payload(text, max_badge_chars)` que devuelve `{text, alert, full_text, normalized}` con la regla `len(texto) <= max_badge_chars`.
3. Implementar `src/dms_visual_agent/notify.py`: `send_notification(title, body, *, runner=None, dry_run=False)` usando `notify-send` (fallback disponible); no incluir el cuerpo en logs; en dry-run devolver el comando sin ejecutarlo.
4. Integrar en CLI: agregar `respond` (`--text` o `--text-file`, `--config`, `--dry-run`, `--notify/--no-notify`, `--write-state`) para normalizar, opcionalmente notificar y opcionalmente escribir `state.json` atómico en `response`.
5. Agregar `tests/test_response.py` cubriendo normalización y casos `A`, `1,2`, `A, B, C`, texto largo (alerta + notificación), límite exacto, vacío y dry-run sin ejecución.
6. Agregar fase `p06` a `scripts/verify.sh` y actualizar `PROGRESS.md`/doc con evidencia real.

## Cambios realizados
- `src/dms_visual_agent/response.py`: `ResponseError`, `normalize_response(text)` (strip + colapso de whitespace) y `build_response_payload(text, max_badge_chars)` con regla `len(normalized) <= max_badge_chars`; texto largo devuelve `alert=true` y `text=""`, preservando `full_text`.
- `src/dms_visual_agent/notify.py`: `NotificationError` y `send_notification(...)` usando `notify-send --app-name=dms-visual-agent`; no registra el cuerpo (solo `body_length`), soporta `dry_run` y runner inyectable para tests.
- `src/dms_visual_agent/cli.py`: nuevo subcomando `respond` con `--text`/`--text-file`, `--config`, `--dry-run`, `--notify/--no-notify`, `--write-state`; escribe estado `response` atómico solo si el estado actual es `processing`; captura errores de respuesta/notificación/estado.
- `tests/test_response.py`: 10 tests (normalización, `A`, `1,2`, `A, B, C`, límite exacto, texto largo, vacío rechazado, dry-run sin ejecutar runner, fallo de notify, CLI y escritura de estado).
- `scripts/verify.sh`: fase `p06`.
- `docs/phases/P06-response.md`, `PROGRESS.md`.

## Decisiones y alternativas descartadas
- Se usó `notify-send` (`/usr/bin/notify-send`, presente) como mecanismo de notificación. `dms ipc` no expone una función para enviar notificaciones (`dms ipc notifications` solo maneja DND/clear/dismiss/invokeLast/open/toggle), así que no hay una ruta DMS equivalente verificable en esta versión.
- La notificación solo se envía cuando `alert=true` y `--notify` está activo (default). En dry-run se construye el comando pero no se ejecuta.
- El cuerpo completo no se registra en logs; solo se registra `body_length`. El CLI no imprime el texto completo en modo alerta, solo metadatos JSON.
- `respond --write-state` exige estado actual `processing` para respetar la máquina de estados; no fuerza transiciones inválidas.

## Supuestos no verificados
- No se verificó visualmente un banner de notificación en una sesión gráfica real; se verificó la construcción/ejecución controlada del comando (`notify-send` presente y dry-run del CLI). El usuario puede comprobarlo manualmente con: `dms-visual-agent respond --text "Texto demasiado largo para badge" --config examples/config.example.json`.
- P06 no conecta todavía el flujo completo capture→backend→respond; esa integración queda para fases posteriores (widget/flujo principal).

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `pytest tests/test_response.py` | Casos de normalización/notificación en verde | `10 passed in 0.02s` | ✅ |
| `./scripts/verify.sh p06` | `[verify] p06 OK` | `[verify] p06 OK` | ✅ |
| `pytest tests` completo | Sin regresiones | `96 passed in 0.08s` | ✅ |

## Evidencia
```text
$ ./scripts/verify.sh p06
[verify] phase=p06
[verify] git status --short
 M PROGRESS.md
 M scripts/verify.sh
 M src/dms_visual_agent/cli.py
 M src/dms_visual_agent/notify.py
?? docs/phases/P06-response.md
?? src/dms_visual_agent/response.py
?? tests/test_response.py
[verify] ruff check .
All checks passed!
[verify] pytest tests/test_response.py
..........                                                               [100%]
10 passed in 0.02s
[verify] normalized short/long responses
response_normalization_ok
[verify] cli respond dry-run notification
{"state": "response", "text": "", "alert": true, "normalized_length": 32, "notified": false, "notification": {"sent": false, "dry_run": true, "command": ["/usr/bin/notify-send", "--app-name=dms-visual-agent", "dms-visual-agent"], "body_length": 32}, "state_path": null}
[verify] p06 OK

$ .venv/bin/pytest tests
........................                                                 [100%]
96 passed in 0.08s
```

## Revisión
- Revisión (rol planificador, misma sesión): diff limitado a response/notify/CLI/tests/script/docs. No se exponen respuestas completas en logs; la notificación registra solo longitud. Sin rutas personales ni secretos añadidos.
- Se confirmó que `dms ipc notifications` no ofrece envío; se usó `notify-send` presente en el sistema.

## Riesgos y siguiente paso
- Riesgo: en entornos sin servidor de notificaciones, `notify-send` puede fallar; el error queda reportado y la lógica de normalización/estado sigue siendo testeable por separado.
- Siguiente paso: esperar confirmación del usuario para tag `phase-p06-ok` y merge `--no-ff` en `develop`; luego abrir P07 (widget DMS).

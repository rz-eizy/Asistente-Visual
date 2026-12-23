# P08 — Robustez y errores

- **Rama:** `feat/p08-hardening`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-23 / 2026-12-23
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Misma sesión (roles separados por paso); ver `docs/MODELS.md`.

## Objetivo
Conectar el ciclo completo `captura -> processing -> backend -> response/error` en `toggle`, endurecer el manejo de fallos (herramientas ausentes, red, credenciales/sesión, configuración inválida) y ofrecer un `doctor` real que permita diagnosticar el entorno. Ante cualquier fallo, el estado compartido debe reflejar `error` con un mensaje legible y el widget debe poder recuperarse volviendo a `idle` con un clic o con `reset`.

## Plan
1. Crear la rama `feat/p08-hardening` desde `develop` y este documento con el plan antes de implementar.
2. Añadir un módulo de orquestación (`pipeline.py`) para ejecutar `active -> processing -> backend.send() -> normalización -> response`; persistir `error` con mensaje legible si falla el backend, la respuesta o la red. Las notificaciones de respuestas largas se envían tras guardar `response`; un fallo de notificación se registra como advertencia sin perder la respuesta.
3. Endurecer `capture.py`: convertir `FileNotFoundError`/`OSError` de `subprocess.run` en `CaptureError` con mensaje que nombre la herramienta ausente (`slurp`, `grim`, `wl-copy`) y guardar estado `error`; una herramienta ausente nunca debe interpretarse como cancelación de `slurp`.
4. Endurecer `notify.py` y `backends/gemini_api.py`: envolver errores de ejecución/red (`OSError`) en sus errores de dominio con mensajes legibles y sin filtrar secretos; mantener el placeholder de `cdp_brave` con error claro cuando no está disponible Brave/CDP.
5. Endurecer `cli.py`: no ocultar una configuración por defecto malformada (`_load_config_or_default` solo usa defaults si el archivo no existe); `toggle` ejecuta el ciclo completo y persiste `error` ante fallos; `reset` se recupera de un `state.json` corrupto volviendo a `idle`; implementar `doctor` real (herramientas, configuración, variable de API) con salida JSON y código de salida 1 si falta algo requerido.
6. Añadir `tests/test_hardening.py`: fallos por `slurp`/`grim`/`wl-copy` ausentes, sin red (`URLError`), sin clave de API (`GEMINI_API_KEY`), backend `cdp_brave` no implementado/sin Brave, configuración malformada, `doctor` OK/fallo, recuperación `error -> reset -> idle` y reintento exitoso; actualizar pruebas de `toggle` para el flujo completo.
7. Actualizar `scripts/verify.sh` con la fase `p08` (ruff, pruebas de hardening y ciclo, simulación CLI con herramienta ausente y recuperación, smoke de `doctor`), actualizar `PROGRESS.md`, ejecutar verificaciones y registrar evidencia real antes de marcar ✅.

## Cambios realizados
- `src/dms_visual_agent/pipeline.py`: nuevo orquestador `process_capture()` que exige estado `active`, pasa a `processing`, invoca el backend, normaliza la respuesta y guarda `response`; ante fallos guarda `error` con mensaje legible antes de relanzar. Las respuestas largas notifican con `notify-send`; si la notificación falla, mantiene `response` alert y devuelve `notification_error`.
- `src/dms_visual_agent/doctor.py`: nuevo diagnóstico `build_doctor_report()` con salida JSON: valida configuración (sin ocultar errores), comprueba `slurp` (si `region`), `grim`, `wl-copy`, `notify-send`, herramientas opcionales (`hyprctl`, `dms`, `jq`, `brave`) y presencia de la variable de API de Gemini sin mostrar su valor. `brave` es requerido solo con backend `cdp_brave`.
- `src/dms_visual_agent/cli.py`: `toggle` ejecuta captura + pipeline completo con bloqueo de instancia única (`toggle.lock` mediante `fcntl.flock` no bloqueante en `$XDG_RUNTIME_DIR`) y logging cuando se ignora; `toggle` y `reset` aceptan `--config`; `_load_config_or_default()` solo usa defaults cuando no existe el archivo de configuración por defecto; `reset` recupera un `state.json` corrupto escribiendo `idle`; `doctor` real con opción `--config` y código de salida 1 si falta algo requerido.
- `src/dms_visual_agent/capture.py`: errores de comandos ausentes o no ejecutables se convierten en `CaptureError` con nombre de la herramienta (`required command not found: slurp|grim|wl-copy`); se persiste estado `error` y una herramienta ausente no se confunde con cancelación de `slurp`.
- `src/dms_visual_agent/notify.py`: errores de ejecución de `notify-send` envueltos en `NotificationError`.
- `src/dms_visual_agent/backends/gemini_api.py`: errores de lectura de imagen y de red (`OSError`) envueltos en `BackendError` con mensajes legibles.
- `dms-widget/VisualAgentWidget.qml`: al recibir estado `error` con mensaje, lo registra con `console.warn` para diagnóstico; mantiene la píldora nativa, sin popout, y el clic en `error`/`active`/`response` ejecuta `reset` para recuperarse a `idle`.
- `tests/test_cli_toggle.py`: actualizado el flujo de `toggle` exitoso para esperar `response` tras captura + backend simulado.
- `tests/test_hardening.py`: 16 pruebas nuevas de fallos y recuperación (herramientas ausentes, red, API key, `cdp_brave`, notificaciones, estado corrupto, configuración malformada, `doctor`, errores de red de Gemini, bloqueo de instancia única `toggle.lock` y `--config` en `toggle`/`reset`).
- `scripts/verify.sh`: fase `p08` añadida (ruff, pruebas de hardening/ciclo, `qmllint`, simulación CLI de `grim` ausente con estado `error` y `reset` a `idle`, smoke JSON de `doctor`).
- `PROGRESS.md`: fila P08 actualizada.

## Decisiones y alternativas descartadas
- **Orquestación en `pipeline.py`**: se separa del CLI para poder probar el ciclo completo con backend/notificador simulados sin depender de la red; se descartó meter toda la lógica en `_cmd_toggle`.
- **Fallo de notificación no fatal**: si la respuesta ya se guardó como `response` alert y falla `notify-send`, no se destruye la respuesta; se devuelve `notification_error` y se registra advertencia. Así el widget sigue mostrando `!` y el texto permanece en `state.json`.
- **Herramienta ausente = error, no cancelación**: `slurp` solo se considera cancelado si sale con código distinto de 0 tras ejecutarse; si no existe el binario, es `error` con mensaje `required command not found: ...`. Se descartó tratar cualquier fallo de `slurp` como cancelación.
- **Configuración malformada visible**: solo se usa `default_config()` si el archivo por defecto no existe; un JSON inválido o esquema incorrecto produce `ConfigError` legible en lugar de caer silenciosamente a defaults.
- **`doctor` con checks requeridos/opcionales**: las herramientas de captura y `notify-send`, la configuración y la variable de API de Gemini son requeridas; `hyprctl`, `dms`, `jq` y `brave` son opcionales salvo que se seleccione `cdp_brave` (donde `brave` pasa a requerido). No imprime valores de claves ni contenido de respuestas.
- **Backend CDP/Brave**: se mantiene el placeholder de P05 con error claro; `doctor` reporta `brave` como requerido si se elige `cdp_brave`. La ruta recomendada sigue siendo `gemini_api`.
- **Recuperación de estado corrupto en `reset`**: se prefiere que `reset` repare el archivo escribiendo `idle` en vez de dejar al usuario bloqueado. Se descartó borrar el archivo (perdería el esquema esperado por el widget).
- **Widget**: no se añadió popout ni se cambió el layout; solo se registra el mensaje de error en el log de DMS además de mostrar `ERR`. El clic en `error` ya ejecutaba `reset` y se mantiene.

## Supuestos no verificados
- La prueba de red real contra la API de Gemini no se ejecutó automáticamente; se simularon `URLError`, `HTTPError`, timeout y `OSError` con dobles de prueba. `doctor` real en este entorno reportó `GEMINI_API_KEY is set` y todas las herramientas presentes.
- La validación visual del estado `error` en la píldora no se repitió con captura de pantalla; el widget lee `state.json` con `FileView` y la ruta de renderizado de `error` ya estaba implementada. El cambio QML de esta fase solo añade `console.warn` y pasó `qmllint` sin errores.
- El backend `cdp_brave` sigue sin implementación funcional (placeholder de P05); las pruebas cubren que produce `BackendError` y que el ciclo guarda `error`, no una sesión real de Brave/Gemini web.
- `notify-send` real no se disparó en las pruebas automatizadas (se usó notificador simulado); sí se comprobó su presencia con `doctor`.

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `./scripts/verify.sh p08` | ruff + pruebas hardening/ciclo + qmllint + simulación grim ausente y recuperación + smoke doctor OK | `All checks passed!`; `84 passed`; `qmllint_ok`; `missing_grim_error_state_ok`; `error_reset_recovery_ok`; `doctor_json_ok`; `p08 OK` | ✅ |
| `.venv/bin/python -m pytest -q` | Suite completa en verde | `118 passed` | ✅ |
| Simulación CLI `toggle` sin `grim` (PATH con `slurp` falso) | exit 1, `state=error` con mensaje de `grim`, `reset` vuelve a `idle` | `TOGGLE_RC=1`, `required command not found: grim`, estado `error` y luego `idle` | ✅ |
| `PYTHONPATH=src .venv/bin/python -m dms_visual_agent.cli doctor` (entorno real) | JSON con `ok: true` y checks de herramientas/config/API | `ok: true`, backend `gemini_api`, todas las herramientas presentes, `GEMINI_API_KEY is set` | ✅ |
| `bash -n scripts/verify.sh` y `git diff --check` | Sin errores de sintaxis/espacios | Sin salida, exit 0 | ✅ |

## Evidencia
Salida real de `bash scripts/verify.sh p08` (2026-12-23):

```text
[verify] phase=p08
[verify] git status --short
 M PROGRESS.md
 M dms-widget/VisualAgentWidget.qml
 M scripts/verify.sh
 M src/dms_visual_agent/backends/gemini_api.py
 M src/dms_visual_agent/capture.py
 M src/dms_visual_agent/cli.py
 M src/dms_visual_agent/notify.py
 M tests/test_cli_toggle.py
?? docs/phases/P08-hardening.md
?? src/dms_visual_agent/doctor.py
?? src/dms_visual_agent/pipeline.py
?? tests/test_hardening.py
[verify] ruff check .
All checks passed!
[verify] pytest hardening/cycle tests
........................................................................ [ 85%]
............                                                             [100%]
84 passed in 0.10s
[verify] qmllint widget
qmllint_ok
[verify] missing grim CLI failure + reset recovery
missing_grim_error_state_ok
error_reset_recovery_ok
[verify] doctor json smoke
doctor_json_ok
[verify] p08 OK
```

Suite completa:

```text
$ .venv/bin/python -m pytest -q
........................................................................ [ 61%]
..............................................                           [100%]
118 passed
```

Diagnóstico real (`doctor`) en el entorno de pruebas:

```text
$ PYTHONPATH=src .venv/bin/python -m dms_visual_agent.cli doctor
{"ok": true, "backend": "gemini_api", "capture_mode": "region", "checks": [{"name": "config", "kind": "config", "required": true, "ok": true, "detail": "using built-in defaults (no config file)"}, {"name": "slurp", "kind": "command", "required": true, "ok": true, "detail": "/usr/bin/slurp"}, {"name": "grim", "kind": "command", "required": true, "ok": true, "detail": "/usr/bin/grim"}, {"name": "wl-copy", "kind": "command", "required": true, "ok": true, "detail": "/usr/bin/wl-copy"}, {"name": "notify-send", "kind": "command", "required": true, "ok": true, "detail": "/usr/bin/notify-send"}, {"name": "hyprctl", "kind": "command", "required": false, "ok": true, "detail": "/usr/bin/hyprctl"}, {"name": "dms", "kind": "command", "required": false, "ok": true, "detail": "/usr/bin/dms"}, {"name": "jq", "kind": "command", "required": false, "ok": true, "detail": "/usr/bin/jq"}, {"name": "brave", "kind": "command", "required": false, "ok": true, "detail": "/usr/bin/brave"}, {"name": "api_key", "kind": "env", "required": true, "ok": true, "detail": "GEMINI_API_KEY is set"}], "missing_required": [], "missing_optional": []}
```

## Revisión
- Revisión de planificador sobre el diff de la rama: se comprobó que no hay rutas personales `/home/`, secretos, contenido de `.env` ni respuestas completas en logs/salidas; no se modificaron archivos DMS autogenerados ni archivos fuera del repositorio. Observaciones bloqueantes: ninguna.

## Riesgos y siguiente paso
- **Riesgo**: la API de Gemini puede cambiar de modelo o formato; el backend y el error HTTP se muestran de forma legible, y `doctor` permite comprobar la variable de entorno sin exponerla.
- **Riesgo**: `cdp_brave` no está implementado; si se selecciona, el ciclo termina en `error` con mensaje claro. Para uso real debe usarse `gemini_api`.
- **Siguiente paso**: P09 — documentación pública y release; antes de cerrar, confirmar si se desea integrar esta rama en `develop` mediante merge `--no-ff` (con confirmación del usuario) y, si se quiere el `console.warn` del widget, reinstalar la copia del plugin en `~/.config/dms/plugins/dmsVisualAgent/` y recargar con `dms ipc call plugins reload dmsVisualAgent`.

# P07 — Widget DMS (píldora QML)

- **Rama:** `feat/p07-dms-widget`
- **Estado:** 🟨 (implementación/validación estática lista; verificación visual pendiente en sesión gráfica DMS)
- **Fecha de inicio / cierre:** 2026-12-16 / —
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Misma sesión (roles separados por paso); ver `docs/MODELS.md`.

## Objetivo
Crear la píldora de DMS/Quickshell que muestra el estado del asistente (`idle`, `active`, `processing`, `response`, `error`) leyendo el estado expuesto por CLI y ejecutando `toggle/reset` al hacer clic, sin depender de polling agresivo.

## Plan
1. Inspeccionar documentación local y ejemplos reales de plugins DMS instalados (`plugin.json`, `PluginComponent`, `DankBarWidget.qml`, uso de `Process`/`FileView`/timers) antes de escribir QML.
2. Implementar plugin en `dms-widget/`: `plugin.json` + componente QML de barra con representación de estados, popout mínimo y acción de clic.
3. El widget debe leer estado vía `dms-visual-agent status` (o archivo de estado XDG como fallback) y refrescar con sondeo <= 500 ms solo cuando no esté idle; en idle usar intervalo mayor.
4. Clic: si estado `response` o `error` ejecutar `dms-visual-agent reset`; si `idle` ejecutar `dms-visual-agent toggle`; en `active/processing` ignorar/mostrar estado.
5. Añadir script de verificación estática (`scripts/verify.sh p07`) y pruebas Python para la lógica de representación/parseo si se extrae helper; al menos validar JSON/QML estructura y comandos.
6. Registrar evidencia. La verificación visual en barra requiere instalar el plugin en `~/.config/dms/plugins/` y reiniciar DMS; no se hará fuera del repo sin confirmación.

## Cambios realizados
- `dms-widget/plugin.json`: manifiesto de plugin DMS tipo `widget` (`id=dmsVisualAgent`, componente `VisualAgentWidget.qml`, permisos vacíos).
- `dms-widget/VisualAgentWidget.qml`: `PluginComponent` con píldora horizontal/vertical, icono+texto por estado (`idle/active/processing/response/error`), popout con detalle y botón acción, sondeo de estado con `dms-visual-agent status` (400 ms fuera de idle, 2000 ms en idle), acciones por clic (`toggle` en idle, `reset` en `response/error`).
- `src/dms_visual_agent/cli.py`: implementados `toggle` y `reset` reales (transiciones de estado seguras; `processing` se ignora; `toggle` en idle dispara `capture`; `response/error` resetean a idle y limpian captura best-effort).
- `tests/test_cli_toggle.py`: pruebas de `toggle/reset` (reset de response, reset idempotente en idle, toggle ignorado en processing).
- `scripts/verify.sh`: fase `p07` (ruff, pytest state/response/cli-toggle, validación JSON manifest, `qmllint` best-effort, smoke CLI toggle/reset con runtime dir aislado).

## Decisiones y alternativas descartadas
- **Contrato de plugin**: se siguió el patrón real de plugins Dux/DMS (`plugin.json` + `PluginComponent` con `horizontalBarPill`/`verticalBarPill`/`popoutContent`) usando ejemplos oficiales `DankPomodoroTimer` y `DankBatteryAlerts` (`https://github.com/duxlabs-dev/dux-plugins`, rama `master`) porque no hay plugins DMS instalados localmente en `~/.config/DankMaterialShell/` ni `/usr/share` con QML de referencia.
- **Fuente de estado**: el widget consulta `dms-visual-agent status` (CLI) en vez de leer directamente el archivo; esto mantiene el contrato de estado en la CLI y evita acoplar la ruta XDG en QML. Sondeo 400/2000 ms (cumple <=500 ms cuando no está idle).
- **Acción en click**: `toggle` solo inicia ciclo desde `idle`; en `active/processing` no dispara acción nueva (evita duplicados). `response/error` -> `reset`.
- **No instalación automática**: no se copia el plugin a `~/.config/dms/plugins/` ni se reinicia DMS; se deja instalación como paso manual/confirmado por el usuario (regla de no tocar archivos fuera del repo).

## Supuestos no verificados
- El runtime DMS/Quickshell del sistema carga plugins desde `~/.config/DankMaterialShell/plugins/` o la ruta equivalente usada por `dms plugins install`; no se pudo confirmar ruta local porque no hay plugins instalados y no existe doc local. La doc oficial indica instalación vía `dms plugins install` y estructura de plugin con `plugin.json`.
- `qmllint` no puede resolver imports `qs.*`/`Quickshell` fuera del runtime de DMS; por eso la verificación de QML es best-effort (exit 255 observado). La validación visual real queda pendiente.
- La ejecución de `dms-visual-agent` desde el widget asume que el comando está en PATH del entorno de DMS.

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `./scripts/verify.sh p07` | ruff + pytest + manifest JSON + smoke toggle/reset OK | OK (`ruff` passed; `47 passed`; manifest JSON OK; smoke `cli_toggle_reset_ok`; `p07 OK`). `qmllint` reportó `exit:255` por imports DMS no resolubles fuera de runtime (best-effort). | ✅ (estática/parcial) |
| `PYTHONPATH=src .venv/bin/python -m dms_visual_agent.cli status` | JSON de estado | `{"state":"idle","text":"","alert":false,"updated_at":"...","error":null}` | ✅ |
| Prueba visual DMS (instalar plugin y ver píldora) | Píldora visible, 4 estados + error, click reset/toggle, sin errores en log Quickshell | **No ejecutada** (requiere sesión gráfica/instalación en config de usuario y confirmación) | ❌ pendiente |

## Evidencia
Salida resumida de `scripts/verify.sh p07` (2026-12-16):

```text
[verify] phase=p07
[verify] git status --short
 M scripts/verify.sh
 M src/dms_visual_agent/cli.py
?? dms-widget/VisualAgentWidget.qml
?? dms-widget/plugin.json
?? docs/phases/P07-dms-widget.md
?? tests/test_cli_toggle.py
[verify] ruff check .
All checks passed!
[verify] pytest tests/test_response.py tests/test_state.py tests/test_cli_toggle.py
...............................................                          [100%]
47 passed in 0.05s
[verify] plugin manifest json
[verify] qmllint (best-effort; DMS QML imports may be unresolved outside shell runtime)
qmllint_exit:255 (expected when DMS imports are unavailable outside runtime)
[verify] toggle/reset cli smoke (isolated runtime dir)
cli_toggle_reset_ok
[verify] p07 OK
```

Smoke manual CLI (`toggle/reset`):
- `reset` en idle -> idle.
- estado forzado a `response` + `toggle` -> vuelve a `idle`.
- estado forzado a `processing` + `toggle` -> `{"ignored": true, "state": "processing"}`.

## Revisión
- Pendiente revisión de planificador sobre `git diff develop...HEAD` tras evidencia visual/confirmación.

## Riesgos y siguiente paso
- **Riesgo**: API QML de DMS puede diferir en nombres/props (`PopoutComponent`, `DButton`, `Theme.barTextSize`) según versión; se basó en plugins oficiales `dux-plugins`. Validar en runtime real.
- **Riesgo**: si `dms-visual-agent` no está en PATH del shell DMS, el widget no podrá ejecutar acciones.
- **Siguiente paso**: confirmar con usuario la prueba visual. Comando sugerido (no ejecutado por agente): copiar `dms-widget/` a la ruta de plugins de DMS del usuario y recargar/reiniciar DMS; luego probar estados con `dms-visual-agent status` + `toggle/reset`. Tras validación visual, marcar P07 ✅, commit docs, tag `phase-p07-ok` y merge a `develop`.

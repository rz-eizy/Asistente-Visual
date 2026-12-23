# P07 — Widget DMS (píldora QML)

- **Rama:** `feat/p07-dms-widget`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-16 / 2026-12-23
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
- `dms-widget/VisualAgentWidget.qml`: `PluginComponent` usando la píldora integrada de DMS (`pillIcon`, `pillText`, `pillIconColor`, `pillTextColor`, `pillSpinning`, `pillActive`) con acción directa `pillClickAction`, sin popout ni `MouseArea`/`Row`/`Column` anidados. Lee `$XDG_RUNTIME_DIR/dms-visual-agent/state.json` con `FileView` (`watchChanges`) y recarga periódica de archivo de 500 ms (sin subprocesos en reposo), valida los 5 estados (`idle/active/processing/response/error`) y muestra `active` (`ON`), `processing` (`...` + spinner), `response` corto (texto), `response` alerta (`!`) y `error` (`ERR` + color de error). Clic en `idle` -> `toggle`; en `active` (cancelar captura pendiente/salir de ON), `response`/`error` o error de acción -> `reset`; en `processing` se ignora. `busyAction` se libera en `onExited`/`onRunningChanged` y mediante temporizadores de respaldo (`actionStartTimer` y `actionSettleTimer`); los errores de stderr y de arranque se reflejan como `ERR` y en el log (`console.warn`). Se eliminó `onErrorOccurred` porque `Quickshell.Io/Process` en esta versión no expone esa señal QML (solo `started`, `exited` y `runningChanged`, verificado en `quickshell-io.qmltypes`).
- `src/dms_visual_agent/capture.py`: `_run()` lanza `slurp`/`grim` con `stdin=subprocess.DEVNULL` cuando no se pasan bytes de entrada. Esto corrige el bloqueo de `slurp` 1.5 bajo DMS: si stdin no es TTY, `slurp` interpreta que debe leer rectángulos predefinidos por pipe y nunca abre el overlay de selección. Sin este arreglo, el proceso quedaba esperando en `anon_pipe_read` y el widget permanecía en `ON` indefinidamente.
- `src/dms_visual_agent/cli.py`: `toggle` en idle y `capture` pasan `state_path=default_state_path()` a `run_capture`, de modo que el CLI escribe realmente `active`/`idle`/`error` en el archivo compartido; se mantienen `toggle`/`reset` reales (`processing` se ignora; `response/error` resetean a idle y limpian captura best-effort).
- `tests/test_cli_toggle.py`: pruebas de `toggle/reset` (reset de response, reset idempotente en idle, toggle ignorado en processing) y pruebas nuevas de `toggle` desde idle con captura simulada (escritura de `active` en `state.json`) y cancelación de `slurp` (vuelta a `idle`).
- `scripts/verify.sh`: fase `p07` ampliada con verificación del contrato del widget (sin `popoutContent`/`MouseArea`, con `pillClickAction` y `FileView`) y smoke CLI que valida `status`/`toggle` para `response` corto, `response` alerta, `error` y `processing`.

## Decisiones y alternativas descartadas
- **Contrato de plugin (DMS 2.2.1)**: se verificó el código instalado de `Modules/Plugins/PluginComponent.qml`, `Modules/SurfaceWidgets/BarPill.qml` y plugins de ejemplo locales. La píldora integrada (`pillIcon`/`pillText`/`pillClickAction`) es la vía soportada: `BarPill` calcula `widgetPadding` (8 por defecto) y ancho implícito, evitando el solapamiento y los warnings de anchors que producía el `Row`/`Column` custom (`Cannot specify ... anchors for items inside Row/Column`).
- **Sin popout**: se eliminó `popoutContent`; el widget es una píldora interactiva directa en la barra (clic izquierdo ejecuta la acción según estado). Alternativa descartada: mantener el popout con botón `Capturar`, que añadía un panel intermedio no deseado.
- **Fuente de estado**: se lee directamente `$XDG_RUNTIME_DIR/dms-visual-agent/state.json` con `FileView` + recarga de archivo cada 500 ms. Se descartó el sondeo con `dms-visual-agent status` porque cada invocación del CLI consume ~70 ms de CPU y elevaba el uso en reposo; además `FileView` reacciona a los cambios atómicos del CLI. La acción de clic sí invoca el CLI (`toggle`/`reset`).
- **Acción en click**: `idle` -> `toggle`; `active` -> `reset` (permite cancelar una captura pendiente o salir de `ON` con otro clic cuando no hay acción en curso); `response/error` -> `reset`; `processing` se ignora (evita duplicados). Si una acción falla, se muestra `ERR` localmente hasta que se resetea/reintenta.
- **Captura de región bajo DMS**: `_run()` usa `stdin=DEVNULL` para `slurp` y `grim`. Se verificó con `man slurp` (slurp 1.5.0) y con una prueba controlada que `slurp` con stdin pipe abierto se queda bloqueado sin conectar a Wayland, mientras que con `DEVNULL` intenta conectar de inmediato (con `WAYLAND_DISPLAY` inválido sale rc=1 `failed to create display`).
- **Alcance de esta fase**: `toggle` solo ejecuta captura y pega el PNG en el portapapeles; no llama todavía al backend Gemini ni pasa a `processing`/`response`. El estado permanece en `active` tras capturar por diseño hasta conectar el flujo completo captura -> `ask` -> `respond` (fase posterior); el clic en `active` o `dms-visual-agent reset` vuelve a `idle`.
- **Actualización P08 (2026-12-23)**: el flujo completo `captura -> processing -> backend -> response/error` quedó conectado en `pipeline.py` y `cli.py`; `toggle` ya no se queda en `active` tras capturar. Ver `docs/phases/P08-hardening.md`.
- **Manejo de errores de `Process`**: la API real de `Quickshell.Io/Process` en el entorno (`/usr/lib/qt6/qml/Quickshell/Io/quickshell-io.qmltypes`) solo declara las señales `started`, `exited`, `runningChanged` y cambios de propiedades; `onErrorOccurred` es un método interno de C++ y no una señal QML asignable. Se usa `onStarted`, `onExited`, `onRunningChanged` y dos `Timer` de respaldo (arranque y salida) para no bloquear `busyAction` si el comando no arranca o no llega la notificación de salida. Un fallo muestra `ERR` y escribe un `console.warn` sin registrar contenido de capturas ni respuestas.
- **No instalación automática**: no se copia el plugin a `~/.config/dms/plugins/` ni se modifica configuración de Hyprland/DMS del usuario; se deja como paso manual/confirmado por el usuario (regla de no tocar archivos fuera del repo). Se confirmó que la copia instalada está en `~/.config/dms/plugins/dmsVisualAgent/` y que `dms ipc call plugins reload dmsVisualAgent` recarga el plugin sin reiniciar DMS.

## Supuestos no verificados
- La ejecución de `dms-visual-agent` desde el widget asume que el comando está en PATH del entorno de DMS; el paquete pipx instalado es editable y apunta a `src/` del repo, por lo que los cambios Python aplican sin reinstalar. Si se cambiara a instalación no editable, habría que reinstalar.
- `dms-visual-agent toggle` en esta fase solo captura (`slurp` -> `grim` -> `wl-copy`) y deja el estado en `active`; el envío al backend Gemini (`ask`/`respond`) y el paso automático a `processing`/`response` quedan pendientes de integrar en una fase posterior (P08).
- No se necesita configuración extra de Hyprland para el widget: el clic y la captura usan `slurp`/`grim`/`wl-copy` directamente. Los snippets de P04 se consolidaron en `examples/asistente.example.lua` y se instalan como `$XDG_CONFIG_HOME/hypr/dms/asistente.lua`, cargado con `require("dms.asistente")` desde `hyprland.lua`; no se editan archivos autogenerados de DMS (`binds.lua`, `windowrules.lua`, `colors.lua`).

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `./scripts/verify.sh p07` | ruff + pytest + manifest JSON + contrato widget + smoke estados OK | OK (`ruff` passed; `56 passed`; manifest JSON OK; contrato widget OK; `qmllint_ok`; smoke `cli_toggle_reset_ok` con `response` corto/alerta, `error`, `processing`; `p07 OK`). | ✅ |
| `.venv/bin/python -m pytest` | Suite completa en verde | `102 passed in 0.10s` | ✅ |
| Prueba controlada `slurp` con `WAYLAND_DISPLAY=invalid-test-display` | Con stdin pipe abierto se bloquea; con `DEVNULL` sale rc=1 `failed to create display` | `pipe_open poll= None` / `devnull exited_rc= 1 stderr= 'failed to create display'` | ✅ |
| `dms ipc call plugins list` | `dmsVisualAgent [loaded]` en DMS 2.2.1 | `dmsVisualAgent [loaded]` tras instalar la copia corregida y recargar. | ✅ |
| `grep -n "Signal" /usr/lib/qt6/qml/Quickshell/Io/quickshell-io.qmltypes` (sección `Process`) | Confirmar señales reales de `Process` | Señales `started`, `exited(exitCode, exitStatus)`, `runningChanged`; sin `errorOccurred`. | ✅ |
| Prueba visual DMS (copia instalada y recargada por el usuario) | Píldora con padding correcto, sin popout, estados visibles, clic captura/reset, sin errores QML | Confirmado por el usuario: clic en `idle` abre overlay `slurp`, pasa a `ON`; `Esc` cancela y vuelve a `idle`; clic en `ON` vuelve a `idle`. Sin errores QML en el log de DMS. | ✅ |

## Evidencia
Salida real de `scripts/verify.sh p07` (2026-12-22):

```text
[verify] phase=p07
[verify] git status --short
 M dms-widget/VisualAgentWidget.qml
 M scripts/verify.sh
 M src/dms_visual_agent/cli.py
 M tests/test_cli_toggle.py
[verify] ruff check .
All checks passed!
[verify] pytest tests/test_response.py tests/test_state.py tests/test_cli_toggle.py
.................................................                        [100%]
49 passed in 0.06s
[verify] plugin manifest json
[verify] widget contract: direct pill action, no popout, FileView state source
[verify] qmllint (best-effort; DMS QML imports may be unresolved outside shell runtime)
qmllint_ok
[verify] toggle/reset cli smoke (isolated runtime dir)
cli_toggle_reset_ok
[verify] p07 OK
```

Suite completa:

```text
All checks passed!
........................................................................ [ 71%]
.............................                                            [100%]
101 passed in 0.09s
```

Error QML observado al cargar la primera copia nueva en DMS (causa del `disabled`):

```text
ERROR qml: [PluginService:572] component error dmsVisualAgent widget file://$XDG_CONFIG_HOME/dms/plugins/dmsVisualAgent/VisualAgentWidget.qml?revision=1:176:9: Cannot assign to non-existent property "onErrorOccurred"
$ dms ipc call plugins list
dmsVisualAgent [disabled]
```

Verificación de la API real de `Quickshell.Io/Process` en `/usr/lib/qt6/qml/Quickshell/Io/quickshell-io.qmltypes`:

```text
Signal { name: "started" }
Signal { name: "exited"; Parameter { name: "exitCode"; type: "int" } Parameter { name: "exitStatus"; type: "QProcess::ExitStatus" } }
Signal { name: "runningChanged" }
```

Corrección aplicada en el repo: eliminado `onErrorOccurred`; `busyAction` se libera en `onExited`/`onRunningChanged` y con temporizadores de respaldo, mostrando `ERR` + `console.warn` si el comando no arranca o falla. Pendiente reinstalar la copia instalada para validar carga y estados.

Diagnóstico de la píldora atascada en `ON` sin overlay (2026-12-23):

```text
$ cat $XDG_RUNTIME_DIR/dms-visual-agent/state.json
{"state":"active","text":"","alert":false,"updated_at":"2026-12-23T01:38:36Z","error":null}

$ ps -o pid,ppid,etime,cmd -p 15421,15422
15421 14389 08:57 .../dms-visual-agent toggle
15422 15421 08:57 slurp
```

`slurp` no tenía socket Wayland (solo pipes 0/1/2) y esperaba en `anon_pipe_read`. Causa: `man slurp` 1.5.0 indica que si stdin no es TTY lee rectángulos predefinidos; el `Process` de DMS/Quickshell entrega un pipe abierto como stdin. Corregido en `capture.py` con `stdin=subprocess.DEVNULL`; prueba controlada:

```text
pipe_open poll= None          # bloqueado con stdin pipe abierto
devnull exited_rc= 1 stderr= 'failed to create display'   # intenta Wayland y falla por display inválido
```

Verificación tras el arreglo: `ruff` OK, `102 passed`, `verify.sh p07` OK con `56 passed`, `qmllint_ok`.

Validación visual final confirmada por el usuario (2026-12-23):

- Al hacer clic en `idle` se abre el overlay de selección de `slurp` y la píldora pasa a `ON`.
- Al pulsar `ESC` durante la selección se cancela y vuelve a `idle`.
- Al hacer clic sobre la píldora en `ON` vuelve al estado `idle` por defecto.
- Cambios de Hyprland aplicados por el usuario en `~/.config/hypr/dms/asistente.lua` (bind `SUPER + CTRL + 0` + window rule `^dms-visual-agent-gemini$`) y cargados con `require("dms.asistente")` en `~/.config/hypr/hyprland.lua`; se reflejó el patrón en `examples/asistente.example.lua` y en el instalador de snippets.

Carga del plugin y log de DMS tras la corrección:

```text
$ dms ipc call plugins list
dmsVisualAgent [loaded]

INFO qml: [DBarBody] DankBar: Plugin loaded: dmsVisualAgent
(no ERROR del plugin en el log de dms.service)
```

Diagnóstico previo confirmado en logs de DMS (causa del solapamiento en la copia antigua):

```text
WARN scene: QML Row at .../VisualAgentWidget.qml[129:9]: Cannot specify left, right, horizontalCenter, fill or centerIn anchors for items inside Row. Row will not function.
WARN scene: QML Column at .../VisualAgentWidget.qml[162:9]: Cannot specify top, bottom, verticalCenter, fill or centerIn anchors for items inside Column. Column will not function.
```

## Revisión
- Revisión (rol planificador, misma sesión, pasos separados): diff limitado a widget, captura/CLI, pruebas, `verify.sh`, snippets de Hyprland y documentación; sin secretos, tokens ni rutas personales en el contenido añadido (la evidencia con rutas del usuario se normalizó a variables XDG).
- Se verificó la API real de `Quickshell.Io/Process` antes de corregir (sin `onErrorOccurred`), se corrigió el bloqueo de `slurp` por stdin no TTY y se validó visualmente el flujo tras instalar y recargar el plugin.
- Se actualizó la ubicación de los snippets de Hyprland a `examples/asistente.example.lua` / `~/.config/hypr/dms/asistente.lua` tras confirmar el usuario que DMS regenera `binds-user.lua`/`windowrules.lua`.
- Sin observaciones bloqueantes.

## Riesgos y siguiente paso
- **Riesgo**: la píldora integrada de DMS (`pillIcon`/`pillText`/`pillClickAction`) requiere DMS 2.2.1+ (API verificada en runtime local); si se usa otra versión de DMS, revisar compatibilidad.
- **Riesgo**: si `dms-visual-agent` no está en PATH del shell DMS, el widget mostrará `ERR` en lugar de fallar silenciosamente; el CLI editable de pipx ya apunta a `src/`.
- **Alcance pendiente (no bloqueante de P07)**: la orquestación completa `toggle -> captura -> processing -> ask -> respond -> response/error` aún no está conectada; `toggle` deja el PNG en portapapeles y `active` hasta el siguiente clic o `reset`. Se abordará en la fase de integración/robustez (P08).
- **Siguiente paso**: commit `docs(p07): mark phase verified`, tag `phase-p07-ok` y, con confirmación del usuario, merge `--no-ff` de `feat/p07-dms-widget` a `develop`; después abrir P08.

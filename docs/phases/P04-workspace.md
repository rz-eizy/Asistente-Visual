# P04 — Special workspace

- **Rama:** `feat/p04-workspace`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-15 / 2026-12-15
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Misma sesión (roles separados por paso); ver `docs/MODELS.md`.

## Objetivo
Aislar la sesión de Gemini en un special workspace de Hyprland (`special:gemini`) sin invadir los workspaces 1–9, proporcionando snippets para el bind `SUPER + CTRL + 0` y la window rule, sin modificar archivos autogenerados por DMS.

## Plan
1. Leer documentación local disponible antes de escribir código: `/usr/share/hypr/hyprland.lua`, `/usr/share/hypr/stubs/hl.meta.lua`, `hyprctl --help`, `hyprctl dispatch --help`, `hyprctl version`, `hyprctl workspaces -j`, `hyprctl clients -j` y la configuración Lua del usuario (solo lectura). Confirmar `hl.bind`, `hl.dsp.workspace.toggle_special`, `hl.window_rule` y el estilo Lua de los dispatchers de `hyprctl`.
2. Implementar `src/dms_visual_agent/workspace.py`: normalización del nombre, construcción de comandos `hyprctl`, generación de snippets Lua, consulta/parseo de `hyprctl clients -j` y verificación de que no haya ventanas del backend en workspaces 1–9.
3. Integrar un subcomando `workspace` en la CLI (`--dry-run`, `--toggle`, `--verify [--class ...] [--title ...]`) sin alterar la máquina de estados.
4. Actualizar los snippets `examples/binds-user.example.lua` y `examples/hyprland-windowrule.example.lua` con las APIs confirmadas y un matcher dedicado (no afectar el Brave normal del usuario).
5. Agregar `scripts/install-workspace-snippets.sh` idempotente con `--dry-run` que muestra el destino XDG propuesto; no ejecutar escrituras reales sin confirmación.
6. Agregar `tests/test_workspace.py` y la fase `p04` en `scripts/verify.sh`.
7. Verificar con tests, dry-run de CLI y una prueba real controlada: ventana temporal en `special:gemini`, `hyprctl clients -j | jq`, toggle del dispatcher y limpieza; registrar evidencia real.

## Cambios realizados
- `src/dms_visual_agent/workspace.py` (implementado: normalización, comandos Lua `hyprctl`, snippets, parseo de clients, `verify_layout`, `build_plan`).
- `src/dms_visual_agent/cli.py` (subcomando `workspace` con `--dry-run`, `--toggle`, `--verify`, `--class`, `--title`, `--config`; helper `_load_config_or_default`).
- `tests/test_workspace.py` (20 tests: nombres, comandos, snippets, parseo, filtros, verificación, dry-run y CLI).
- `examples/binds-user.example.lua` (bind `SUPER + CTRL + 0` vía `hl.dsp.workspace.toggle_special("gemini")`).
- `examples/hyprland-windowrule.example.lua` (regla para clase dedicada `^dms-visual-agent-gemini$`, `workspace = "special:gemini silent"`).
- `scripts/install-workspace-snippets.sh` (nuevo, idempotente, `--dry-run` por defecto, `--write` explícito; nunca toca archivos DMS autogenerados).
- `scripts/verify.sh` (fase `p04`).
- `docs/phases/P04-workspace.md`, `PROGRESS.md`.

## Decisiones y alternativas descartadas
- Se usó documentación local instalada en vez de memorizar APIs: `/usr/share/hypr/hyprland.lua` y `/usr/share/hypr/stubs/hl.meta.lua` confirman `hl.bind`, `hl.dsp.workspace.toggle_special` y `hl.window_rule`.
- Hyprland 0.57.2 interpreta los argumentos de `hyprctl dispatch` como llamadas Lua. La forma clásica (`hyprctl dispatch togglespecialworkspace gemini`) produce error de parseo en esta versión; por eso los comandos construidos son `hyprctl dispatch 'hl.dsp.workspace.toggle_special("gemini")'` y `hyprctl dispatch 'hl.dsp.window.move({ workspace = "special:gemini" })'`.
- La window rule usa una clase dedicada (`dms-visual-agent-gemini`) en lugar de `brave-browser` para no sacar del workspace 1–9 las ventanas normales de Brave del usuario. P05 deberá lanzar Brave con esa clase dedicada.
- Se usa `silent` en la regla para que la ventana de Gemini no robe el foco al abrirse.
- `install-workspace-snippets.sh` solo prepara snippets bajo `$XDG_CONFIG_HOME/dms-visual-agent/snippets`; no escribe en `~/.config/hypr/dms/*.lua` ni en `hyprland.lua`.
- `verify_layout` acepta filtros opcionales por clase y título para poder comprobar una ventana temporal aislada sin interferir con las del usuario.

## Supuestos no verificados
- P05 debe confirmar que Brave acepta `--class=dms-visual-agent-gemini` (o usar otro mecanismo equivalente) para que la regla coincida con la ventana correcta. No se probó este flag en P04.
- No se pulsó físicamente `SUPER + CTRL + 0`. Se verificó el dispatcher equivalente (`hl.dsp.workspace.toggle_special("gemini")`) y se comprobó que `hyprctl binds -j` no tiene otra bind asignada a la tecla `0` con `SUPER + CTRL`.
- Los snippets no se instalaron en la configuración del usuario; solo se generaron, validaron y se probó el stages vía `--dry-run`.
- El estado global de Hyprland se alteró temporalmente durante las pruebas (ventana kitty temporal y cambios de foco/workspace); al final se restauraron las ventanas del usuario a los workspaces 1–2 y no quedaron ventanas de prueba.

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `pytest tests/test_workspace.py` | Tests en verde | `20 passed in 0.01s` | ✅ |
| `./scripts/verify.sh p04` | Salida `[verify] p04 OK` | `[verify] p04 OK` | ✅ |
| `dms-visual-agent workspace --dry-run --config examples/config.example.json` | Imprime comandos y snippets sin ejecutarlos | Comandos Lua + bind + window rule impresos | ✅ |
| `hyprctl clients -j \| jq` con ventana temporal | Ventana en `special:gemini`, ninguna del backend en 1–9 | `workspace.name = "special:gemini"`, `normal_matches: []`, `ok: true` | ✅ |
| Toggle del workspace | El dispatcher alterna existencia de `special:gemini` | Aparece tras el primer toggle y desaparece tras el segundo | ✅ |
| `pytest tests` completo | Sin regresiones | `70 passed in 0.04s` | ✅ |

## Evidencia
```text
$ grep -n 'toggle_special' /usr/share/hypr/stubs/hl.meta.lua /usr/share/hypr/hyprland.lua
/usr/share/hypr/stubs/hl.meta.lua:1028:---@field toggle_special fun(...): HL.Dispatcher
/usr/share/hypr/hyprland.lua:hl.bind(mainMod .. " + S",         hl.dsp.workspace.toggle_special("magic"))

$ XDG_CONFIG_HOME=/tmp/opencode/dms-visual-agent-config ./scripts/verify.sh p04
[verify] phase=p04
[verify] git status --short
 M examples/binds-user.example.lua
 M examples/hyprland-windowrule.example.lua
 M scripts/verify.sh
 M src/dms_visual_agent/cli.py
 M src/dms_visual_agent/workspace.py
?? docs/phases/P04-workspace.md
?? scripts/install-workspace-snippets.sh
?? tests/test_workspace.py
[verify] ruff check .
All checks passed!
[verify] pytest tests/test_workspace.py
....................                                                     [100%]
20 passed in 0.01s
[verify] cli workspace --dry-run
toggle: hyprctl dispatch 'hl.dsp.workspace.toggle_special("gemini")'
move: hyprctl dispatch 'hl.dsp.window.move({ workspace = "special:gemini" })'
bind_lua:
hl.bind("SUPER + CTRL + 0", hl.dsp.workspace.toggle_special("gemini"))
window_rule_lua:
hl.window_rule({
  match = { class = "^dms-visual-agent-gemini$" },
  workspace = "special:gemini silent",
})
[verify] snippets use confirmed Lua APIs
[verify] installer dry-run
[install] dry_run=1 dest=/tmp/opencode/dms-visual-agent-config/dms-visual-agent/snippets
[dry-run] mkdir -p /tmp/opencode/dms-visual-agent-config/dms-visual-agent/snippets
[dry-run] install -m 0644 examples/binds-user.example.lua /tmp/opencode/dms-visual-agent-config/dms-visual-agent/snippets/binds-user.lua
[dry-run] mkdir -p /tmp/opencode/dms-visual-agent-config/dms-visual-agent/snippets
[dry-run] install -m 0644 examples/hyprland-windowrule.example.lua /tmp/opencode/dms-visual-agent-config/dms-visual-agent/snippets/hyprland-windowrule.lua
[install] review the staged snippets before adding them to your Hyprland config
[verify] p04 OK

$ bash /tmp/opencode/p04-verify.sh   (ventana kitty temporal creada con workspace rule)
initial_workspace=1
--- clients_json
{"address":"0x55a9beb7d520","class":"kitty","title":"dms-visual-agent-p04","workspace":{"address":"special:gemini","type":"special","name":"special:gemini"}}
--- cli_verify
{"ok": true, "special_workspace": "special:gemini", "class_pattern": "^kitty$", "title_pattern": "^dms-visual-agent-p04$", "special_matches": [{"address": "0x55a9beb7d520", "class": "kitty", "title": "dms-visual-agent-p04", "workspace_id": null, "workspace_name": "special:gemini"}], "normal_matches": []}
--- toggle_on
{"dry_run": false, "command": "hyprctl dispatch 'hl.dsp.workspace.toggle_special(\"gemini\")'", "stdout": "ok"}
{"id":1,"name":"1","type":"normal"}
--- toggle_off
{"dry_run": false, "command": "hyprctl dispatch 'hl.dsp.workspace.toggle_special(\"gemini\")'", "stdout": "ok"}
{"id":1,"name":"1","type":"normal"}
cleanup_done

$ hyprctl workspaces -j | jq -c '.[] | {id,name,windows}'   (toggle sobre workspace vacío)
--- before
{"id":1,"name":"1","windows":3}
{"id":2,"name":"2","windows":1}
--- toggle_1
{"dry_run": false, "command": "hyprctl dispatch 'hl.dsp.workspace.toggle_special(\"gemini\")'", "stdout": "ok"}
--- after_toggle_1
{"id":1,"name":"1","windows":3}
{"id":2,"name":"2","windows":1}
{"id":null,"name":"special:gemini","windows":0}
--- toggle_2
{"dry_run": false, "command": "hyprctl dispatch 'hl.dsp.workspace.toggle_special(\"gemini\")'", "stdout": "ok"}
--- after_toggle_2
{"id":1,"name":"1","windows":3}
{"id":2,"name":"2","windows":1}

$ .venv/bin/pytest tests
......................................................................   [100%]
70 passed in 0.04s
```

## Revisión
- Revisión (rol planificador, misma sesión, pasos separados): el diff se limita a workspace/CLI/tests/snippets/scripts/docs; no hay secretos, tokens, rutas personales ni perfiles de navegador en el repo.
- Se detectó y corrigió el uso de la sintaxis clásica de `hyprctl dispatch`, que falla en Hyprland 0.57.2; ahora se usan dispatchers Lua confirmados.
- Se detectó que una ventana de usuario quedó temporalmente en `special:gemini` durante una prueba de `move`; se restauró a su workspace original (1) y se verificó el estado final de `hyprctl clients -j`.
- No se encontró conflicto de la bind `SUPER + CTRL + 0` en `hyprctl binds -j`.
- Sin observaciones bloqueantes.

## Actualización posterior (2026-12-23)
- Durante la validación real de P07 se confirmó que DMS puede regenerar `binds-user.lua` y `windowrules.lua` al actualizarse. La ubicación estable verificada por el usuario es un archivo propio `~/.config/hypr/dms/asistente.lua`, cargado con `require("dms.asistente")` desde `~/.config/hypr/hyprland.lua`.
- Los snippets separados `examples/binds-user.example.lua` y `examples/hyprland-windowrule.example.lua` se unificaron en `examples/asistente.example.lua`; `scripts/install-workspace-snippets.sh --dry-run` ahora prepara `asistente.lua` y `scripts/verify.sh p04` valida ese archivo.
- Contenido validado por el usuario en Hyprland: bind `SUPER + CTRL + 0` con `hl.dsp.workspace.toggle_special("gemini")` y `hl.window_rule` para `^dms-visual-agent-gemini$` en `special:gemini silent`.

## Riesgos y siguiente paso
- Riesgo: la regla depende de una clase dedicada que aún debe confirmarse en P05 al lanzar Brave; si el flag no existe, actualizar el matcher.
- Riesgo: no se simuló la pulsación real de teclas; el toggle se validó a nivel dispatcher. Si el usuario quiere, puede pulsar `SUPER + CTRL + 0` manualmente tras instalar el snippet.
- Siguiente paso: actualizar `PROGRESS.md` a ✅, esperar confirmación del usuario para crear el tag `phase-p04-ok` y el merge `--no-ff` en `develop`; luego abrir P05 y decidir backend A (CDP) vs B (API oficial).

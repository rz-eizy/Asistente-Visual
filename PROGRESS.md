# Progress

Estado de fases del proyecto `dms-visual-agent`.

Leyenda de estado: ⬜ pendiente · 🟨 en curso · ✅ verificado · ❌ bloqueado

| ID | Fase | Rama | Doc | Estado | Verificación (debe pasar) | Evidencia | Commit/Tag |
| :-- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| P00 | Bootstrap del repo | `feat/p00-bootstrap` | `docs/phases/P00-bootstrap.md` | ✅ | `git status` limpio; `ruff check .`; `python -c "import dms_visual_agent"`; `scripts/verify.sh p00` | Ver `docs/phases/P00-bootstrap.md` (ruff/import/verify OK, árbol limpio) | `docs(p00): mark phase verified` / `phase-p00-ok` |
| P01 | Configuración | `feat/p01-config` | `docs/phases/P01-config.md` | ✅ | `pytest tests/test_config.py`; config inválido produce error legible; `examples/config.example.json` valida contra el esquema | Ver `docs/phases/P01-config.md` (pytest 9 passed + error legible + ejemplo válido) | `docs(p01): mark phase verified` / `phase-p01-ok` |
| P02 | Máquina de estados | `feat/p02-state-machine` | `docs/phases/P02-state-machine.md` | ✅ | `pytest tests/test_state.py` cubre todas las transiciones válidas e inválidas; escritura atómica de `state.json` en `$XDG_RUNTIME_DIR` | Ver `docs/phases/P02-state-machine.md` (34 passed + atomic_write_ok en XDG runtime) | `docs(p02): mark phase verified` / `phase-p02-ok` |
| P03 | Captura de pantalla | `feat/p03-capture` | `docs/phases/P03-capture.md` | ✅ | `dms-visual-agent capture --dry-run` imprime los comandos; captura real genera PNG > 0 bytes; `wl-paste --type image/png \| file -` indica PNG; cancelar `slurp` vuelve a `idle` sin error | Ver `docs/phases/P03-capture.md` (dry-run, PNG real + clipboard, cancelación slurp real -> idle) | `docs(p03): mark phase verified` / `phase-p03-ok` |
| P04 | Special workspace (opcional si se usa backend B) | `feat/p04-workspace` | `docs/phases/P04-workspace.md` | ✅ | `hyprctl clients -j \| jq` muestra la ventana en `special:gemini`; el bind `SUPER + CTRL + 0` alterna el workspace; ninguna ventana aparece en 1–9 | `docs/phases/P04-workspace.md` → *Evidencia* (verify p04 OK; ventana temporal en `special:gemini`, `normal_matches: []`; toggle dispatcher crea/elimina `special:gemini`) | |
| P05 | Backend Gemini (CDP o API) | `feat/p05-backend` | `docs/phases/P05-backend.md` | ✅ | Test con backend simulado (mock) en CI; prueba manual: imagen de ejemplo devuelve respuesta; timeout configurable; puerto CDP solo en `127.0.0.1` (`ss -ltnp`, no aplica a backend B) | `docs/phases/P05-backend.md` → *Evidencia* (verify p05 OK; 12 tests mock; timeout=7; dry-run sin clave; prueba real devolvió `A` con `gemini-3.5-flash-lite`) | | |
| P06 | Normalización de respuesta y notificaciones | `feat/p06-response` | `docs/phases/P06-response.md` | ⬜ | `pytest tests/test_response.py`: `A`, `1,2`, `A, B, C` se muestran; texto largo produce alerta + `notify-send` con texto completo | | |
| P07 | Widget DMS (píldora QML) | `feat/p07-dms-widget` | `docs/phases/P07-dms-widget.md` | ⬜ | La píldora aparece en la barra; los 4 estados se ven; clic en `response` vuelve a `idle`; sin errores en el log de Quickshell | | |
| P08 | Robustez y errores | `feat/p08-hardening` | `docs/phases/P08-hardening.md` | ⬜ | Prueba de fallo: sin Brave, sin red, sin sesión de Gemini, `grim` ausente; el widget pasa a `error` con mensaje y se recupera; `ruff` y `pytest` en verde | | |
| P09 | Documentación pública y release | `docs/readme-public` | `docs/phases/P09-release.md` | ⬜ | Lista de §7 completa; `gitleaks detect` sin hallazgos; instalación desde cero en un entorno limpio con `scripts/install.sh --dry-run` y real | | |

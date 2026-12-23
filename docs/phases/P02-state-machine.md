# P02 — Máquina de estados

- **Rama:** `feat/p02-state-machine`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-15 / 2026-12-15
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Misma sesión (roles separados por paso); ver `docs/MODELS.md`.

## Objetivo
Implementar la máquina de estados del agente (`idle/active/processing/response/error`) con validación de transiciones, estado JSON compartido y escritura atómica en `$XDG_RUNTIME_DIR`.

## Plan
1. Definir estados permitidos y tabla explícita de transiciones válidas (incluyendo `error`).
2. Implementar modelo de estado (schema §5.2) y validación.
3. Implementar `load_state`/`save_state_atomic` usando `$XDG_RUNTIME_DIR/dms-visual-agent/state.json`.
4. Rechazar y registrar transiciones inválidas (`TransitionError` + logging).
5. Crear `tests/test_state.py` cubriendo todas las transiciones válidas e inválidas y escritura atómica.
6. Actualizar `scripts/verify.sh` para `p02` y ejecutar verificaciones.

## Cambios realizados
- `src/dms_visual_agent/state.py` (máquina de estados, validación, carga/guardado atómico, ruta XDG runtime)
- `tests/test_state.py` (transiciones válidas/invalidas, logging de transición inválida, atomic write/cleanup, XDG runtime path)
- `scripts/verify.sh` (agrega fase `p02` con prueba de escritura atómica en `$XDG_RUNTIME_DIR`)
- `docs/phases/P02-state-machine.md`
- `PROGRESS.md`

## Decisiones y alternativas descartadas
- Se incluyó `error` como estado explícito (además de los 4 del diagrama) con transiciones mínimas: `active/processing -> error` y `error -> idle`.
- Se permitió `active -> idle` para cubrir cancelación de captura (p. ej. `slurp` cancelado) sin dejar estado colgado.
- `TransitionError` se registra con `logging.warning` (`invalid_state_transition ...`) y luego se lanza excepción.
- Escritura atómica: archivo temporal en el mismo directorio + `fsync` + `os.replace`; limpieza de temporales en fallo.
- `load_state` devuelve estado `idle` por defecto si el archivo no existe (facilita primer arranque).

## Supuestos no verificados
- La observación de cambios por `FileView`/`inotify` en Quickshell se confirmará en P07; por ahora solo se define el contrato de archivo/estado.
- No se implementa lock de instancia todavía (queda para fases CLI posteriores, según §5.3).

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `pytest tests/test_state.py` | Pasa y cubre transiciones válidas/invalidas | `34 passed` | ✅ |
| Escritura atómica en `$XDG_RUNTIME_DIR` | JSON escrito en ruta XDG y sin temporales | `atomic_write_ok:/tmp/.../dms-visual-agent/state.json` | ✅ |
| `./scripts/verify.sh p02` | Termina OK | `[verify] p02 OK` | ✅ |

## Evidencia
```text
$ .venv/bin/pytest tests/test_state.py -q
..................................                                       [100%]
34 passed in 0.03s

$ ./scripts/verify.sh p02
[verify] phase=p02
[verify] git status --short
 M scripts/verify.sh
 M src/dms_visual_agent/state.py
?? docs/phases/P02-state-machine.md
?? tests/test_state.py
[verify] ruff check .
All checks passed!
[verify] pytest tests/test_state.py
..................................                                       [100%]
34 passed in 0.03s
[verify] atomic write in XDG runtime dir
atomic_write_ok:/tmp/tmp9ih4j6dt/dms-visual-agent/state.json
[verify] p02 OK
```

## Revisión
- Revisión (rol planificador, misma sesión): se validó cobertura de transiciones válidas e inválidas y atomicidad por test/script.
- Sin secretos/rutas personales en cambios.
- Sin observaciones bloqueantes.

## Riesgos y siguiente paso
- Riesgo: la política de `active -> idle` asume cancelación explícita; se confirmará al integrar captura en P03.
- Siguiente paso: esperar confirmación para tag/merge de P02 en `develop`; luego abrir P03.

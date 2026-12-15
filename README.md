# dms-visual-agent

Asistente visual silencioso para **DankMaterialShell (DMS)** sobre **Hyprland**.

Este repositorio está en construcción por fases (ver `PROGRESS.md`).  
La fase actual (P00) solo prepara la base del proyecto: estructura, empaquetado Python, documentación inicial y scripts de verificación.

## Estado

- Fase activa: `P00` (bootstrap)
- Documento maestro: `OPENCODE_PROMPT.md`
- Seguimiento: `PROGRESS.md`

## Desarrollo (P00)

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check .
python -c "import dms_visual_agent"
./scripts/verify.sh p00
```

## Seguridad

No se deben commitear secretos, perfiles de navegador, capturas ni rutas personales. Ver `SECURITY.md`.

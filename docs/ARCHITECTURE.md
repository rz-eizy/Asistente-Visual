# Arquitectura de `dms-visual-agent`

## 1. Visión general

`dms-visual-agent` es un asistente visual ligero para **DankMaterialShell (DMS)** sobre **Hyprland**.
Su objetivo es capturar una región de pantalla (o pantalla completa), enviarla junto a un *prompt* configurable a Gemini y mostrar el resultado directamente en una píldora de la barra superior sin consumir CPU en reposo (`≈ 0 %`).

Los componentes están desacoplados en tres capas:

1. **Interfaz en barra (`dms-widget/`)**: plugin QML (`PluginComponent`) para DMS/Quickshell que observa el archivo de estado compartido mediante `FileView` y ejecuta el CLI solo al hacer clic.
2. **Controlador y pipeline (`src/dms_visual_agent/`)**: CLI (`dms-visual-agent`) con bloqueo de instancia única, máquina de estados atómica, captura Wayland (`slurp`/`grim`/`wl-copy`), backend multimodal (`Backend` protocol) y normalización/notificación.
3. **Integración opcional de escritorio (`examples/`, `scripts/`)**: reglas e instalador de snippets para Hyprland (`special:gemini`) fuera de los archivos autogenerados por DMS.

---

## 2. Máquina de estados

Fuente de verdad implementada en `src/dms_visual_agent/state.py` (`VALID_TRANSITIONS`):

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> active : toggle (clic / atajo)
    active --> idle : cancelación slurp o reset
    active --> processing : captura PNG lista
    active --> error : fallo de captura o herramienta ausente
    processing --> response : respuesta normalizada
    processing --> error : fallo de red / API / config
    response --> idle : clic / reset / toggle
    error --> idle : clic / reset / toggle
```

Representación en la píldora (`dms-widget/VisualAgentWidget.qml`):

| Estado | Icono DMS | Texto en píldora | Acción al hacer clic |
| :--- | :--- | :--- | :--- |
| `idle` | `visibility_off` | *(vacío)* | `dms-visual-agent toggle` |
| `active` | `visibility` | `ON` | `dms-visual-agent reset` |
| `processing` | `hourglass_top` (spinner) | `...` | Ignorado |
| `response` (`alert=false`) | `check_circle` | Respuesta (`≤ max_badge_chars`) | `dms-visual-agent reset` |
| `response` (`alert=true`) | `priority_high` | `!` | `dms-visual-agent reset` |
| `error` | `error` | `ERR` | `dms-visual-agent reset` |

---

## 3. Flujo de datos

```mermaid
flowchart LR
    Widget["VisualAgentWidget.qml (DMS)"] -- "clic (toggle / reset)" --> CLI["dms-visual-agent CLI"]
    CLI -- "flock (toggle.lock)" --> Lock["$XDG_RUNTIME_DIR/dms-visual-agent/toggle.lock"]
    CLI -- "slurp + grim + wl-copy" --> Capture["$XDG_RUNTIME_DIR/dms-visual-agent/capture.png"]
    Capture --> Pipeline["pipeline.process_capture()"]
    Pipeline -- "HTTPS POST (x-goog-api-key)" --> Gemini["GeminiApiBackend (v1beta)"]
    Gemini -- "texto" --> Response["response.build_response_payload()"]
    Response -- "escritura atómica" --> State["$XDG_RUNTIME_DIR/dms-visual-agent/state.json"]
    Response -- "si len > max_badge_chars" --> Notify["notify-send"]
    State -- "FileView + reload 500 ms" --> Widget
```

### Detalles operativos clave

- **Persistencia atómica**: `save_state_atomic()` escribe un archivo temporal en el mismo directorio (`$XDG_RUNTIME_DIR/dms-visual-agent/`), ejecuta `flush()` + `os.fsync()` y reemplaza `state.json` con `os.replace()`.
- **Bloqueo de instancia única**: `toggle` adquiere un `fcntl.flock(..., LOCK_EX | LOCK_NB)` sobre `toggle.lock` para evitar múltiples `slurp` concurrentes. `reset` no espera por este bloqueo para permitir la recuperación inmediata desde el widget o teclado.
- **Compatibilidad con `slurp` bajo Quickshell**: `capture.py` invoca `slurp` y `grim` con `stdin=subprocess.DEVNULL` para que `slurp` no quede bloqueado leyendo rectángulos desde el pipe heredado de Quickshell.
- **Privacidad y logs**: los registros y salidas `--dry-run` solo reportan longitudes, códigos de estado y rutas relativas; nunca imprimen claves API, contenido de capturas ni respuestas completas.

---

## 4. Backends (`src/dms_visual_agent/backends/`)

| Backend | Estado | Transporte | Notas |
| :--- | :--- | :--- | :--- |
| `gemini_api` (activo por defecto) | Implementado | `urllib.request` HTTPS a `generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` | Lee la clave desde la variable de entorno indicada en `gemini_api.api_key_env` (o fallback `$XDG_CONFIG_HOME/dms-visual-agent/.env`). |
| `cdp_brave` (alternativa documentada) | Placeholder (`BackendError`) | Previsto en `127.0.0.1` sobre perfil dedicado | Dejado sin implementar en P05 al seleccionar la API oficial por robustez y menor consumo. |

---

## 5. Recuperación de fallos

- **Herramienta ausente (`slurp`, `grim`, `wl-copy`)**: `capture.py` distingue un binario inexistente (`CaptureError` → estado `error`) de la cancelación del usuario en `slurp` (código de salida ≠ 0 → vuelta limpia a `idle`).
- **Fallo de red, timeout o credencial faltante**: `pipeline.py` captura `BackendError`/`ConfigError`/`OSError`, guarda estado `error` con un mensaje legible y propaga código de salida `1`.
- **Fallo de notificación en respuestas largas**: si `state.json` ya guardó `response` con `alert=true`, un error en `notify-send` se registra como advertencia sin perder el estado ni el indicador `!`.
- **Archivo `state.json` corrupto**: `dms-visual-agent reset` regenera el estado `idle` y limpia la captura temporal.
- **Diagnóstico**: `dms-visual-agent doctor` devuelve un informe JSON validando configuración, herramientas requeridas/opcionales y presencia de la variable de API sin exponer su valor.

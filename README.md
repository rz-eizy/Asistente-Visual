# dms-visual-agent

Asistente visual silencioso en forma de píldora para **DankMaterialShell (DMS)** sobre **Hyprland**.

Captura una región de pantalla (o pantalla completa) en Wayland, la envía junto con un *prompt* configurable a **Google Gemini** mediante su API oficial y muestra respuestas cortas directamente en la píldora de la barra superior (o una alerta `!` + notificación de escritorio con el texto completo si excede el ancho configurado).

---

## Estados de la píldora (DMS)

```text
idle (ojo cerrado) ──[clic / atajo]──▶ active (ON, captura slurp/grim)
        ▲                                     │
        │                              [captura PNG lista]
  [clic / reset]                              ▼
        │                             processing (spinner ...)
        │                                     │
        └───────── response (texto o !) ◀─────┘
                   o error (ERR)
```

| Estado | Icono | Texto | Comportamiento al hacer clic |
| :--- | :--- | :--- | :--- |
| `idle` | `visibility_off` | *(vacío)* | Inicia captura (`dms-visual-agent toggle`) |
| `active` | `visibility` | `ON` | Cancela / vuelve a reposo (`dms-visual-agent reset`) |
| `processing` | `hourglass_top` (girando) | `...` | Ignorado para evitar duplicados |
| `response` (corta) | `check_circle` | `A`, `1,2`, `A, B, C` (`≤ max_badge_chars`) | Vuelve a `idle` y limpia captura temporal |
| `response` (larga) | `priority_high` | `!` + `notify-send` | Vuelve a `idle` y limpia captura temporal |
| `error` | `error` | `ERR` | Vuelve a `idle` (`reset`) |

---

## Requisitos

### Sistema y entorno Wayland
- **Compositor**: Hyprland (probado en `0.57.2` con API Lua `hl.*`)
- **Barra / Shell**: DankMaterialShell (DMS `2.2.1+`) sobre Quickshell
- **Python**: `>= 3.11`
- **Binarios requeridos**:
  - `grim` (captura Wayland)
  - `slurp` (selección interactiva de región; requerido si `capture_mode = "region"`)
  - `wl-copy` (`wl-clipboard`, copia PNG al portapapeles)
  - `notify-send` (`libnotify`, notificaciones para respuestas largas)
- **Binarios opcionales**:
  - `dms` (gestión/recarga de plugins de DMS)
  - `hyprctl` y `jq` (solo si se utiliza el *special workspace* de Hyprland)
  - `brave` (solo si en el futuro se implementa o habilita `cdp_brave`)

---

## Instalación

### 1. Instalación rápida (idempotente)

Primero inspecciona las acciones sin modificar archivos:

```bash
./scripts/install.sh --dry-run
```

Después ejecuta la instalación:

```bash
./scripts/install.sh
```

Esto realiza de forma idempotente:
1. Instala el paquete Python `dms-visual-agent` (`pip install --no-build-isolation -e .` por defecto, o usa `--skip-pip` si prefieres `pipx` / tu propio `venv`).
2. Crea `$XDG_CONFIG_HOME/dms-visual-agent/config.json` desde [examples/config.example.json](examples/config.example.json) **solo si aún no existe** (no sobrescribe configuraciones previas).
3. Copia el widget QML de [dms-widget/](dms-widget/) a `$XDG_CONFIG_HOME/dms/plugins/dmsVisualAgent/`.

> **Nota sobre `pip` en sistemas Arch/CachyOS (PEP 668):** si `python3 -m pip` indica *externally-managed-environment*, puedes instalar el CLI con `pipx install -e .` o dentro de un entorno virtual y ejecutar `./scripts/install.sh --skip-pip` para copiar únicamente la configuración y el widget.

### 2. Configurar la clave de API de Gemini

La clave **nunca** se guarda en `config.json`. Exporte `GEMINI_API_KEY` en su sesión o guárdela en `$XDG_CONFIG_HOME/dms-visual-agent/.env` con permisos restringidos:

```bash
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/dms-visual-agent"
chmod 700 "${XDG_CONFIG_HOME:-$HOME/.config}/dms-visual-agent"
printf 'GEMINI_API_KEY=tu_clave_aqui\n' > "${XDG_CONFIG_HOME:-$HOME/.config}/dms-visual-agent/.env"
chmod 600 "${XDG_CONFIG_HOME:-$HOME/.config}/dms-visual-agent/.env"
```

### 3. Activar el plugin en DankMaterialShell

Recarga y habilita el plugin `dmsVisualAgent` desde DMS o mediante CLI:

```bash
dms ipc call plugins reload dmsVisualAgent
dms ipc call plugins list
```

Asegúrate de que `dms-visual-agent` está en el `PATH` de tu sesión de usuario (por ejemplo `~/.local/bin/dms-visual-agent`).

### 4. Verificar el entorno (`doctor`)

```bash
dms-visual-agent doctor
```

Devuelve un JSON estructurado indicando si la configuración, las herramientas requeridas y la variable `GEMINI_API_KEY` están disponibles (sin imprimir el valor de la clave).

---

## Uso

### Desde la barra de DMS
1. Haz clic en la píldora en estado reposo (icono de ojo cerrado).
2. Selecciona una región con `slurp` (pulsa `Esc` para cancelar y volver a `idle`).
3. Mientras se consulta a Gemini, la píldora muestra el spinner (`...`).
4. Cuando llega la respuesta:
   - Si tiene `<= max_badge_chars` caracteres, aparece directamente en la píldora.
   - Si es más larga, la píldora muestra `!` y se envía una notificación de escritorio con el texto completo.
5. Haz clic de nuevo sobre la píldora (en `response` o `error`) para limpiar la captura temporal y volver a `idle`.

### Desde CLI / atajos de teclado

| Comando | Descripción |
| :--- | :--- |
| `dms-visual-agent toggle [--config PATH]` | Si está en `idle`, captura y consulta al backend; si está en `response`/`error`, resetea a `idle`; si hay otra instancia o está en `processing`, se ignora |
| `dms-visual-agent reset [--config PATH]` | Vuelve a `idle` (incluso recuperando un `state.json` corrupto) y elimina la captura temporal |
| `dms-visual-agent capture [--dry-run] [--config PATH]` | Ejecuta solo la captura de pantalla y copia al portapapeles |
| `dms-visual-agent ask --image PATH [--prompt TEXT] [--timeout N] [--dry-run] [--config PATH]` | Envía una imagen de prueba al backend configurado |
| `dms-visual-agent respond (--text TEXT \| --text-file PATH) [--dry-run] [--no-notify] [--write-state] [--config PATH]` | Normaliza una respuesta y prueba notificaciones/estado |
| `dms-visual-agent workspace [--dry-run] [--toggle] [--verify] [--config PATH]` | Inspecciona o alterna el *special workspace* opcional de Hyprland |
| `dms-visual-agent status` | Imprime el JSON actual de `$XDG_RUNTIME_DIR/dms-visual-agent/state.json` |
| `dms-visual-agent doctor [--config PATH]` | Verifica configuración, binarios del sistema y variable de entorno de API |

---

## Configuración (`$XDG_CONFIG_HOME/dms-visual-agent/config.json`)

Referencia completa en [examples/config.example.json](examples/config.example.json):

```json
{
  "prompt": "Analiza la imagen y responde únicamente con la letra o número de la opción correcta, separados por coma si hay más de una.",
  "max_badge_chars": 7,
  "capture_mode": "region",
  "backend": "gemini_api",
  "special_workspace": "gemini",
  "timeout_seconds": 60,
  "cdp": {
    "host": "127.0.0.1",
    "port": 9222,
    "profile_dir": "~/.config/dms-visual-agent/brave-profile",
    "url": "https://gemini.google.com/app"
  },
  "gemini_api": {
    "api_key_env": "GEMINI_API_KEY",
    "model": "gemini-3.5-flash-lite"
  }
}
```

- `capture_mode`: `"region"` (usa `slurp` + `grim`) o `"fullscreen"` (solo `grim`).
- `backend`: `"gemini_api"` (activo y recomendado) o `"cdp_brave"` (actualmente no implementado; documentado como alternativa).
- `max_badge_chars`: longitud máxima para renderizar texto dentro de la píldora antes de pasar a modo alerta + notificación.
- `gemini_api.api_key_env`: nombre de la variable de entorno con tu clave (nunca el secreto literal).
- `gemini_api.model`: identificador del modelo Gemini (por defecto `gemini-3.5-flash-lite`).

---

## Integración opcional con Hyprland (`special:gemini`)

Si deseas mantener una ventana auxiliar en el *special workspace* `special:gemini` sin modificar los archivos autogenerados por DMS (`binds.lua`, `binds-user.lua`, `windowrules.lua`, `colors.lua`):

```bash
./scripts/install-workspace-snippets.sh --dry-run
./scripts/install-workspace-snippets.sh --write
```

Después revisa el snippet generado en `$XDG_CONFIG_HOME/dms-visual-agent/snippets/asistente.lua`, cópialo a `$XDG_CONFIG_HOME/hypr/dms/asistente.lua` y añade `require("dms.asistente")` en `$XDG_CONFIG_HOME/hypr/hyprland.lua`.

---

## Solución de problemas

- **La píldora muestra `ERR` o `dms-visual-agent: required command not found: ...`**: ejecuta `dms-visual-agent doctor` para identificar qué binario o credencial falta y asegúrate de que `dms-visual-agent` está en `PATH`.
- **La píldora se queda bloqueada o quieres reiniciar manualmente**: ejecuta `dms-visual-agent reset` o haz clic sobre la píldora en estado `ON`/`ERR`.
- **Error de red, timeout o modelo saturado**: revisa `timeout_seconds` o prueba otro modelo en `gemini_api.model` con `dms-visual-agent ask --image <png> --dry-run`.
- **El plugin no aparece o no actualiza en DMS**: ejecuta `dms ipc call plugins reload dmsVisualAgent` y revisa el log de `dms.service` (`journalctl --user -u dms.service -n 50`).
- **Para detalles internos**: consulta [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) y [CHANGELOG.md](CHANGELOG.md).

---

## Desarrollo y pruebas

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check .
pytest
./scripts/verify.sh p09
```

---

## Avisos legales y de uso responsable

- **Backend recomendado frente a automatización web**: este proyecto utiliza por defecto la **API oficial de Google Gemini** (`gemini_api`). La automatización sobre la interfaz web de Gemini (`cdp_brave`, no implementada) puede infringir los términos del servicio de Google; si decides implementar o usar automatización web, lo haces bajo tu exclusiva responsabilidad.
- **Uso responsable**: `dms-visual-agent` es una herramienta de productividad personal y accesibilidad visual. **No debe utilizarse para eludir evaluaciones académicas, exámenes, controles de integridad ni normas de ningún servicio o plataforma.**

---

## Seguridad y licencia

- Política de seguridad: [SECURITY.md](SECURITY.md)
- Licencia: MIT (consulta [LICENSE](LICENSE))

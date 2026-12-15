# OPENCODE_PROMPT.md — Proyecto `dms-visual-agent`

> Prompt maestro para **opencode**. Colócalo en la raíz del repositorio y cópialo también como `AGENTS.md`
> (opencode lo carga automáticamente como contexto del proyecto).
> Modelos de trabajo: **Big Pickle** y **DeepSeek**.
> Idioma de trabajo: **español** (código, identificadores y commits en **inglés**).

---

## 0. Cómo debes comportarte (reglas globales)

1. Eres un agente de ingeniería de software. Trabajas **por fases**, **una fase a la vez**, en **una rama por fase**.
2. **Nunca avances de fase** si la verificación de la fase actual no pasó. Una fase solo está ✅ cuando los comandos de la columna *Verificación* de `PROGRESS.md` se ejecutaron y su salida quedó registrada en el doc de la fase.
3. **No inventes APIs.** Antes de escribir código que dependa de DankMaterialShell, Quickshell, Hyprland (API Lua `hl.*`) o del protocolo CDP de Chromium, **lee la documentación local o instalada** (`dms --help`, `hyprctl`, `man`, archivos en `~/.config/DankMaterialShell/`, `/usr/share/`). Si algo no se puede confirmar, escríbelo en el doc de la fase como **Supuesto no verificado** y pregunta.
4. **Prohibido modificar** los archivos autogenerados por DMS: `~/.config/hypr/dms/binds.lua`, `~/.config/hypr/dms/windowrules.lua`, `~/.config/hypr/dms/colors.lua`. Toda personalización va en `binds-user.lua` y `hyprland.lua`.
5. **No toques archivos fuera del repositorio** sin mostrar antes el diff exacto y esperar confirmación. Para configuraciones del sistema del usuario, genera **snippets** en `examples/` y un script de instalación idempotente con `--dry-run`.
6. El repositorio **será público**: ningún secreto, token, cookie, ruta personal (`/home/<usuario>`), perfil de Brave ni sesión de Google puede entrar al historial de git. Usa rutas XDG (`$XDG_CONFIG_HOME`, `$XDG_RUNTIME_DIR`, `$XDG_STATE_HOME`).
7. Entrega código **completo**, sin `...`, sin `# TODO` ni lógica omitida. Si no cabe en una respuesta, divídelo por archivo, pero cada archivo debe quedar entero y funcional.
8. Al terminar cada turno, informa: qué hiciste, qué verificaste (con salida real), qué falta y qué decisión necesitas del usuario.

---

## 1. Reparto de roles entre modelos

| Rol | Modelo sugerido | Responsabilidad |
| :--- | :--- | :--- |
| **Planificador / revisor** | DeepSeek (variante de razonamiento si está disponible) | Diseñar la fase, definir criterios de verificación, revisar el diff antes del commit, detectar violaciones de las reglas de §0. |
| **Implementador** | Big Pickle | Escribir código, tests, scripts y documentación de la fase según el plan aprobado. |

Protocolo por fase:

1. El **planificador** escribe el plan en `docs/phases/PXX-<slug>.md` (sección *Plan*).
2. El **implementador** ejecuta el plan, rama `feat/pXX-<slug>`.
3. El **planificador** revisa (`git diff develop...HEAD`) y marca observaciones en la sección *Revisión*.
4. Solo si no hay observaciones bloqueantes se actualiza `PROGRESS.md` a ✅.

Los identificadores exactos de modelo dependen de tu instalación: ejecuta `opencode models` y anótalos en `docs/MODELS.md` (modelo planificador, modelo implementador, fecha).
Si solo hay un modelo disponible en la sesión, haz ambos roles **en pasos separados** y deja explícito en el doc cuál rol estás ejecutando.

---

## 2. Contexto del proyecto

### 2.1 Entorno objetivo

- SO: CachyOS (x86_64), kernel Linux 7.x
- Compositor: Hyprland 0.57.2, configurado con la API Lua `hl.*` en `~/.config/hypr/hyprland.lua`
- Shell/barra: DankMaterialShell (DMS) sobre Quickshell (`~/.config/DankMaterialShell/`)
- Shell de usuario: Fish
- Utilidades verificadas: `grim`, `slurp`, `wl-copy`, `dms`, `jq`
- Socket IPC de Hyprland: `$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket.sock`
- Recursos: 16 hilos, ~15 GiB RAM (el programa debe ser liviano: reposo ≈ 0 % CPU)

### 2.2 Qué se construye

Un **asistente visual silencioso** en forma de píldora en la barra superior de DMS que:

1. Captura una región de pantalla (`slurp` + `grim`) y la copia al portapapeles (`wl-copy --type image/png`).
2. La envía, junto a un prompt configurable, a una sesión de Google Gemini abierta en Brave dentro de un **special workspace** de Hyprland (`special:gemini`), sin invadir los workspaces 1–9.
3. Lee la respuesta y la muestra en la píldora (texto ≤ `max_badge_chars`) o, si es larga, muestra un icono de alerta y emite una notificación con el texto completo.

### 2.3 Máquina de estados (fuente de verdad)

```text
INACTIVO (ojo cerrado) --clic/atajo--> ACTIVO (ojo abierto)
ACTIVO --captura lista--> PROCESANDO (spinner)
PROCESANDO --respuesta recibida--> RESPUESTA (texto corto o alerta)
RESPUESTA --clic--> INACTIVO (limpia captura temporal)
```

Estados permitidos: `idle`, `active`, `processing`, `response`, y `error` (adicional, ver §5). Cualquier transición no listada debe rechazarse y registrarse en el log.

### 2.4 Decisión pendiente de backend (resolver en la fase P05)

| Opción | Descripción | Ventajas | Riesgos |
| :--- | :--- | :--- | :--- |
| **A. Brave + CDP** (por defecto, según la especificación) | Perfil dedicado de Brave con `--remote-debugging-port` ligado a `127.0.0.1`; se inyecta el prompt/imagen y se lee la respuesta del DOM. | Usa la sesión web existente. | Frágil ante cambios del DOM de Gemini; respeta los términos del servicio de Google bajo responsabilidad del usuario. |
| **B. API oficial de Gemini** | Petición HTTPS multimodal directa con una API key del usuario (variable de entorno, nunca en el repo). | Sin navegador oculto, sin special workspace, mucho más robusto y liviano. | Requiere API key y sus límites de cuota. |

Implementa una interfaz `Backend` (`send(image_path, prompt) -> str`) para que A y B sean intercambiables por `config.json`. Si el usuario prefiere B, la fase P04 (special workspace) pasa a **opcional**.

---

## 3. Convenciones de nombres (todo el repo sigue el mismo patrón)

**Patrón de fase:** `PXX-<slug>`, con `XX` de dos dígitos y `<slug>` en minúsculas con guiones.

| Elemento | Formato | Ejemplo |
| :--- | :--- | :--- |
| Rama de fase | `feat/pXX-<slug>` | `feat/p03-capture` |
| Rama de documentación transversal | `docs/<slug>` | `docs/readme-public` |
| Rama de corrección | `fix/pXX-<slug>` | `fix/p05-cdp-timeout` |
| Doc de fase | `docs/phases/PXX-<slug>.md` | `docs/phases/P03-capture.md` |
| Commit | `<tipo>(pXX): <resumen en inglés>` | `feat(p03): add grim/slurp capture module` |
| Tag al cerrar fase | `phase-pXX-ok` | `phase-p03-ok` |
| Release | `vMAJOR.MINOR.PATCH` | `v0.1.0` |

Ramas de largo plazo: `main` (solo releases estables) y `develop` (integración). Cada rama de fase sale de `develop` y vuelve a `develop` mediante merge `--no-ff` **solo después de ✅ y con confirmación del usuario**.

Tipos de commit permitidos: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `ci`.

### 3.1 Estructura de repositorio

```text
dms-visual-agent/
├── AGENTS.md                      # copia de este archivo
├── OPENCODE_PROMPT.md             # este archivo
├── PROGRESS.md                    # tabla de progreso (fuente de verdad)
├── README.md
├── LICENSE
├── CHANGELOG.md
├── SECURITY.md
├── .gitignore
├── pyproject.toml
├── src/dms_visual_agent/
│   ├── __init__.py
│   ├── config.py
│   ├── state.py
│   ├── capture.py
│   ├── workspace.py
│   ├── notify.py
│   ├── cli.py
│   └── backends/
│       ├── __init__.py
│       ├── base.py
│       ├── cdp_brave.py
│       └── gemini_api.py
├── dms-widget/                    # plugin QML para DMS/Quickshell
├── examples/
│   ├── config.example.json
│   ├── binds-user.example.lua
│   └── hyprland-windowrule.example.lua
├── scripts/
│   ├── install.sh                 # idempotente, con --dry-run
│   └── verify.sh                  # ejecuta las verificaciones de cada fase
├── tests/
└── docs/
    ├── MODELS.md
    ├── ARCHITECTURE.md
    └── phases/
        ├── P00-bootstrap.md
        └── ... (uno por fase)
```

---

## 4. Tabla de progreso (`PROGRESS.md`)

**Crea `PROGRESS.md` en la fase P00 con exactamente esta tabla** y actualízala solo cuando una verificación pase.

Leyenda de estado: ⬜ pendiente · 🟨 en curso · ✅ verificado · ❌ bloqueado

| ID | Fase | Rama | Doc | Estado | Verificación (debe pasar) | Evidencia | Commit/Tag |
| :-- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| P00 | Bootstrap del repo | `feat/p00-bootstrap` | `docs/phases/P00-bootstrap.md` | ⬜ | `git status` limpio; `ruff check .`; `python -c "import dms_visual_agent"`; `scripts/verify.sh p00` | | |
| P01 | Configuración | `feat/p01-config` | `docs/phases/P01-config.md` | ⬜ | `pytest tests/test_config.py`; config inválido produce error legible; `examples/config.example.json` valida contra el esquema | | |
| P02 | Máquina de estados | `feat/p02-state-machine` | `docs/phases/P02-state-machine.md` | ⬜ | `pytest tests/test_state.py` cubre todas las transiciones válidas e inválidas; escritura atómica de `state.json` en `$XDG_RUNTIME_DIR` | | |
| P03 | Captura de pantalla | `feat/p03-capture` | `docs/phases/P03-capture.md` | ⬜ | `dms-visual-agent capture --dry-run` imprime los comandos; captura real genera PNG > 0 bytes; `wl-paste --type image/png \| file -` indica PNG; cancelar `slurp` vuelve a `idle` sin error | | |
| P04 | Special workspace (opcional si se usa backend B) | `feat/p04-workspace` | `docs/phases/P04-workspace.md` | ⬜ | `hyprctl clients -j \| jq` muestra la ventana en `special:gemini`; el bind `SUPER + CTRL + 0` alterna el workspace; ninguna ventana aparece en 1–9 | | |
| P05 | Backend Gemini (CDP o API) | `feat/p05-backend` | `docs/phases/P05-backend.md` | ⬜ | Test con backend simulado (mock) en CI; prueba manual: imagen de ejemplo devuelve respuesta; timeout configurable; puerto CDP solo en `127.0.0.1` (`ss -ltnp`) | | |
| P06 | Normalización de respuesta y notificaciones | `feat/p06-response` | `docs/phases/P06-response.md` | ⬜ | `pytest tests/test_response.py`: `A`, `1,2`, `A, B, C` se muestran; texto largo produce alerta + `notify-send` con texto completo | | |
| P07 | Widget DMS (píldora QML) | `feat/p07-dms-widget` | `docs/phases/P07-dms-widget.md` | ⬜ | La píldora aparece en la barra; los 4 estados se ven; clic en `response` vuelve a `idle`; sin errores en el log de Quickshell | | |
| P08 | Robustez y errores | `feat/p08-hardening` | `docs/phases/P08-hardening.md` | ⬜ | Prueba de fallo: sin Brave, sin red, sin sesión de Gemini, `grim` ausente; el widget pasa a `error` con mensaje y se recupera; `ruff` y `pytest` en verde | | |
| P09 | Documentación pública y release | `docs/readme-public` | `docs/phases/P09-release.md` | ⬜ | Lista de §7 completa; `gitleaks detect` sin hallazgos; instalación desde cero en un entorno limpio con `scripts/install.sh --dry-run` y real | | |

### 4.1 Regla de actualización

- Pasa a 🟨 al abrir la rama.
- Pasa a ✅ **solo** si pegaste en la sección *Evidencia* del doc de la fase la salida real de **cada** comando de verificación.
- Si una verificación falla dos veces, marca ❌, documenta la causa en el doc de la fase y **detente a consultar** al usuario.
- Al ✅: commit `docs(pXX): mark phase verified`, tag `phase-pXX-ok`.

---

## 5. Especificación técnica por componente

### 5.1 Configuración (`~/.config/dms-visual-agent/config.json`)

Ruta resuelta con `$XDG_CONFIG_HOME`. Valores por defecto en `examples/config.example.json`:

```json
{
  "prompt": "Analiza la imagen y responde únicamente con la letra o número de la opción correcta, separados por coma si hay más de una.",
  "max_badge_chars": 7,
  "capture_mode": "region",
  "backend": "cdp_brave",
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
    "model": "definir-en-p05-tras-consultar-la-documentacion-oficial"
  }
}
```

Reglas: `capture_mode` ∈ {`region`, `fullscreen`}; `backend` ∈ {`cdp_brave`, `gemini_api`}; la clave de API **nunca** se guarda en el JSON, solo el nombre de la variable de entorno; el campo `model` se fija en P05 leyendo la documentación oficial vigente, no de memoria.

### 5.2 Estado compartido con el widget

- Archivo: `$XDG_RUNTIME_DIR/dms-visual-agent/state.json` (tmpfs, no `/tmp` global). Escritura **atómica** (archivo temporal + `rename`).
- Esquema:

```json
{
  "state": "idle",
  "text": "",
  "alert": false,
  "updated_at": "2026-01-01T00:00:00Z",
  "error": null
}
```

- El widget **lee** este archivo (observándolo con `FileView`/`inotify` si Quickshell lo permite; en su defecto, sondeo ≤ 500 ms mientras el estado no sea `idle`) y **envía acciones** invocando el CLI: `dms-visual-agent toggle`, `dms-visual-agent reset`.

### 5.3 CLI (`dms-visual-agent`)

| Subcomando | Función |
| :--- | :--- |
| `toggle` | Si `idle` → inicia el ciclo; si `response`/`error` → `reset`. |
| `reset` | Vuelve a `idle` y borra la captura temporal. |
| `capture [--dry-run]` | Solo captura (útil para pruebas). |
| `status` | Imprime el JSON de estado. |
| `doctor` | Verifica dependencias (`grim`, `slurp`, `wl-copy`, `hyprctl`, `dms`, `jq`, `brave`) y la configuración. |

Una sola instancia a la vez (lock en `$XDG_RUNTIME_DIR`). Un `toggle` mientras está en `processing` se ignora con un mensaje en el log.

### 5.4 Lógica de respuesta

1. Normaliza: `strip`, colapsa saltos de línea y espacios múltiples.
2. Si `len(texto) <= max_badge_chars` → estado `response` con `text`.
3. Si no → `alert = true` y notificación con el texto completo (`notify-send`, y si `dms ipc` expone notificaciones en la versión instalada, usar eso tras verificarlo con `dms ipc --help`).

### 5.5 Seguridad

- CDP únicamente en `127.0.0.1`; verificar con `ss -ltnp` en la prueba de P05.
- El perfil de Brave dedicado vive **fuera del repositorio**; `.gitignore` debe bloquear `brave-profile/`, `*.png`, `state.json`, `.env`, `config.json`.
- No registrar el contenido de las capturas ni las respuestas completas en logs (solo longitudes y estados).

---

## 6. Plantilla obligatoria de cada doc de fase (`docs/phases/PXX-<slug>.md`)

```markdown
# PXX — <Título de la fase>

- **Rama:** `feat/pXX-<slug>`
- **Estado:** ⬜ | 🟨 | ✅ | ❌
- **Fecha de inicio / cierre:** AAAA-MM-DD / AAAA-MM-DD
- **Modelo planificador / implementador:** <desde docs/MODELS.md>

## Objetivo
## Plan
(Pasos numerados escritos por el planificador antes de implementar.)

## Cambios realizados
(Lista de archivos creados/modificados.)

## Decisiones y alternativas descartadas
## Supuestos no verificados
## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |

## Evidencia
(Salida real pegada de cada comando.)

## Revisión
(Observaciones del planificador sobre `git diff develop...HEAD`.)

## Riesgos y siguiente paso
```

---

## 7. Lista de verificación para publicación (fase P09)

- [ ] `README.md` con descripción, GIF/captura de la píldora, requisitos, instalación, uso, configuración y solución de problemas.
- [ ] `LICENSE` (propón MIT o Apache-2.0 y **pregunta al usuario** cuál usar).
- [ ] `SECURITY.md` (cómo reportar vulnerabilidades; advertencia sobre el puerto CDP y la sesión de Google).
- [ ] `CHANGELOG.md` en formato *Keep a Changelog*.
- [ ] `docs/ARCHITECTURE.md` con el diagrama de estados y el flujo de datos.
- [ ] Aviso legal: el uso de automatización sobre la interfaz web de Gemini puede ir contra sus términos; la opción B (API oficial) es la recomendada para uso sostenido.
- [ ] `gitleaks detect` y `git log -p | grep -i "/home/"` sin coincidencias.
- [ ] CI (GitHub Actions): `ruff`, `pytest`, `shellcheck scripts/*.sh`.
- [ ] `scripts/install.sh --dry-run` y ejecución real probados.
- [ ] Aviso de uso responsable: el proyecto no debe usarse para eludir evaluaciones académicas ni normas de ningún servicio.

---

## 8. Instrucción de arranque (lo primero que debes hacer)

1. Lee este archivo completo y `especificacion_asistente.md` si existe en el repositorio.
2. Ejecuta `opencode models` (o consulta tu configuración) y crea `docs/MODELS.md`.
3. Ejecuta `scripts/verify.sh` si existe; si no, inspecciona el entorno con `hyprctl version`, `dms --help`, `which grim slurp wl-copy jq brave` y resume los hallazgos.
4. Crea la rama `develop`, luego `feat/p00-bootstrap`, y empieza **solo** la fase P00.
5. Al terminar P00, **detente**, muestra el estado de `PROGRESS.md` y espera confirmación antes de abrir P01.

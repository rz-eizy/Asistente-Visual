# Especificación Técnica y Arquitectura: Asistente Visual en DankMaterialShell (DMS)

## 1. Especificaciones del Entorno y Sistema Base

El diseño de esta aplicación está calibrado para ejecutarse de forma nativa sobre tu estación de trabajo actual, aprovechando las capacidades IPC de Hyprland y las utilidades Wayland ya presentes en el sistema sin introducir dependencias pesadas:

* **Sistema Operativo:** CachyOS (`x86_64 GNU/Linux`)
* **Kernel:** `Linux 7.3.6-3-cachyos`
* **Procesador (CPU):** 16 hilos lógicos (`16 CPU(s)`)
* **Memoria RAM:** `15 GiB` totales (`~12 GiB` disponibles en reposo)
* **Compositor Wayland:** `Hyprland 0.57.2` (configurado mediante API Lua `hl.*` en `~/.config/hypr/hyprland.lua`)
* **Shell / Barra Superior:** `DankMaterialShell (DMS)` sobre `Quickshell` (`~/.config/DankMaterialShell/`)
* **Shell de Usuario:** `Fish`
* **Socket IPC de Hyprland:** `$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/.socket.sock`
* **Binarios Wayland y Utilidades Verificadas:**
  * `/usr/bin/grim` (captura de pantalla en Wayland)
  * `/usr/bin/slurp` (selección interactiva de región/ventana)
  * `/usr/bin/wl-copy` (gestión del portapapeles Wayland)
  * `/usr/bin/dms` (CLI e interfaz IPC de DankMaterialShell)
  * `/usr/bin/jq` (procesamiento de respuestas JSON de `hyprctl`)

---

## 2. Propósito del Programa

El objetivo del sistema es crear un **asistente visual silencioso e integrado en la barra superior de DankMaterialShell** capaz de capturar una porción de la pantalla, enviarla junto con un *prompt* configurable a una sesión de **Google Gemini** alojada en un espacio de trabajo oculto (**Special Workspace** de Hyprland) y devolver la respuesta sintetizada directamente dentro del botón de la barra superior.

Este flujo evita interrumpir la ventana activa del usuario, mantiene la ventana de consulta oculta hasta que se solicite explícitamente mediante teclado y permite consultar respuestas breves (opciones múltiples o valores puntuales) de un vistazo.

---

## 3. Diseño Visual y Máquina de Estados del Botón (Widget DMS)

El componente reside en la barra superior de DankMaterialShell con forma de píldora redondeada (coherente con la estética actual de tu barra: `rounding = 16`, paleta dinámica en `~/.config/hypr/dms/colors.lua`) y opera mediante una **máquina de 4 estados finitos**:

```text
  ┌──────────────┐   Clic / Atajo   ┌──────────────┐
  │   INACTIVO   │ ───────────────► │    ACTIVO    │
  │ (Ojo cerrado)│                  │ (Ojo abierto)│
  └──────▲───────┘                  └──────┬───────┘
         │                                 │ Captura lista
         │ Clic para                       ▼
         │ reiniciar                ┌──────────────┐
         │                          │  PROCESANDO  │
  ┌──────┴───────┐                  │   (Spinner)  │
  │  RESPUESTA   │ ◄────────────────┴──────────────┘
  │Texto / Alerta│   Respuesta recibida
  └──────────────┘
```

### Detalle de cada estado

| Estado | Representación Visual en la Píldora | Comportamiento e Interacción |
| :--- | :--- | :--- |
| **1. Inactivo** | Icono de **ojo cerrado** (reposo). | Estado inicial y de espera. No consume recursos ni mantiene capturas activas. Al hacer clic, transiciona al estado **Activo**. |
| **2. Activo** | Icono de **ojo abierto**. | Ejecuta la selección/captura de pantalla, verifica o crea el *Special Workspace* oculto, localiza o abre la sesión de Gemini en Brave y envía el *prompt* + imagen. |
| **3. Procesando** | Indicador animado de carga / espera. | Indica que la imagen y el *prompt* fueron enviados y el sistema está esperando la respuesta del modelo. |
| **4. Respuesta** | **Texto corto** (`1`, `A`, `1,2`, `A,B`, `A, B, C`) o **Icono de Alerta** (`!`). | Si la respuesta cabe en el ancho de la píldora (ej. $\le 7$ caracteres), se renderiza directamente el texto centrado. Si la respuesta excede el espacio esperado, se muestra un icono de alerta y se emite una notificación del sistema con el texto completo. **Un clic sobre el botón en este estado lo devuelve a `Inactivo`.** |

---

## 4. Arquitectura Funcional y Flujo de Ejecución Paso a Paso

### Fase A: Captura de Pantalla Desacoplada
1. Al pasar a estado **Activo**, el backend invoca `slurp` para permitir seleccionar el área de interés (o captura directa si se configura modo pantalla completa) y pasa la geometría resultante a `grim`.
2. La imagen se almacena temporalmente en memoria (`/tmp/dms_gemini_capture.png`) y se copia simultáneamente al portapapeles mediante `wl-copy --type image/png`.

### Fase B: Gestión del Espacio de Trabajo Oculto (Special Workspace)
Para que la ventana del navegador no invada los espacios de trabajo visibles (`1` al `9`) ni aparezca en el indicador normal de ventanas activas, se utiliza un **Special Workspace** dedicado en Hyprland (por ejemplo, `special:gemini`):

* **Comprobación de existencia:** Se consulta `hyprctl clients -j` filtrando por clase `brave-browser` y workspace `special:gemini`.
* **Creación silenciosa:** Si no existe una instancia en ese espacio oculto, se lanza una ventana aislada de Brave con perfil o aplicación dedicada (`brave --app=https://gemini.google.com/app`) asignada directamente mediante reglas de ventana (`silent` + `workspace special:gemini`).
* **Acceso manual mediante atajo:** En `~/.config/hypr/dms/binds-user.lua` se registra una combinación libre con el patrón solicitado (`SUPER + CTRL + [número]`, evitando `U`, `I`, `down`, `up` que ya están ocupados en `dms/binds.lua`):
  ```lua
  -- Alternar visibilidad del espacio oculto de Gemini
  hl.bind("SUPER + CTRL + 0", hl.dsp.workspace.toggle_special("gemini"))
  ```

### Fase C: Inyección de Prompt Configurable y Envío
1. **Archivo de configuración del prompt:** El usuario puede editar en cualquier momento el archivo `~/.config/dms-visual-agent/config.json` para definir el *prompt* base (por ejemplo: *"Analiza la imagen y responde únicamente con la letra o número de la opción correcta, separados por coma si hay más de una"*), el límite máximo de caracteres para la píldora (`max_badge_chars = 7`) y el modo de captura.
2. **Automatización de entrada:** Una vez enfocada la sesión de Gemini en el espacio oculto (o mediante automatización de pestaña/CDP en Brave), se pega el texto del *prompt* configurado y se adjunta la imagen desde el portapapeles (`Ctrl+V`), disparando el envío (`Return`).

### Fase D: Captura de Respuesta y Retorno al Widget
1. Mientras el modelo genera la salida, el daemon local actualiza el estado del widget a **`procesando`**.
2. Al completarse la respuesta, el backend limpia espacios y saltos de línea innecesarios:
   * **Caso A (Respuesta corta, ej. `1`, `A`, `1,2`, `A,B`):** El texto cumple con `longitud <= max_badge_chars`. El widget renderiza el texto directamente dentro de la píldora.
   * **Caso B (Respuesta extensa):** El texto supera la capacidad visual del botón. El widget cambia su contenido a un **icono de alerta** (advertencia) y envía el contenido completo al centro de notificaciones de DMS (`notify-send` / `dms ipc call notifications`).
3. **Reinicio del ciclo:** Al hacer clic nuevamente sobre la píldora en estado `Respuesta`, el estado vuelve a **`Inactivo` (ojo cerrado)** y se limpia la captura temporal.

---

## 5. Mapa de Rutas e Integración en el Sistema

| Ruta | Propósito | Notas de Mantenimiento |
| :--- | :--- | :--- |
| `~/.config/dms-visual-agent/config.json` | Configuración editable del usuario (*prompt*, longitud máxima de texto en botón, modo de captura). | Editable libremente sin reiniciar Hyprland. |
| `~/.local/bin/dms-visual-agent` | Daemon / controlador en Python que gestiona la máquina de estados, `grim`/`slurp`, `hyprctl` y la comunicación con Gemini. | Ejecutable principal invocado por el botón. |
| `~/.config/DankMaterialShell/` | Integración del módulo/widget visual en la barra superior de DMS (`settings.json` / plugin QML de Quickshell). | Define la píldora interactiva y sus 4 estados visuales. |
| `~/.config/hypr/dms/binds-user.lua` | Registro del atajo `SUPER + CTRL + [número]` para mostrar/ocultar el *Special Workspace*. | Archivo seguro; DMS no lo sobrescribe al actualizarse. |
| `~/.config/hypr/hyprland.lua` | Regla `hl.window_rule` para enviar la instancia dedicada de Gemini al espacio `special:gemini` en silencio. | Mantener fuera de `dms/windowrules.lua`. |

---

## 6. Consideraciones Técnicas Clave para la Implementación

1. **Integridad de archivos autogenerados por DMS:** No se deben modificar `binds.lua`, `windowrules.lua` ni `colors.lua` dentro de `~/.config/hypr/dms/`, ya que DankMaterialShell los regenera automáticamente. Toda personalización de Hyprland debe residir en `binds-user.lua` y `hyprland.lua`.
2. **Coexistencia con la sesión principal de Brave:** En `dms/binds.lua`, tu navegador principal se lanza con `brave --password-store=basic`. Para evitar que el asistente interfiera con tus ventanas normales de navegación, la instancia oculta debe iniciarse con una bandera `--user-data-dir` independiente (por ejemplo `~/.config/dms-visual-agent/brave-profile`) donde ya tengas iniciada tu sesión de Google Gemini.
3. **Extracción fiable de la respuesta sin depender de OCR:** Al utilizar un perfil dedicado de Brave con el puerto de depuración local (`--remote-debugging-port`) accesible solo en `127.0.0.1` o un *userscript* local que escriba la última respuesta del DOM en un archivo de estado (`/tmp/dms_gemini_state.json`), el widget de DMS lee el texto exacto en milisegundos sin ambigüedades visuales ni consumo extra de CPU.
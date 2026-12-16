# P05 — Backend Gemini (API oficial)

- **Rama:** `feat/p05-backend`
- **Estado:** ✅
- **Fecha de inicio / cierre:** 2026-12-15 / 2026-12-15
- **Modelo planificador / implementador:** Planificador: `opencode/deepseek-v4.1-flash-free` (rol) / Implementador: `opencode/big-pickle` (sesión actual). Misma sesión (roles separados por paso); ver `docs/MODELS.md`.

## Objetivo
Implementar el envío de una imagen y un prompt al backend Gemini elegido por el usuario (opción B: API oficial), detrás de la interfaz `Backend.send(image_path, prompt) -> str`, con API key leída solo de una variable de entorno, modelo fijado desde documentación oficial vigente, timeout configurable y pruebas con backend simulado. La opción A (Brave + CDP) queda documentada como alternativa no implementada en esta fase.

## Plan
1. Consultar documentación oficial vigente mediante Context7 y páginas oficiales antes de escribir código: modelo recomendado/estable, endpoint `generateContent`, cabecera `x-goog-api-key` y formato `inlineData` para imágenes. Registrar fuentes y decidir el valor exacto de `gemini_api.model` sin usar memoria.
2. Definir la interfaz `Backend` y el error `BackendError` en `src/dms_visual_agent/backends/base.py`; crear una fábrica en `src/dms_visual_agent/backends/__init__.py` que seleccione el backend por `config.json`.
3. Implementar `src/dms_visual_agent/backends/gemini_api.py` con `urllib` estándar: envío HTTPS a `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`, imagen PNG embebida en base64, prompt configurable, timeout desde config, parseo de `candidates[].content.parts[].text` y errores legibles. Nunca registrar la imagen, la clave ni la respuesta completa en logs.
4. Fijar `model = "gemini-3.5-flash-lite"` en `DEFAULT_CONFIG` y `examples/config.example.json` (el valor inicial `gemini-3.8-flash` se descartó tras la prueba real por 503/timeouts), cambiar el backend por defecto a `gemini_api` y validar que el placeholder de P01 ya no sea aceptado.
5. Agregar el subcomando `ask` a la CLI (`--image`, `--prompt`, `--config`, `--timeout`, `--dry-run`) para probar el flujo sin exponer la clave; en `--dry-run` imprimir método, URL, modelo, timeout, MIME y tamaños, nunca la clave ni el payload base64.
6. Agregar `tests/test_backend.py` con mocks de transporte HTTP que cubran payload, respuesta válida, respuesta vacía, error HTTP, variable de entorno ausente, timeout y fábrica por configuración; agregar fase `p05` en `scripts/verify.sh`.
7. Verificar con `ruff`, `pytest`, dry-run de CLI y una prueba manual con imagen de ejemplo. Registrar evidencia real, incluida la llamada live con la clave del usuario en un `.env` ignorado por git.

## Cambios realizados
- `src/dms_visual_agent/backends/base.py`: `Backend` (Protocol) y `BackendError`; `send` usa `raise NotImplementedError` en la definición del protocolo.
- `src/dms_visual_agent/backends/gemini_api.py`: backend HTTPS con `urllib`, endpoint `v1beta/models/{model}:generateContent`, cabecera `x-goog-api-key`, `inlineData` con base64, MIME PNG/JPEG/WebP, parser de `candidates[0].content.parts[].text`, errores legibles (HTTP/network/timeout/respuesta vacía), `preview()` sin secretos, transporte inyectable para tests y carga automática del `.env` privado antes de leer la clave.
- `src/dms_visual_agent/backends/__init__.py`: fábrica `create_backend(config, *, request=None)` que selecciona `gemini_api` o `cdp_brave` por configuración.
- `src/dms_visual_agent/backends/cdp_brave.py`: placeholder explícito con `BackendError` indicando que P05 eligió API oficial (no implementa CDP).
- `src/dms_visual_agent/config.py`: `backend` por defecto `gemini_api`, `gemini_api.model = gemini-3.5-flash-lite`, constante `PENDING_MODEL_PLACEHOLDER` y validación que rechaza el placeholder de P01; además `env_file_path()`, `project_env_file_path()` y `load_env_file()` para leer `$XDG_CONFIG_HOME/dms-visual-agent/.env` con fallback a `.env` de la raíz del repo, sin sobreescribir variables ya exportadas.
- `examples/config.example.json`: backend `gemini_api` y modelo `gemini-3.5-flash-lite`.
- `src/dms_visual_agent/cli.py`: subcomando `ask` con `--image`, `--prompt`, `--config`, `--timeout`, `--dry-run`; `main` captura `BackendError`.
- `tests/test_backend.py`: 12 tests con transporte simulado (payload, respuesta, errores, clave ausente, clave desde `.env`, timeout, preview sin secretos, CLI dry-run).
- `tests/test_config.py`: ajuste de defaults, test de rechazo del placeholder y tests del cargador `.env` (parseo, prioridad de variables existentes, archivo ausente).
- `scripts/verify.sh`: fase `p05` con ruff, pytest de backend, comprobación del modelo, mock de respuesta/timeout y dry-run de CLI.
- `docs/phases/P05-backend.md`, `PROGRESS.md`.

## Decisiones y alternativas descartadas
- El usuario eligió explícitamente **B. API oficial Gemini**; por eso no se implementó el backend A (Brave + CDP). La interfaz `Backend` y la fábrica permiten añadirlo después sin cambiar la API pública.
- Fuentes oficiales consultadas (2026-12-15):
  - Context7 `/websites/ai_google_dev_gemini-api` devolvió ejemplos de `generateContent` con imagen inline y el endpoint `POST /v1beta/models/{model}:generateContent`.
  - https://ai.google.dev/gemini-api/docs/models lista los modelos y sus estados.
  - https://ai.google.dev/gemini-api/docs/generate-content/get-started confirma la cabecera `x-goog-api-key` y el cuerpo REST `contents[].parts[]`.
  - https://ai.google.dev/gemini-api/docs/generate-content/image-understanding confirma `inlineData`/`data` base64 para imágenes.
- **Modelo definitivo: `gemini-3.5-flash-lite`.** Inicialmente se fijó `gemini-3.8-flash` siguiendo los ejemplos oficiales, pero la prueba real con la clave del usuario devolvió dos timeouts (60 s y 180 s); una petición de texto alcanzó el endpoint y devolvió `503 UNAVAILABLE` ("high demand"). Se listaron los modelos disponibles con la misma clave y se probaron varios: `gemini-3.8-flash` → timeout, `gemini-3.6-flash` → timeout, `gemini-flash-lite-latest` → 503, `gemini-2.5-flash` → 404, `gemini-4-carbon` → 429, `gemini-3.5-flash-lite` → **200 OK**. Por eso se cambió el modelo fijado en config, ejemplo, tests y `verify.sh`.
- Se usó `urllib` de la biblioteca estándar en vez de añadir `google-genai`: el programa debe ser liviano y la petición REST está documentada oficialmente; evita una dependencia nueva y mantiene el repo pequeño.
- La clave nunca se escribe en `config.json`; solo se lee de la variable cuyo nombre indica `api_key_env` (`GEMINI_API_KEY` por defecto). El preview y los logs no incluyen clave ni base64.
- La clave se dejó en `.env` en la raíz del repo (ya cubierto por `.gitignore`). `load_env_file()` busca primero `$XDG_CONFIG_HOME/dms-visual-agent/.env` y luego `.env` del repo; ignora comentarios, líneas vacías, prefijo `export`, comillas y claves inválidas, y **nunca** sobreescribe una variable de entorno ya definida, así que `GEMINI_API_KEY=... comando` sigue teniendo prioridad.
- El timeout es `config.timeout_seconds` y puede sobreescribirse con `ask --timeout`; se pasa directamente a `urlopen(..., timeout=...)`.
- La verificación CDP `ss -ltnp` no aplica porque se eligió backend B; no se abre ningún puerto de depuración.

## Supuestos no verificados
- Los modelos `gemini-3.8-flash` y `gemini-3.6-flash` estaban saturados al momento de la prueba (2026-12-15); si se recuperan, basta cambiar `gemini_api.model` en la config. El modelo `gemini-3.5-flash-lite` respondió correctamente en esa misma sesión.
- No se probó el límite de tamaño de imagen de la API (20 MB en ejemplos oficiales); las capturas de pantalla típicas están muy por debajo.
- La opción A (Brave + CDP) sigue sin implementar; P04 quedó fusionado igualmente y puede aprovecharse si se decide cambiar de backend más adelante.

## Verificación
| Comando | Resultado esperado | Resultado real | ✅/❌ |
| :--- | :--- | :--- | :---: |
| `pytest tests/test_backend.py` | Tests de backend simulado en verde | `12 passed in 0.03s` (ver verify p05: 12 tests) | ✅ |
| `./scripts/verify.sh p05` | `[verify] p05 OK` | `[verify] p05 OK` | ✅ |
| `dms-visual-agent ask --dry-run --image ...` | Muestra endpoint/modelo/timeout sin clave ni payload | JSON con `gemini-3.5-flash-lite`, `timeout_seconds: 60`, `payload_bytes: 318`; sin clave | ✅ |
| Prueba manual con imagen de ejemplo | Devuelve texto de respuesta | Salida real: `A` | ✅ |
| Timeout configurable | `timeout_seconds` llega a la petición | Mock capturó `timeout:7` | ✅ |
| `pytest tests` completo | Sin regresiones | `86 passed in 0.08s` | ✅ |

## Evidencia
```text
$ .venv/bin/ruff check .
All checks passed!

$ .venv/bin/pytest tests
........................................................................ [ 83%]
..............                                                           [100%]
86 passed in 0.08s

$ ./scripts/verify.sh p05
[verify] phase=p05
[verify] git status --short
 M PROGRESS.md
 M examples/config.example.json
 M scripts/verify.sh
 M src/dms_visual_agent/backends/__init__.py
 M src/dms_visual_agent/backends/base.py
 M src/dms_visual_agent/backends/cdp_brave.py
 M src/dms_visual_agent/backends/gemini_api.py
 M src/dms_visual_agent/cli.py
 M src/dms_visual_agent/config.py
 M tests/test_backend.py
 M tests/test_config.py
?? docs/phases/P05-backend.md
[verify] ruff check .
All checks passed!
[verify] pytest tests/test_backend.py
............                                                             [100%]
12 passed in 0.03s
[verify] model comes from official docs
[verify] prepare sample image
sample_png_bytes:70
[verify] mock backend response and configurable timeout
mock_response_len:1 timeout:7
[verify] cli ask --dry-run
{"method": "POST", "url": "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent", "model": "gemini-3.5-flash-lite", "timeout_seconds": 60, "mime_type": "image/png", "image_bytes": 70, "prompt_chars": 122, "payload_bytes": 318}
[verify] p05 OK

$ python: comprobación de la clave sin imprimir su valor
xdg_env_exists: False
repo_env_exists: True
keys_loaded: ['GEMINI_API_KEY']
key_present: True

$ .venv/bin/dms-visual-agent ask --image /tmp/opencode/dms-visual-agent-p05/sample.png \
    --config examples/config.example.json --prompt 'Responde únicamente con la letra A.'
A

$ python: sondeo de modelos con la misma clave (solo códigos de estado)
gemini-3.8-flash: TimeoutError The read operation timed out
gemini-3.6-flash: TimeoutError The read operation timed out
gemini-flash-lite-latest: HTTP 503 Service Unavailable
gemini-2.5-flash: HTTP 404 Not Found
gemini-4-carbon: HTTP 429 Too Many Requests
gemini-3.5-flash-lite: OK status=200 text_len=245
```

## Revisión
- Revisión (rol planificador, misma sesión, pasos separados): el diff se limita a backend/CLI/config/tests/snippets de verificación y docs; no hay secretos, tokens, rutas personales ni perfiles de navegador en el repo. La clave del usuario vive en `.env`, ignorado por git.
- Se detectó en la prueba real que el modelo elegido desde la documentación (`gemini-3.8-flash`) estaba saturado; se sustituyó por `gemini-3.5-flash-lite`, verificado con respuesta 200 y con la petición de imagen completa.
- Se detectó que el usuario había colocado el `.env` en la raíz del repo en vez de `$XDG_CONFIG_HOME`; se añadió ese fallback sin exponer ni copiar la clave.
- Sin observaciones bloqueantes.

## Riesgos y siguiente paso
- Riesgo: la disponibilidad de `gemini-3.5-flash-lite` puede cambiar; el modelo es configurable y el error se reporta de forma legible.
- Siguiente paso: actualizar `PROGRESS.md` a ✅, esperar confirmación del usuario para crear el tag `phase-p05-ok` y el merge `--no-ff` en `develop`; luego abrir P06 (normalización de respuesta y notificaciones).

# Agente Gemini CLI para Windows

Agente conversacional de consola local (CLI) para **Windows** (CMD y PowerShell), construido en **Python 3.10+** con el SDK oficial **`google-genai`**, soporte de **Function Calling** con herramientas locales y web, historial de conversación con `types.Content` y rotación automática silenciosa entre modelos ante saturación o límites temporales.

---

## Tabla de contenidos

1. [Características principales](#características-principales)
2. [Tecnologías, librerías y dependencias](#tecnologías-librerías-y-dependencias)
3. [Estructura del proyecto](#estructura-del-proyecto)
4. [Requisitos previos](#requisitos-previos)
5. [Cómo obtener y configurar la Gemini API Key](#cómo-obtener-y-configurar-la-gemini-api-key)
6. [Instalación paso a paso en Python](#instalación-paso-a-paso-en-python)
7. [Ejecución del agente](#ejecución-del-agente)
8. [Herramientas nativas y comandos de terminal](#herramientas-nativas-y-comandos-de-terminal)
9. [Seguridad y control de versiones](#seguridad-y-control-de-versiones)

---

## Características principales

- **SDK oficial `google-genai`:** Utiliza `from google import genai` y `from google.genai import types` (sin depender del paquete obsoleto `google-generativeai`).
- **Rotación automática silenciosa (Fallback):** Inicia con `gemini-3.5-flash` y, ante errores transitorios, saturación (`503`) o límite de cuota, cambia automáticamente al siguiente modelo disponible en el *auto-pool* sin imprimir trazas largas en consola.
- **Selección manual de modelos (`/modelos`):** Catálogo numerado interactivo que incluye modelos estándar de rotación y modelos avanzados de uso exclusivamente manual (`gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-4-argon` y `gemini-decision-1`).
- **Herramientas nativas (Function Calling):** Lectura de archivos/directorios locales, creación/escritura de archivos y consulta web/búsqueda en DuckDuckGo registradas en `GenerateContentConfig(tools=[...])`.
- **Comandos de productividad en terminal:** Limpieza de memoria y pantalla, exportación de conversaciones a `historial_chats/`, apertura directa en Bloc de notas y guardado rápido de bloques de código generados por la IA.
- **Compatibilidad con Windows:** Configura salida UTF-8 en Python y `chcp 65001` en el lanzador `.bat` para mostrar acentos y caracteres especiales correctamente.

---

## Tecnologías, librerías y dependencias

| Componente | Tecnología / Paquete | Propósito |
|---|---|---|
| Lenguaje | **Python 3.10+** | Ejecución del agente CLI y herramientas nativas |
| SDK de IA | **`google-genai` (>= 3.5.0)** | Cliente oficial de Gemini API, `types.Content` y Function Calling |
| Variables de entorno | **`python-dotenv` (>= 1.0.0)** | Carga segura de `GEMINI_API_KEY` desde `.env` |
| Librería estándar | `os`, `sys`, `re`, `json`, `pathlib`, `subprocess`, `urllib`, `html.parser`, `datetime`, `logging` | E/S local, peticiones HTTP, limpieza HTML, exportación y control de consola |
| Automatización Windows | **Windows Batch (`.bat`)** | Activación automática de `.venv` y arranque en un paso |

---

## Estructura del proyecto

```text
agente-gemini-cli/
├── .env.example        # Plantilla pública de variables de entorno (GEMINI_API_KEY)
├── .gitignore          # Protege .env, .venv/, __pycache__/ e historial_chats/
├── agente_basico.py    # Código fuente completo del agente CLI, tools y fallback
├── iniciar_basico.bat  # Script de arranque rápido en Windows con soporte UTF-8
└── requirements.txt    # Dependencias del proyecto (google-genai y python-dotenv)
```

> **Archivos generados localmente en tiempo de ejecución (excluidos de GitHub por `.gitignore`):**
> - `.env`: Tu clave privada real `GEMINI_API_KEY`.
> - `.venv/`: Entorno virtual aislado de Python.
> - `historial_chats/`: Exportaciones `.txt` generadas con `/guardar` o `/notepad`.
> - `__pycache__/`: Caché compilado de Python.

---

## Requisitos previos

1. **Python 3.10 o superior** instalado en Windows (marcando la opción **"Add python.exe to PATH"** durante la instalación).
   - Descarga oficial: https://www.python.org/downloads/
   - Verifica en CMD o PowerShell:
     ```bat
     python --version
     pip --version
     ```
2. **Cuenta de Google y Gemini API Key** generada en Google AI Studio.
3. *(Opcional)* **Git para Windows** y un editor como **Visual Studio Code**.

---

## Cómo obtener y configurar la Gemini API Key

### 1. Obtener tu clave en Google AI Studio
1. Ingresa a **Google AI Studio**: https://aistudio.google.com/apikey
2. Inicia sesión con tu cuenta de Google.
3. Haz clic en **Create API key** (Crear clave de API), selecciona o crea un proyecto y copia la clave generada.

### 2. Configurar la clave en el proyecto
1. En la carpeta raíz del proyecto, crea una copia de `.env.example` llamada `.env`:
   - **CMD:**
     ```bat
     copy .env.example .env
     ```
   - **PowerShell:**
     ```powershell
     Copy-Item .env.example .env
     ```
2. Abre `.env` y reemplaza el valor de ejemplo por tu clave real:
   ```env
   GEMINI_API_KEY=tu_clave_real_de_google_ai_studio
   ```

> **Nota:** Si `.env` no existe o la variable no está configurada, `agente_basico.py` detectará la ausencia y te pedirá la `GEMINI_API_KEY` de forma interactiva por consola (`input()`). Si cambias de clave más adelante, solo edita `.env` y reinicia el agente.

---

## Instalación paso a paso en Python

1. **Clona este repositorio** y entra a la carpeta del proyecto:
   ```bat
   git clone https://github.com/sebastianjosemateoogando-ops/agente-gemini-cli.git
   cd agente-gemini-cli
   ```

2. **Crea el entorno virtual `.venv`:**
   ```bat
   python -m venv .venv
   ```

3. **Activa el entorno virtual:**
   - **En CMD (Símbolo del sistema):**
     ```bat
     .venv\Scripts\activate
     ```
   - **En PowerShell:**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```
     *(Si PowerShell bloquea la ejecución de scripts, habilítalo temporalmente en esa sesión con:)*
     ```powershell
     Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
     .venv\Scripts\Activate.ps1
     ```

4. **Actualiza `pip` e instala las dependencias:**
   ```bat
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

---

## Ejecución del agente

### Opción A: Inicio rápido en Windows (`.bat`)
Haz doble clic sobre **`iniciar_basico.bat`** o ejecútalo desde CMD:
```bat
iniciar_basico.bat
```
El script configura la consola en UTF-8 (`chcp 65001`), activa `.venv` automáticamente si existe y lanza `agente_basico.py`.

### Opción B: Ejecución directa con Python
Con el entorno `.venv` activado:
```bat
python agente_basico.py
```

---

## Herramientas nativas y comandos de terminal

### Herramientas nativas (Function Calling)
El agente decide automáticamente cuándo invocar estas funciones definidas en `agente_basico.py`:

| Herramienta | Función | Descripción |
|---|---|---|
| `leer_local(ruta)` | Lectura local | Lee archivos de texto, código, CSV o JSON (hasta 10,000 caracteres) o lista directorios (hasta 80 elementos). |
| `guardar_local(ruta, contenido)` | Escritura local | Crea o sobrescribe archivos en UTF-8, generando carpetas padre automáticamente si no existen. |
| `ver_web_o_buscar(url_o_consulta)` | Consulta web | Si recibe una URL (`http://` o `https://`), descarga la página y limpia el HTML; si recibe texto, consulta la API JSON sin HTML de DuckDuckGo. |

### Comandos especiales de consola

| Comando | Alias | Acción |
|---|---|---|
| `/modelos` | `modelos` | Muestra el catálogo numerado de modelos (Auto-pool y Manual) para cambiar el modelo activo. |
| `/limpiar` | `limpiar`, `cls`, `clear` | Limpia la pantalla de la terminal y reinicia la memoria de conversación. |
| `/guardar` | `guardar` | Exporta la conversación actual a un archivo `.txt` con marca de tiempo en `historial_chats/`. |
| `/notepad` | `notepad`, `bloc` | Exporta la conversación a `.txt` en `historial_chats/` y la abre automáticamente en el Bloc de notas (`notepad.exe`). |
| `script <archivo>` | — | Extrae el último bloque de código Markdown generado por la IA (o la respuesta completa) y lo guarda en `<archivo>`. |
| `/salir` | `salir`, `exit`, `quit` | Cierra limpiamente la sesión del agente. |

### Política de modelos y fallback
- **Modelo por defecto:** `gemini-3.5-flash`
- **Auto-pool (rotación automática silenciosa):** `gemini-3.5-flash`, `gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3.6-flash`
- **Modelos de selección únicamente manual (`/modelos`):** `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`, `gemini-4-argon`, `gemini-decision-1`

---

## Seguridad y control de versiones

- El archivo `.gitignore` impide que `.env`, `.venv/`, `__pycache__/` y `historial_chats/` se suban al repositorio.
- **Nunca compartas ni subas tu `GEMINI_API_KEY` real** en commits, código fuente ni capturas públicas.

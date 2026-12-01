"""Agente de consola local (CLI) para Windows con el SDK oficial google-genai."""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

# Configura UTF-8 en Windows para evitar errores de codificación con acentos/emojis.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Silencia advertencias internas del SDK sobre AFC para mantener limpia la consola.
logging.getLogger("google_genai.models").setLevel(logging.ERROR)

MODELO_POR_DEFECTO = "gemini-3.5-flash"

# Nota: gemini-3.6-flash sustituye al obsoleto gemini-2.5-flash en el pool automático.
AUTO_POOL_BASE: list[str] = [
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
]

CATALOGO_MANUAL: list[str] = [
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-4-argon",
    "gemini-decision-1",
]

MODELOS_SOLO_MANUAL: set[str] = {
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-carbon",
    "gemini-4-argon",
    "gemini-decision-1",
}

CARPETA_HISTORIAL = Path("historial_chats")
LIMITE_CARACTERES_LECTURA = 10_000
LIMITE_ELEMENTOS_DIRECTORIO = 80
TIMEOUT_WEB_SEGUNDOS = 12

INSTRUCCION_SISTEMA = (
    "Eres un asistente técnico experto ejecutándose en una terminal local de Windows. "
    "Responde en el mismo idioma del usuario (por defecto español), de forma clara y directa. "
    "Tienes acceso a herramientas locales (leer_local, guardar_local) y web (ver_web_o_buscar); "
    "úsalas cuando necesites inspeccionar archivos, guardar contenido o consultar información externa."
)


class _TextoHTMLParser(HTMLParser):
    """Extractor ligero de texto visible desde documentos HTML."""

    _ETIQUETAS_IGNORADAS = {"script", "style", "noscript", "svg", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._profundidad_ignorada = 0
        self._fragmentos: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self._ETIQUETAS_IGNORADAS:
            self._profundidad_ignorada += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._ETIQUETAS_IGNORADAS and self._profundidad_ignorada > 0:
            self._profundidad_ignorada -= 1

    def handle_data(self, data: str) -> None:
        if self._profundidad_ignorada == 0:
            texto = data.strip()
            if texto:
                self._fragmentos.append(texto)

    def obtener_texto(self) -> str:
        """Devuelve el texto extraído con espacios normalizados."""
        return re.sub(r"\s+", " ", " ".join(self._fragmentos)).strip()


def leer_local(ruta: str) -> str:
    """Lee un archivo de texto/código/CSV/JSON (hasta 10,000 caracteres) o lista un directorio (hasta 80 elementos).

    Args:
        ruta: Ruta relativa o absoluta del archivo o directorio local.
    """
    try:
        objetivo = Path(ruta).expanduser()
        if not objetivo.exists():
            return f"Error: La ruta '{ruta}' no existe."

        if objetivo.is_dir():
            entradas = sorted(objetivo.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
            total = len(entradas)
            visibles = entradas[:LIMITE_ELEMENTOS_DIRECTORIO]
            lineas = [
                f"{'[DIR] ' if item.is_dir() else '[FILE]'} {item.name}"
                for item in visibles
            ]
            if total > LIMITE_ELEMENTOS_DIRECTORIO:
                lineas.append(
                    f"... ({total - LIMITE_ELEMENTOS_DIRECTORIO} elementos adicionales omitidos)"
                )
            return "\n".join(lineas) if lineas else "(Directorio vacío)"

        contenido = objetivo.read_text(encoding="utf-8", errors="replace")
        if len(contenido) > LIMITE_CARACTERES_LECTURA:
            recorte = contenido[:LIMITE_CARACTERES_LECTURA]
            return f"{recorte}\n\n[Contenido truncado a {LIMITE_CARACTERES_LECTURA} caracteres]"
        return contenido
    except Exception as exc:
        return f"Error al leer '{ruta}': {exc}"


def guardar_local(ruta: str, contenido: str) -> str:
    """Crea o sobrescribe un archivo local en UTF-8, creando sus carpetas padre si no existen.

    Args:
        ruta: Ruta del archivo destino.
        contenido: Texto completo que se escribirá en el archivo.
    """
    try:
        destino = Path(ruta).expanduser()
        if destino.parent and str(destino.parent) != ".":
            destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(contenido, encoding="utf-8")
        return f"Archivo guardado correctamente en '{destino}' ({len(contenido)} caracteres)."
    except Exception as exc:
        return f"Error al guardar '{ruta}': {exc}"


def ver_web_o_buscar(url_o_consulta: str) -> str:
    """Descarga y limpia el texto de una URL pública (http/https) o busca en DuckDuckGo Instant Answer API.

    Args:
        url_o_consulta: URL completa comenzando por http:// o https://, o texto de búsqueda.
    """
    entrada = url_o_consulta.strip()
    if not entrada:
        return "Error: Debes proporcionar una URL o una consulta de búsqueda."

    cabeceras = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AgenteGeminiCLI/1.0",
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    }

    if entrada.lower().startswith(("http://", "https://")):
        try:
            peticion = urllib.request.Request(entrada, headers=cabeceras)
            with urllib.request.urlopen(peticion, timeout=TIMEOUT_WEB_SEGUNDOS) as respuesta:
                raw_bytes = respuesta.read()
                charset = respuesta.headers.get_content_charset() or "utf-8"
                html = raw_bytes.decode(charset, errors="replace")

            parser = _TextoHTMLParser()
            parser.feed(html)
            parser.close()
            texto_limpio = parser.obtener_texto()
            if not texto_limpio:
                return "La página respondió correctamente, pero no se encontró texto legible."
            if len(texto_limpio) > LIMITE_CARACTERES_LECTURA:
                return f"{texto_limpio[:LIMITE_CARACTERES_LECTURA]}... [Truncado]"
            return texto_limpio
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            return f"Error al acceder a la URL '{entrada}': {exc}"

    try:
        consulta_codificada = urllib.parse.quote_plus(entrada)
        url_ddg = (
            f"https://api.duckduckgo.com/?q={consulta_codificada}"
            "&format=json&no_html=1&skip_disambig=1"
        )
        peticion = urllib.request.Request(url_ddg, headers=cabeceras)
        with urllib.request.urlopen(peticion, timeout=TIMEOUT_WEB_SEGUNDOS) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8", errors="replace"))

        partes: list[str] = []
        if datos.get("Heading"):
            partes.append(f"Tema: {datos['Heading']}")
        if datos.get("Answer"):
            partes.append(f"Respuesta directa: {datos['Answer']}")
        if datos.get("AbstractText"):
            fuente = datos.get("AbstractURL") or ""
            partes.append(f"Resumen: {datos['AbstractText']} ({fuente})".strip())

        relacionados: list[str] = []
        for item in datos.get("RelatedTopics", []):
            if isinstance(item, dict) and item.get("Text"):
                relacionados.append(f"- {item['Text']}")
            elif isinstance(item, dict) and isinstance(item.get("Topics"), list):
                for sub in item["Topics"]:
                    if isinstance(sub, dict) and sub.get("Text"):
                        relacionados.append(f"- {sub['Text']}")
            if len(relacionados) >= 6:
                break

        if relacionados:
            partes.append("Resultados relacionados:\n" + "\n".join(relacionados[:6]))

        if not partes:
            return (
                f"No se encontraron respuestas instantáneas en DuckDuckGo para '{entrada}'. "
                "Puedes proporcionar una URL directa para leer su contenido."
            )
        return "\n\n".join(partes)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return f"Error al consultar DuckDuckGo para '{entrada}': {exc}"


def obtener_api_key() -> str:
    """Carga GEMINI_API_KEY desde .env/entorno o la solicita por terminal."""
    load_dotenv()
    clave = (os.getenv("GEMINI_API_KEY") or "").strip()
    if clave and clave != "tu_clave_real_de_google_ai_studio":
        return clave

    print("No se encontró GEMINI_API_KEY en el archivo .env ni en las variables de entorno.")
    while True:
        clave_ingresada = input("Ingresa tu GEMINI_API_KEY de Google AI Studio: ").strip()
        if clave_ingresada:
            return clave_ingresada
        print("La clave no puede estar vacía. Intenta nuevamente.")


def limpiar_pantalla() -> None:
    """Limpia la consola de forma compatible con Windows y POSIX."""
    os.system("cls" if os.name == "nt" else "clear")


def reconstruir_pool(modelo_objetivo: str) -> list[str]:
    """Construye el pool activo asegurando que Gemini 4/decision solo estén al inicio si se eligen manualmente."""
    pool = [m for m in AUTO_POOL_BASE if m != modelo_objetivo]
    return [modelo_objetivo, *pool]


def es_error_clave_invalida(exc: Exception) -> bool:
    """Detecta si la excepción corresponde a una API key inválida o no autorizada."""
    mensaje = str(exc).lower()
    return (
        "api_key_invalid" in mensaje
        or "api key not valid" in mensaje
        or "401" in mensaje
        or "unauthorized" in mensaje
    )


def consultar_modelo_con_fallback(
    client: genai.Client,
    historial: list[types.Content],
    mensaje_usuario: str,
    pool_activo: list[str],
) -> tuple[str, str, list[str]]:
    """Envía el mensaje al modelo activo rotando silenciosamente por el auto-pool ante fallos."""
    config = types.GenerateContentConfig(
        system_instruction=INSTRUCCION_SISTEMA,
        tools=[leer_local, guardar_local, ver_web_o_buscar],
    )
    contenidos = list(historial) + [
        types.Content(role="user", parts=[types.Part.from_text(text=mensaje_usuario)])
    ]

    ultimo_error: Exception | None = None
    for indice, modelo in enumerate(pool_activo):
        try:
            respuesta = client.models.generate_content(
                model=modelo,
                contents=contenidos,
                config=config,
            )
            texto = (respuesta.text or "").strip()
            if not texto:
                texto = "(El modelo completó la solicitud sin texto adicional.)"

            # Si hubo rotación y cayó en un auto-pool, deja fuera cualquier modelo solo manual.
            if indice > 0 or modelo not in MODELOS_SOLO_MANUAL:
                nuevo_pool = reconstruir_pool(modelo)
            else:
                nuevo_pool = pool_activo
            return texto, modelo, nuevo_pool
        except Exception as exc:
            ultimo_error = exc
            if es_error_clave_invalida(exc):
                raise RuntimeError("La GEMINI_API_KEY es inválida o no tiene permisos.") from exc
            continue

    detalle = str(ultimo_error).splitlines()[0] if ultimo_error else "Error desconocido"
    raise RuntimeError(f"Ningún modelo del pool respondió correctamente ({detalle[:120]}).")


def extraer_bloque_codigo(texto: str) -> str:
    """Extrae el último bloque de código Markdown o devuelve el texto completo."""
    bloques = re.findall(r"```(?:[a-zA-Z0-9_+-]+)?\s*\r?\n(.*?)```", texto, flags=re.DOTALL)
    if bloques:
        return bloques[-1].strip()
    return texto.strip()


def exportar_historial(registro_texto: list[tuple[str, str]]) -> Path:
    """Guarda el historial de la conversación actual en historial_chats/ con marca de tiempo."""
    CARPETA_HISTORIAL.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta = CARPETA_HISTORIAL / f"chat_{marca}.txt"

    lineas = [
        "======================================================================",
        f"AURUM / AGENTE GEMINI CLI - Exportado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "======================================================================",
        "",
    ]
    if not registro_texto:
        lineas.append("(Conversación vacía)")
    else:
        for rol, texto in registro_texto:
            lineas.append(f"[{rol}]")
            lineas.append(texto)
            lineas.append("-" * 70)

    ruta.write_text("\n".join(lineas), encoding="utf-8")
    return ruta


def seleccionar_modelo_interactivo(modelo_actual: str, pool_activo: list[str]) -> tuple[str, list[str]]:
    """Muestra el catálogo numerado y permite cambiar el modelo activo."""
    print("\n--- Catálogo de Modelos Disponibles ---")
    for idx, nombre in enumerate(CATALOGO_MANUAL, start=1):
        etiqueta_actual = " [ACTUAL]" if nombre == modelo_actual else ""
        etiqueta_tipo = " (Manual)" if nombre in MODELOS_SOLO_MANUAL else " (Auto-pool)"
        print(f"  {idx:2d}. {nombre}{etiqueta_tipo}{etiqueta_actual}")

    eleccion = input("\nElige un número (Enter para mantener el actual): ").strip()
    if not eleccion:
        print(f"Se mantiene el modelo actual: {modelo_actual}")
        return modelo_actual, pool_activo

    if not eleccion.isdigit():
        print("Selección no válida. Se mantiene el modelo actual.")
        return modelo_actual, pool_activo

    indice = int(eleccion) - 1
    if not (0 <= indice < len(CATALOGO_MANUAL)):
        print("Número fuera de rango. Se mantiene el modelo actual.")
        return modelo_actual, pool_activo

    nuevo_modelo = CATALOGO_MANUAL[indice]
    nuevo_pool = reconstruir_pool(nuevo_modelo)
    print(f"Modelo cambiado a: {nuevo_modelo}")
    return nuevo_modelo, nuevo_pool


def mostrar_banner(modelo_actual: str) -> None:
    """Imprime la cabecera inicial de la consola."""
    print("=" * 70)
    print("  AGENTE GEMINI CLI PARA WINDOWS (SDK google-genai)")
    print(f"  Modelo activo: {modelo_actual}")
    print("  Comandos: /modelos | /limpiar | /guardar | /notepad | script <archivo> | /salir")
    print("=" * 70)


def ejecutar_cli() -> None:
    """Bucle principal interactivo del agente CLI."""
    api_key = obtener_api_key()
    client = genai.Client(api_key=api_key)

    modelo_actual = MODELO_POR_DEFECTO
    pool_activo = list(AUTO_POOL_BASE)
    historial: list[types.Content] = []
    registro_texto: list[tuple[str, str]] = []
    ultima_respuesta_ia = ""

    mostrar_banner(modelo_actual)

    while True:
        try:
            entrada = input("\nTú > ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nSesión finalizada.")
            break

        if not entrada:
            continue

        comando = entrada.lower()

        if comando in {"/salir", "salir", "exit", "quit"}:
            print("Hasta luego.")
            break

        if comando in {"/modelos", "modelos"}:
            modelo_actual, pool_activo = seleccionar_modelo_interactivo(modelo_actual, pool_activo)
            continue

        if comando in {"/limpiar", "limpiar", "cls", "clear"}:
            historial.clear()
            registro_texto.clear()
            ultima_respuesta_ia = ""
            limpiar_pantalla()
            mostrar_banner(modelo_actual)
            continue

        if comando in {"/guardar", "guardar"}:
            ruta_guardada = exportar_historial(registro_texto)
            print(f"Historial exportado en: {ruta_guardada}")
            continue

        if comando in {"/notepad", "notepad", "bloc"}:
            ruta_guardada = exportar_historial(registro_texto)
            print(f"Historial exportado en: {ruta_guardada}")
            try:
                subprocess.Popen(["notepad.exe", str(ruta_guardada)])
            except OSError as exc:
                print(f"No se pudo abrir el Bloc de notas: {exc}")
            continue

        if comando.startswith("script "):
            nombre_archivo = entrada[7:].strip().strip('"').strip("'")
            if not nombre_archivo:
                print("Uso: script <nombre_archivo>")
                continue
            if not ultima_respuesta_ia:
                print("Aún no hay una respuesta de la IA para extraer código.")
                continue
            codigo = extraer_bloque_codigo(ultima_respuesta_ia)
            resultado = guardar_local(nombre_archivo, codigo)
            print(resultado)
            continue

        try:
            respuesta_texto, modelo_usado, pool_activo = consultar_modelo_con_fallback(
                client=client,
                historial=historial,
                mensaje_usuario=entrada,
                pool_activo=pool_activo,
            )
            modelo_actual = modelo_usado
            ultima_respuesta_ia = respuesta_texto

            historial.append(
                types.Content(role="user", parts=[types.Part.from_text(text=entrada)])
            )
            historial.append(
                types.Content(role="model", parts=[types.Part.from_text(text=respuesta_texto)])
            )
            registro_texto.append(("Usuario", entrada))
            registro_texto.append((f"Gemini ({modelo_actual})", respuesta_texto))

            print(f"\nGemini [{modelo_actual}] >\n{respuesta_texto}")
        except RuntimeError as exc:
            print(f"\n[Aviso] {exc}")


if __name__ == "__main__":
    ejecutar_cli()

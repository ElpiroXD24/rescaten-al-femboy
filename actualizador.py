"""
ARCHIVO: actualizador.py
Cliente de actualizaciones del juego.

Flujo:
1. ``consultar()`` pide /api/version al servidor configurado.
2. ``descargar()`` baja el paquete, comprueba tamano y SHA-256.
3. ``aplicar_y_reiniciar()`` extrae el paquete y lanza un .bat que espera a
   que el juego termine, copia los archivos nuevos y vuelve a abrir el .exe.

La actualizacion automatica solo se aplica en la version empaquetada (.exe).
Si el juego corre desde el codigo fuente, se avisa al jugador para que use el
ZIP descargado desde la web.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import configuracion
import preferencias
import rutas
import version

_TIMEOUT = 8
_DESCARGA_TIMEOUT = 90
_CACHE_TTL = 120          # segundos que se reutiliza la ultima comprobacion
_CACHE = {"estado": None, "momento": 0.0, "hilo": None}
_CACHE_LOCK = threading.RLock()


# ============================================================
# SERVIDOR CONFIGURADO
# ============================================================
def _normalizar_url(url):
    """Convierte 'mi-servidor:8000/' en 'http://mi-servidor:8000'."""
    url = str(url or "").strip()
    if not url:
        return ""
    if "://" not in url:
        url = "http://" + url
    return url.rstrip("/")


def url_base():
    """Servidor de actualizaciones activo.

    Prioridad:
    1. Variable de entorno JUEGO_ACTUALIZACIONES.
    2. URL guardada desde el menu de Actualizaciones (ajustes.json).
    3. Valor por defecto de configuracion.py.
    """
    env = os.environ.get("JUEGO_ACTUALIZACIONES", "").strip()
    if env:
        return _normalizar_url(env)
    prefs = preferencias.cargar().get("actualizaciones", {})
    guardada = _normalizar_url(prefs.get("url", ""))
    if guardada:
        return guardada
    return _normalizar_url(getattr(
        configuracion, "URL_ACTUALIZACIONES", "http://127.0.0.1:8000"))


def guardar_url(url):
    """Guarda la URL del servidor para futuras comprobaciones."""
    url = _normalizar_url(url)
    datos = preferencias.cargar()
    datos.setdefault("actualizaciones", {})["url"] = url
    preferencias.guardar()
    return url


# ============================================================
# VERSIONES
# ============================================================
def parse_version(texto):
    """Convierte 'v2.0.1-beta' en una tupla de enteros comparable."""
    partes = []
    for trozo in re.split(r"[.\-+_ ]", str(texto or "").strip().lstrip("vV")):
        coincidencia = re.match(r"\d+", trozo)
        if coincidencia:
            partes.append(int(coincidencia.group()))
    return tuple(partes) if partes else (0,)


def _mas_nueva(candidata, actual):
    """True si ``candidata`` es una version posterior a ``actual``."""
    a = parse_version(candidata)
    b = parse_version(actual)
    largo = max(len(a), len(b))
    a += (0,) * (largo - len(a))
    b += (0,) * (largo - len(b))
    return a > b


# ============================================================
# PETICIONES HTTP
# ============================================================
def _leer_json(url, timeout=_TIMEOUT):
    peticion = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": f"RescateUpdater/{version.VERSION}",
        },
    )
    with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
        if getattr(respuesta, "status", 200) != 200:
            raise OSError(f"HTTP {respuesta.status}")
        crudo = respuesta.read(2_000_000)
    datos = json.loads(crudo.decode("utf-8"))
    if not isinstance(datos, dict):
        raise ValueError("Respuesta del servidor invalida.")
    return datos


def consultar(url=None, timeout=_TIMEOUT):
    """Comprueba si hay una version nueva en el servidor.

    Devuelve un diccionario con ``ok``, ``hay``, ``actual``, ``disponible``,
    ``manifiesto``, ``paquete`` e ``historial``.
    """
    base = _normalizar_url(url or url_base())
    actual = version.VERSION
    if not base:
        return {"ok": False, "actual": actual, "url_base": "",
                "error": "No hay un servidor de actualizaciones configurado."}

    try:
        datos = _leer_json(base + "/api/version", timeout)
    except Exception as exc:  # URLError, timeout, JSON, HTTP...
        return {"ok": False, "actual": actual, "url_base": base,
                "error": f"No se pudo conectar con {base}: {exc}"}

    manifiesto = datos.get("manifiesto")
    if not isinstance(manifiesto, dict):
        manifiesto = {}
    disponible = str(manifiesto.get("version") or datos.get("version") or actual)

    paquete = manifiesto.get("paquete")
    if isinstance(paquete, dict):
        paquete = dict(paquete)
        nombre = os.path.basename(str(paquete.get("nombre") or ""))
        url_paquete = paquete.get("url") or (
            f"/descargas/{nombre}" if nombre else "")
        if url_paquete:
            paquete["url_absoluta"] = urllib.parse.urljoin(
                base + "/", str(url_paquete))
        paquete["nombre"] = nombre or os.path.basename(
            urllib.parse.urlparse(str(url_paquete)).path)
    else:
        paquete = None

    return {
        "ok": True,
        "url_base": base,
        "actual": actual,
        "disponible": disponible,
        "hay": _mas_nueva(disponible, actual),
        "manifiesto": manifiesto,
        "paquete": paquete,
        "historial": datos.get("historial") or [],
        "error": None,
    }


def refrescar_cache(resultado):
    """Guarda un resultado en la cache usada por el menu."""
    with _CACHE_LOCK:
        _CACHE["estado"] = resultado
        _CACHE["momento"] = time.time()


def estado_cache():
    """Ultima comprobacion valida, o None si aun no existe o caduco."""
    with _CACHE_LOCK:
        estado = _CACHE["estado"]
        momento = _CACHE["momento"]
    if estado is None or time.time() - momento > _CACHE_TTL:
        return None
    return estado


def iniciar_comprobacion(forzar=False):
    """Comprueba actualizaciones en segundo plano (no bloquea el menu)."""
    with _CACHE_LOCK:
        hilo = _CACHE["hilo"]
        if hilo is not None and hilo.is_alive():
            return
        if not forzar and _CACHE["estado"] is not None and \
                time.time() - _CACHE["momento"] <= _CACHE_TTL:
            return

        def _tarea():
            resultado = consultar()
            with _CACHE_LOCK:
                _CACHE["estado"] = resultado
                _CACHE["momento"] = time.time()
                _CACHE["hilo"] = None

        hilo = threading.Thread(target=_tarea, name="comprobar-actualizacion",
                                daemon=True)
        _CACHE["hilo"] = hilo
        hilo.start()


# ============================================================
# DESCARGA Y VERIFICACION
# ============================================================
def _dir_temporal():
    destino = os.path.join(tempfile.gettempdir(), "rescate_actualizaciones")
    os.makedirs(destino, exist_ok=True)
    return destino


def _sha256(ruta):
    digest = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def descargar(resultado, progreso=None, timeout=_DESCARGA_TIMEOUT):
    """Descarga y verifica el paquete de una comprobacion.

    ``progreso`` se llama como ``progreso(recibido, total)``.
    Devuelve ``(ruta_local, nombre_archivo)``.
    """
    paquete = resultado.get("paquete") or {}
    url = paquete.get("url_absoluta") or ""
    if not url:
        raise ValueError("La actualizacion no tiene un paquete descargable.")

    nombre = os.path.basename(str(paquete.get("nombre") or ""))
    if not nombre:
        nombre = os.path.basename(urllib.parse.urlparse(url).path)
    nombre = nombre or "actualizacion.zip"
    destino = os.path.join(_dir_temporal(), nombre)

    esperado = str(paquete.get("sha256") or "").strip().lower()
    tam_esperado = int(paquete.get("tam") or 0)

    peticion = urllib.request.Request(
        url, headers={"User-Agent": f"RescateUpdater/{version.VERSION}"})
    with urllib.request.urlopen(peticion, timeout=timeout) as respuesta, \
            open(destino, "wb") as salida:
        total = int(respuesta.headers.get("Content-Length") or tam_esperado or 0)
        recibido = 0
        while True:
            bloque = respuesta.read(256 * 1024)
            if not bloque:
                break
            salida.write(bloque)
            recibido += len(bloque)
            if progreso:
                try:
                    progreso(recibido, total)
                except Exception:
                    pass

    if tam_esperado and os.path.getsize(destino) != tam_esperado:
        raise ValueError("El tamano del paquete no coincide con el esperado.")
    if esperado and _sha256(destino) != esperado:
        raise ValueError("La verificacion SHA-256 fallo. Descarga cancelada.")
    return destino, nombre


# ============================================================
# APLICAR ACTUALIZACION EN WINDOWS
# ============================================================
def puede_autoactualizar():
    """La sustitucion automatica solo es segura en el .exe empaquetado."""
    return rutas.es_ejecutable() and os.name == "nt"


def _buscar_ejecutable(carpeta):
    """Localiza el .exe principal dentro del paquete extraido."""
    candidatos = []
    for raiz, _dirs, archivos in os.walk(carpeta):
        for archivo in archivos:
            if not archivo.lower().endswith(".exe"):
                continue
            completo = os.path.join(raiz, archivo)
            if "rescaten" in archivo.lower():
                return completo
            if "unins" not in archivo.lower():
                candidatos.append(completo)
    return candidatos[0] if candidatos else None


def _bat_actualizar(stage_nombre, exe_nombre, pid):
    """Script que espera al proceso, copia los archivos y reinicia el juego.

    El .bat se escribe en ASCII y usa ``%~dp0`` (carpeta del propio .bat)
    para no incrustar rutas con acentos o caracteres no ASCII: el paquete se
    extrae dentro de la propia carpeta del juego.
    """
    return f"""@echo off
setlocal
set "INSTALL=%~dp0"
set "STAGE=%INSTALL%{stage_nombre}"
set "PID={pid}"
:wait
tasklist /FI "PID eq %PID%" 2>NUL | find "%PID%" >NUL
if not errorlevel 1 (
  timeout /t 1 /nobreak >NUL
  goto wait
)
robocopy "%STAGE%" "%INSTALL%" /E /XD "%STAGE%" /NFL /NDL /NJH /NJS /NP >NUL
if errorlevel 8 (
  echo La actualizacion no se pudo aplicar. Codigo %errorlevel%.
  pause
  exit /b 1
)
start "" "%INSTALL%{exe_nombre}"
rmdir /S /Q "%STAGE%" >NUL 2>NUL
(goto) 2>nul & del "%~f0"
"""


def aplicar_y_reiniciar(resultado, paquete_local):
    """Extrae el paquete y prepara el reinicio con la version nueva.

    Devuelve ``(ok, mensaje)``. Si ok es True, el llamador debe cerrar el
    juego para que el script pueda reemplazar los archivos.
    """
    if not puede_autoactualizar():
        return False, ("La actualizacion automatica esta disponible en la "
                       "version instalada (.exe). Descarga el ZIP desde la "
                       "web y ejecuta el nuevo RescatenAlFemboy.exe.")
    if not paquete_local or not os.path.isfile(paquete_local):
        return False, "No se encontro el paquete descargado."
    if not zipfile.is_zipfile(paquete_local):
        return False, "El paquete descargado no es un ZIP valido."

    install = rutas.dir_programa()
    nueva_version = str((resultado.get("manifiesto") or {}).get(
        "version") or resultado.get("disponible") or "nueva")
    seguro = re.sub(r"[^0-9A-Za-z_.-]+", "_", nueva_version)
    stage_nombre = f"_actualizacion_{seguro}"
    stage = os.path.join(install, stage_nombre)

    try:
        shutil.rmtree(stage, ignore_errors=True)
        os.makedirs(stage, exist_ok=True)
        with zipfile.ZipFile(paquete_local) as z:
            z.extractall(stage)
    except Exception as exc:
        shutil.rmtree(stage, ignore_errors=True)
        return False, f"No se pudo extraer el paquete: {exc}"

    ejecutable = _buscar_ejecutable(stage)
    if not ejecutable:
        shutil.rmtree(stage, ignore_errors=True)
        return False, "El paquete no contiene el ejecutable del juego."

    lote = os.path.join(install, f"actualizar_{seguro}.bat")

    try:
        with open(lote, "w", encoding="ascii", newline="\r\n") as f:
            f.write(_bat_actualizar(stage_nombre, os.path.basename(ejecutable),
                                    os.getpid()))
    except OSError as exc:
        shutil.rmtree(stage, ignore_errors=True)
        return False, f"No se pudo preparar la actualizacion: {exc}"

    banderas = 0
    if os.name == "nt":
        banderas = (getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) |
                    getattr(subprocess, "DETACHED_PROCESS", 0))
    try:
        subprocess.Popen(["cmd", "/c", lote], cwd=install,
                         creationflags=banderas, close_fds=True)
    except OSError as exc:
        shutil.rmtree(stage, ignore_errors=True)
        return False, f"No se pudo iniciar el actualizador: {exc}"

    return True, "Actualizacion lista. Reiniciando el juego..."


# ============================================================
# UTILIDADES DE UI
# ============================================================
def abrir_web(url=None):
    """Abre la pagina del servidor de actualizaciones en el navegador."""
    import webbrowser
    base = _normalizar_url(url or url_base())
    if not base:
        return False
    try:
        return bool(webbrowser.open(base))
    except Exception:
        return False


def tamano_legible(bytes_):
    """Convierte bytes a un texto compacto (KB, MB, GB)."""
    try:
        valor = float(bytes_)
    except (TypeError, ValueError):
        return "?"
    for unidad in ("B", "KB", "MB", "GB"):
        if valor < 1024 or unidad == "GB":
            return f"{valor:.0f} {unidad}" if unidad == "B" else f"{valor:.1f} {unidad}"
        valor /= 1024
    return f"{valor:.1f} GB"

"""
ARCHIVO: servidor.py
Servidor local de la pagina web de records.

Usa solo la biblioteca estandar de Python:
- http.server para servir la web y la API JSON.
- SQLite a traves de cuentas.py (misma base que usa el juego).

Uso:
    python servidor.py
    python servidor.py --puerto 8080 --abrir

La web queda disponible en http://127.0.0.1:8000 y muestra los rankings
globales. Para iniciar sesion, la cuenta debe haberse creado/verificado
desde el juego.
"""

import argparse
import json
import mimetypes
import os
import secrets
import shutil
import socket
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import cuentas
import rutas
import version

BASE_DIR = rutas.dir_programa()
WEB_DIR = os.path.join(BASE_DIR, "web")
DESCARGAS_DIR = os.path.join(BASE_DIR, "descargas")
MANIFIESTO_PATH = os.path.join(DESCARGAS_DIR, "manifiesto.json")
HISTORIAL_PATH = os.path.join(DESCARGAS_DIR, "historial.json")
PUERTO_DEFAULT = 8000

_TOKEN_TTL = 12 * 3600
_TOKENS = {}
_TOKENS_LOCK = threading.Lock()
_INTENTOS = {}
_INTENTOS_LOCK = threading.Lock()
_SERVIDOR = None
_HILO = None


# ============================================================
# AUTENTICACION WEB
# ============================================================
def _crear_token(email):
    token = secrets.token_urlsafe(32)
    with _TOKENS_LOCK:
        _TOKENS[token] = (cuentas.normalizar_email(email), time.time() + _TOKEN_TTL)
    return token


def _email_por_token(token):
    if not token:
        return None
    with _TOKENS_LOCK:
        datos = _TOKENS.get(token)
        if not datos:
            return None
        email, expira = datos
        if expira < time.time():
            _TOKENS.pop(token, None)
            return None
    return email


def _cerrar_token(token):
    with _TOKENS_LOCK:
        _TOKENS.pop(token, None)


def _token_de(handler):
    cabecera = handler.headers.get("Authorization", "")
    if cabecera.lower().startswith("bearer "):
        return cabecera[7:].strip()
    cookies = handler.headers.get("Cookie", "")
    for parte in cookies.split(";"):
        if "=" in parte:
            nombre, valor = parte.split("=", 1)
            if nombre.strip() == "sesion":
                return valor.strip()
    return ""


def _limitar_intentos(ip):
    """Evita fuerza bruta basica: 12 intentos fallidos por minuto y IP."""
    ahora = time.time()
    with _INTENTOS_LOCK:
        lista = [t for t in _INTENTOS.get(ip, []) if ahora - t < 60]
        _INTENTOS[ip] = lista
        return len(lista) < 12


def _registrar_fallo(ip):
    with _INTENTOS_LOCK:
        _INTENTOS.setdefault(ip, []).append(time.time())


# ============================================================
# VERSIONES Y DESCARGAS
# ============================================================
def _leer_json_archivo(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        return datos
    except (OSError, ValueError):
        return defecto


def _info_version():
    """Manifiesto de la ultima version publicada + historial.

    Si todavia no se compilo el ejecutable, se usa version.py como respaldo
    para que la web y el juego no fallen.
    """
    manifiesto = _leer_json_archivo(MANIFIESTO_PATH, None)
    if not isinstance(manifiesto, dict):
        manifiesto = {
            "juego": version.NOMBRE,
            "version": version.VERSION,
            "fecha": version.FECHA,
            "canal": version.CANAL,
            "notas": version.NOTAS,
            "paquete": None,
        }
    paquete = manifiesto.get("paquete")
    if isinstance(paquete, dict):
        paquete = dict(paquete)
        nombre = os.path.basename(str(paquete.get("nombre") or ""))
        paquete["nombre"] = nombre
        if not paquete.get("url") and nombre:
            paquete["url"] = f"/descargas/{nombre}"
        manifiesto["paquete"] = paquete
    android = manifiesto.get("android")
    if isinstance(android, dict):
        android = dict(android)
        nombre = os.path.basename(str(android.get("nombre") or ""))
        android["nombre"] = nombre
        if not android.get("url") and nombre:
            android["url"] = f"/descargas/{nombre}"
        manifiesto["android"] = android
    historial = _leer_json_archivo(HISTORIAL_PATH, [])
    if not isinstance(historial, list):
        historial = []
    return {
        "ok": True,
        "version": str(manifiesto.get("version") or version.VERSION),
        "actual": version.VERSION,
        "manifiesto": manifiesto,
        "historial": historial,
    }


# ============================================================
# HANDLER HTTP
# ============================================================
class Manejador(BaseHTTPRequestHandler):
    server_version = "FemboyRecords/1.0"

    def log_message(self, formato, *args):
        # Silencioso por defecto; los errores se imprimen con _error.
        return

    # ---------- utilidades de respuesta ----------
    def _cabeceras(self, codigo, tipo, extra=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; "
            "connect-src 'self'; frame-ancestors 'none'")
        if extra:
            for clave, valor in extra.items():
                self.send_header(clave, valor)
        self.end_headers()

    def _json(self, codigo, datos, extra=None):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        cab = {"Content-Length": str(len(cuerpo))}
        if extra:
            cab.update(extra)
        self._cabeceras(codigo, "application/json; charset=utf-8", cab)
        try:
            self.wfile.write(cuerpo)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _error(self, codigo, mensaje):
        self._json(codigo, {"ok": False, "error": mensaje})

    def _leer_json(self):
        try:
            largo = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if largo <= 0 or largo > 1_000_000:
            return None
        try:
            crudo = self.rfile.read(largo)
            datos = json.loads(crudo.decode("utf-8"))
            return datos if isinstance(datos, dict) else None
        except (ValueError, UnicodeDecodeError, OSError):
            return None

    def _ip(self):
        return self.client_address[0] if self.client_address else "?"

    # ---------- archivos estaticos ----------
    def _descarga(self, ruta):
        """Sirve un archivo de descargas/ en streaming y como adjunto."""
        relativa = unquote(ruta[len("/descargas/"):])
        relativa = relativa.replace("\\", "/").lstrip("/")
        base = os.path.normpath(DESCARGAS_DIR)
        destino = os.path.normpath(os.path.join(base, relativa))
        if destino != base and not destino.startswith(base + os.sep):
            return self._error(403, "Acceso denegado.")
        if not os.path.isfile(destino):
            return self._error(404, "Archivo no encontrado.")
        nombre = os.path.basename(destino)
        tipo = mimetypes.guess_type(destino)[0] or "application/octet-stream"
        try:
            tam = os.path.getsize(destino)
        except OSError:
            return self._error(500, "No se pudo leer el archivo.")
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(tam))
        self.send_header(
            "Content-Disposition", f'attachment; filename="{nombre}"')
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            with open(destino, "rb") as f:
                shutil.copyfileobj(f, self.wfile, length=256 * 1024)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _estatico(self, ruta):
        if ruta in ("", "/"):
            ruta = "/index.html"
        relativa = ruta.lstrip("/").replace("\\", "/")
        destino = os.path.normpath(os.path.join(WEB_DIR, relativa))
        if not destino.startswith(os.path.normpath(WEB_DIR) + os.sep):
            return self._error(403, "Acceso denegado.")
        if not os.path.isfile(destino):
            return self._error(404, "Archivo no encontrado.")
        tipo = mimetypes.guess_type(destino)[0] or "application/octet-stream"
        try:
            with open(destino, "rb") as f:
                cuerpo = f.read()
        except OSError:
            return self._error(500, "No se pudo leer el archivo.")
        self._cabeceras(200, tipo, {"Content-Length": str(len(cuerpo))})
        try:
            self.wfile.write(cuerpo)
        except (BrokenPipeError, ConnectionResetError):
            pass

    # ---------- rutas ----------
    def do_GET(self):
        url = urlparse(self.path)
        ruta = url.path
        consulta = parse_qs(url.query)
        if ruta.startswith("/api/"):
            return self._get_api(ruta, consulta)
        if ruta.startswith("/descargas/"):
            return self._descarga(ruta)
        return self._estatico(ruta)

    def do_POST(self):
        url = urlparse(self.path)
        ruta = url.path
        if not ruta.startswith("/api/"):
            return self._error(404, "Ruta no encontrada.")
        datos = self._leer_json()
        if datos is None:
            return self._error(400, "Cuerpo JSON invalido.")

        if ruta == "/api/login":
            ip = self._ip()
            if not _limitar_intentos(ip):
                return self._error(429, "Demasiados intentos. Espera un minuto.")
            ok, msg, usuario = cuentas.iniciar_sesion(
                datos.get("email"), datos.get("password"), desde_juego=False)
            if not ok:
                _registrar_fallo(ip)
                return self._error(401, msg)
            token = _crear_token(usuario["email"])
            return self._json(200, {
                "ok": True, "mensaje": msg, "token": token,
                "usuario": cuentas.estadisticas_jugador(usuario["email"]),
            }, {"Set-Cookie": f"sesion={token}; HttpOnly; SameSite=Strict; Path=/"})

        if ruta == "/api/registro":
            ok, msg, usuario = cuentas.registrar(
                datos.get("email"), datos.get("password"), datos.get("nombre"),
                desde_juego=False)
            if not ok:
                return self._error(409, msg)
            return self._json(201, {"ok": True, "mensaje": msg,
                                    "usuario": usuario})

        if ruta == "/api/logout":
            _cerrar_token(_token_de(self))
            return self._json(200, {"ok": True},
                              {"Set-Cookie": "sesion=; Max-Age=0; Path=/"})

        return self._error(404, "Ruta no encontrada.")

    def _get_api(self, ruta, consulta):
        if ruta == "/api/salud":
            return self._json(200, {"ok": True, "servicio": "femboy-records"})

        if ruta == "/api/resumen":
            return self._json(200, {"ok": True,
                                    "resumen": cuentas.resumen()})

        if ruta in ("/api/version", "/api/actualizacion"):
            return self._json(200, _info_version())

        if ruta == "/api/leaderboard":
            tipo = consulta.get("tipo", ["puntaje"])[0]
            limite = consulta.get("limite", ["10"])[0]
            return self._json(200, {
                "ok": True, "tipo": tipo,
                "filas": cuentas.leaderboard(tipo, limite),
            })

        if ruta == "/api/partidas":
            limite = consulta.get("limite", ["15"])[0]
            return self._json(200, {
                "ok": True, "filas": cuentas.partidas_recientes(limite),
            })

        if ruta == "/api/yo":
            email = _email_por_token(_token_de(self))
            if not email:
                # Sin sesion: respuesta valida con usuario nulo (evita errores 401
                # en la consola del navegador al cargar la pagina como invitado).
                return self._json(200, {"ok": True, "usuario": None})
            perfil = cuentas.estadisticas_jugador(email)
            if perfil is None:
                return self._error(404, "Cuenta no encontrada.")
            return self._json(200, {"ok": True, "usuario": perfil})

        return self._error(404, "Ruta no encontrada.")


# ============================================================
# ARRANQUE
# ============================================================
def puerto_ocupado(puerto, host="127.0.0.1"):
    """True si ya hay algo escuchando en el puerto."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.25)
        return s.connect_ex((host, int(puerto))) == 0


def _ip_lan():
    """IP local del equipo para mostrarla al abrir el servidor en LAN."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.2)
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return ""


def iniciar_en_segundo_plano(puerto=PUERTO_DEFAULT, host="127.0.0.1"):
    """Arranca el servidor dentro del proceso actual (util para el juego).

    Retorna (ok, mensaje, url).
    """
    global _SERVIDOR, _HILO
    visible = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{visible}:{int(puerto)}"
    if _SERVIDOR is not None:
        return True, "El servidor ya esta activo.", url
    if puerto_ocupado(puerto):
        return True, "La pagina ya esta disponible.", url
    try:
        servidor = ThreadingHTTPServer((host, int(puerto)), Manejador)
        servidor.daemon_threads = True
    except OSError as exc:
        return False, f"No se pudo abrir el puerto {puerto}: {exc}", url
    hilo = threading.Thread(target=servidor.serve_forever,
                            name="servidor-records", daemon=True)
    hilo.start()
    _SERVIDOR = servidor
    _HILO = hilo
    return True, "Servidor web iniciado.", url


def abrir_pagina(puerto=PUERTO_DEFAULT, host="127.0.0.1"):
    """Arranca el servidor si hace falta y abre la pagina en el navegador."""
    ok, mensaje, url = iniciar_en_segundo_plano(puerto, host)
    if ok:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    return ok, mensaje, url


def main():
    parser = argparse.ArgumentParser(
        description="Servidor local de records de OPERACION: RESCATEN AL FEMBOY")
    parser.add_argument("--puerto", type=int, default=PUERTO_DEFAULT,
                        help="Puerto local (por defecto 8000)")
    parser.add_argument("--host", default="127.0.0.1",
                        help="Interfaz de escucha (127.0.0.1 local, "
                             "0.0.0.0 toda la red)")
    parser.add_argument("--lan", action="store_true",
                        help="Escuchar en toda la red local (--host 0.0.0.0)")
    parser.add_argument("--abrir", action="store_true",
                        help="Abrir la pagina en el navegador al iniciar")
    args = parser.parse_args()
    host = "0.0.0.0" if args.lan else args.host
    url = f"http://127.0.0.1:{args.puerto}"
    try:
        servidor = ThreadingHTTPServer((host, args.puerto), Manejador)
    except OSError as exc:
        print(f"No se pudo iniciar el servidor: {exc}")
        return 1
    servidor.daemon_threads = True
    print("=" * 64)
    print("  OPERACION: RESCATEN AL FEMBOY - SALON DE LA FAMA")
    print(f"  Web local: {url}")
    if host in ("0.0.0.0", "::"):
        ip = _ip_lan()
        if ip:
            print(f"  Web en LAN: http://{ip}:{args.puerto}")
    print("  Descargas: /descargas/  ·  API de version: /api/version")
    print("  Registro/verificacion de cuentas: desde el juego")
    print("  Ctrl+C para detener el servidor")
    print("=" * 64)
    if args.abrir:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

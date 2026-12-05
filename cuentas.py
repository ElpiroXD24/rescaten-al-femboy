"""
ARCHIVO: cuentas.py
Sistema de cuentas de jugador compartido por el juego y la pagina web.

- Guarda las cuentas en SQLite (datos/juego.db).
- Las contrasenas se almacenan con PBKDF2-HMAC-SHA256 + salt.
- El registro principal se hace desde el juego. Las cuentas creadas desde
  la web quedan pendientes hasta que el jugador inicie sesion una vez en el
  juego, tal como pide el diseno.
- Cada partida subida actualiza los records del jugador y alimenta los
  rankings de la pagina web.

La ruta de la base de datos se puede cambiar con JUEGO_DB para pruebas.
"""

import hashlib
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime

try:
    import rutas
    BASE_DIR = rutas.dir_datos()
except Exception:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATOS_DIR = os.environ.get("JUEGO_DATOS", os.path.join(BASE_DIR, "datos"))
DB_PATH = os.environ.get("JUEGO_DB", os.path.join(DATOS_DIR, "juego.db"))
SESION_PATH = os.environ.get(
    "JUEGO_SESION", os.path.join(DATOS_DIR, "sesion.json"))

_PBKDF2_ITERACIONES = 200_000
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_INICIALIZADA = False


# ============================================================
# UTILIDADES
# ============================================================
def _ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def normalizar_email(email):
    """Normaliza un correo para almacenarlo y compararlo."""
    return str(email or "").strip().lower()


def validar_email(email):
    """True si el correo tiene un formato basico valido."""
    email = normalizar_email(email)
    return bool(email and len(email) <= 160 and _EMAIL_RE.match(email))


def validar_password(password):
    """Devuelve (ok, mensaje) para una contrasena."""
    password = str(password or "")
    if len(password) < 6:
        return False, "La contrasena debe tener al menos 6 caracteres."
    if len(password) > 128:
        return False, "La contrasena es demasiado larga."
    return True, ""


def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", str(password).encode("utf-8"), salt.encode("utf-8"),
        _PBKDF2_ITERACIONES).hex()


def _crear_salt():
    return secrets.token_hex(16)


def _nombre_desde_email(email):
    base = email.split("@", 1)[0].replace(".", " ").replace("_", " ").strip()
    return (base[:24] or "Jugador").title()


def _limpiar_nombre(nombre, email):
    nombre = str(nombre or "").strip()
    nombre = re.sub(r"\s+", " ", nombre)
    return nombre[:24] or _nombre_desde_email(email)


def _conectar():
    """Devuelve una conexion SQLite configurada y crea el esquema si hace falta."""
    global _INICIALIZADA
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    if not _INICIALIZADA:
        _crear_esquema(con)
        _INICIALIZADA = True
    return con


def _crear_esquema(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS jugadores (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        nombre TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        creado TEXT NOT NULL,
        ultimo_acceso TEXT,
        verificado INTEGER NOT NULL DEFAULT 1,
        partidas INTEGER NOT NULL DEFAULT 0,
        mejor_puntaje INTEGER NOT NULL DEFAULT 0,
        oro_total INTEGER NOT NULL DEFAULT 0,
        oro_max INTEGER NOT NULL DEFAULT 0,
        enemigos_totales INTEGER NOT NULL DEFAULT 0,
        mazmorra_max INTEGER NOT NULL DEFAULT 0,
        nivel_max INTEGER NOT NULL DEFAULT 0,
        victorias INTEGER NOT NULL DEFAULT 0,
        pesadillas INTEGER NOT NULL DEFAULT 0,
        tiempo_victoria INTEGER
    );

    CREATE TABLE IF NOT EXISTS partidas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        jugador_id INTEGER NOT NULL,
        nombre TEXT NOT NULL,
        clase TEXT NOT NULL,
        dificultad TEXT NOT NULL,
        puntaje INTEGER NOT NULL DEFAULT 0,
        nivel INTEGER NOT NULL DEFAULT 1,
        oleada INTEGER NOT NULL DEFAULT 1,
        enemigos INTEGER NOT NULL DEFAULT 0,
        oro INTEGER NOT NULL DEFAULT 0,
        tiempo INTEGER NOT NULL DEFAULT 0,
        victoria INTEGER NOT NULL DEFAULT 0,
        fecha TEXT NOT NULL,
        FOREIGN KEY (jugador_id) REFERENCES jugadores(id) ON DELETE CASCADE
    );

    CREATE INDEX IF NOT EXISTS idx_partidas_puntaje
        ON partidas(puntaje DESC);
    CREATE INDEX IF NOT EXISTS idx_partidas_fecha
        ON partidas(fecha DESC);
    CREATE INDEX IF NOT EXISTS idx_partidas_jugador
        ON partidas(jugador_id);
    """)
    con.commit()


def _usuario_dict(fila):
    if fila is None:
        return None
    return {
        "id": fila["id"],
        "email": fila["email"],
        "nombre": fila["nombre"],
        "creado": fila["creado"],
        "ultimo_acceso": fila["ultimo_acceso"],
        "verificado": bool(fila["verificado"]),
        "partidas": fila["partidas"],
        "mejor_puntaje": fila["mejor_puntaje"],
        "oro_total": fila["oro_total"],
        "oro_max": fila["oro_max"],
        "enemigos_totales": fila["enemigos_totales"],
        "mazmorra_max": fila["mazmorra_max"],
        "nivel_max": fila["nivel_max"],
        "victorias": fila["victorias"],
        "pesadillas": fila["pesadillas"],
        "tiempo_victoria": fila["tiempo_victoria"],
    }


def _buscar_email(con, email):
    return con.execute("SELECT * FROM jugadores WHERE email = ?",
                       (normalizar_email(email),)).fetchone()


# ============================================================
# REGISTRO / SESION
# ============================================================
def registrar(email, password, nombre=None, desde_juego=True):
    """Crea una cuenta.

    Retorna (ok, mensaje, usuario). Las cuentas creadas desde la web quedan
    sin verificar hasta que el jugador entre una vez desde el juego.
    """
    email = normalizar_email(email)
    if not validar_email(email):
        return False, "Escribe un correo electronico valido.", None
    ok, msg = validar_password(password)
    if not ok:
        return False, msg, None
    nombre = _limpiar_nombre(nombre, email)
    salt = _crear_salt()
    password_hash = _hash_password(password, salt)
    creado = _ahora()
    try:
        with _conectar() as con:
            if _buscar_email(con, email) is not None:
                return False, "Ese correo ya tiene una cuenta.", None
            cur = con.execute(
                "INSERT INTO jugadores "
                "(email, nombre, password_hash, salt, creado, verificado) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (email, nombre, password_hash, salt, creado,
                 1 if desde_juego else 0))
            fila = con.execute("SELECT * FROM jugadores WHERE id = ?",
                               (cur.lastrowid,)).fetchone()
    except sqlite3.Error:
        return False, "No se pudo crear la cuenta. Intenta de nuevo.", None
    if desde_juego:
        guardar_sesion(email)
        return True, (f"Cuenta creada. Bienvenido, {nombre}."), _usuario_dict(fila)
    return True, ("Cuenta creada. Para activarla, inicia sesion una vez "
                  "desde el juego."), _usuario_dict(fila)


def iniciar_sesion(email, password, desde_juego=False):
    """Valida credenciales.

    Retorna (ok, mensaje, usuario). Si ``desde_juego`` es True, la sesion se
    guarda en disco y la cuenta queda verificada.
    """
    email = normalizar_email(email)
    if not validar_email(email):
        return False, "Escribe un correo electronico valido.", None
    try:
        with _conectar() as con:
            fila = _buscar_email(con, email)
            if fila is None:
                return False, "No existe una cuenta con ese correo.", None
            esperado = fila["password_hash"]
            calculado = _hash_password(password, fila["salt"])
            if not secrets.compare_digest(esperado, calculado):
                return False, "La contrasena no es correcta.", None
            if not fila["verificado"] and not desde_juego:
                return False, ("Esta cuenta fue creada en la web. Inicia sesion "
                               "una vez desde el juego para activarla."), None
            ahora = _ahora()
            if desde_juego and not fila["verificado"]:
                con.execute("UPDATE jugadores SET verificado = 1 WHERE id = ?",
                            (fila["id"],))
            con.execute(
                "UPDATE jugadores SET ultimo_acceso = ? WHERE id = ?",
                (ahora, fila["id"]))
            fila = con.execute("SELECT * FROM jugadores WHERE id = ?",
                               (fila["id"],)).fetchone()
    except sqlite3.Error:
        return False, "No se pudo iniciar sesion. Intenta de nuevo.", None
    usuario = _usuario_dict(fila)
    if desde_juego:
        guardar_sesion(email)
    return True, f"Sesion iniciada como {usuario['nombre']}.", usuario


def guardar_sesion(email):
    """Recuerda el correo de la sesion local del juego."""
    os.makedirs(os.path.dirname(os.path.abspath(SESION_PATH)), exist_ok=True)
    try:
        with open(SESION_PATH, "w", encoding="utf-8") as f:
            json.dump({"email": normalizar_email(email)}, f)
    except OSError:
        pass


def cerrar_sesion():
    """Elimina la sesion local del juego."""
    try:
        if os.path.exists(SESION_PATH):
            os.remove(SESION_PATH)
    except OSError:
        pass


def sesion_actual():
    """Devuelve el usuario logueado en el juego, o None."""
    try:
        with open(SESION_PATH, encoding="utf-8") as f:
            email = normalizar_email(json.load(f).get("email"))
    except (OSError, ValueError, AttributeError):
        return None
    if not email:
        return None
    try:
        with _conectar() as con:
            fila = _buscar_email(con, email)
    except sqlite3.Error:
        return None
    if fila is None:
        cerrar_sesion()
        return None
    return _usuario_dict(fila)


def usuario_actual():
    """Alias de :func:`sesion_actual`."""
    return sesion_actual()


# ============================================================
# PARTIDAS Y ESTADISTICAS
# ============================================================
def registrar_partida(jugador, info, victoria=False, nombre=None,
                      dificultad=None):
    """Sube el resultado de una partida al perfil del jugador logueado.

    Retorna True si se guardo. Si no hay sesion activa no hace nada.
    """
    usuario = sesion_actual()
    if usuario is None:
        return False
    try:
        puntaje = int(getattr(jugador, "score", 0))
        nivel = int(getattr(jugador, "nivel", 1))
        oro = int(getattr(jugador, "oro", 0))
        enemigos = int(getattr(jugador, "enemigos_eliminados", 0))
        tiempo = int(getattr(jugador, "tiempo_vida", 0)) // 60
        clase = str(getattr(jugador, "clase", "?"))
        dif = str(dificultad or getattr(jugador, "dificultad", "normal")).lower()
        oleada = int(info.get("oleada", info.get("mazmorra", 1)) or 1)
        nombre = _limpiar_nombre(nombre or usuario["nombre"], usuario["email"])
        partida = {
            "jugador_id": usuario["id"],
            "nombre": nombre,
            "clase": clase,
            "dificultad": dif,
            "puntaje": puntaje,
            "nivel": nivel,
            "oleada": oleada,
            "enemigos": enemigos,
            "oro": oro,
            "tiempo": tiempo,
            "victoria": 1 if victoria else 0,
            "fecha": _ahora(),
        }
    except (TypeError, ValueError):
        return False

    es_pesadilla = 1 if (victoria and dif == "pesadilla") else 0
    try:
        with _conectar() as con:
            con.execute(
                "INSERT INTO partidas "
                "(jugador_id, nombre, clase, dificultad, puntaje, nivel, "
                " oleada, enemigos, oro, tiempo, victoria, fecha) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (partida["jugador_id"], partida["nombre"], partida["clase"],
                 partida["dificultad"], partida["puntaje"], partida["nivel"],
                 partida["oleada"], partida["enemigos"], partida["oro"],
                 partida["tiempo"], partida["victoria"], partida["fecha"]))
            con.execute(
                "UPDATE jugadores SET "
                "partidas = partidas + 1, "
                "mejor_puntaje = MAX(mejor_puntaje, ?), "
                "oro_total = oro_total + ?, "
                "oro_max = MAX(oro_max, ?), "
                "enemigos_totales = enemigos_totales + ?, "
                "mazmorra_max = MAX(mazmorra_max, ?), "
                "nivel_max = MAX(nivel_max, ?), "
                "victorias = victorias + ?, "
                "pesadillas = pesadillas + ?, "
                "tiempo_victoria = CASE "
                "  WHEN ? = 1 AND (tiempo_victoria IS NULL OR ? < tiempo_victoria) "
                "  THEN ? ELSE tiempo_victoria END "
                "WHERE id = ?",
                (partida["puntaje"], partida["oro"], partida["oro"],
                 partida["enemigos"], partida["oleada"], partida["nivel"],
                 partida["victoria"], es_pesadilla,
                 partida["victoria"], partida["tiempo"], partida["tiempo"],
                 usuario["id"]))
    except sqlite3.Error:
        return False
    return True


def estadisticas_jugador(email):
    """Perfil completo con estadisticas y ultimas partidas."""
    email = normalizar_email(email)
    try:
        with _conectar() as con:
            fila = _buscar_email(con, email)
            if fila is None:
                return None
            usuario = _usuario_dict(fila)
            partidas = [dict(r) for r in con.execute(
                "SELECT clase, dificultad, puntaje, nivel, oleada, enemigos, "
                "oro, tiempo, victoria, fecha FROM partidas "
                "WHERE jugador_id = ? ORDER BY fecha DESC, id DESC LIMIT 12",
                (usuario["id"],)).fetchall()]
    except sqlite3.Error:
        return None
    usuario["ultimas_partidas"] = partidas
    return usuario


def resumen():
    """Totales publicos para la portada de la web."""
    try:
        with _conectar() as con:
            fila = con.execute(
                "SELECT COUNT(*) AS jugadores, "
                "COALESCE(SUM(partidas), 0) AS partidas, "
                "COALESCE(SUM(victorias), 0) AS victorias, "
                "COALESCE(SUM(pesadillas), 0) AS pesadillas, "
                "COALESCE(SUM(oro_total), 0) AS oro_total, "
                "COALESCE(MAX(mejor_puntaje), 0) AS mejor_puntaje "
                "FROM jugadores").fetchone()
    except sqlite3.Error:
        return {"jugadores": 0, "partidas": 0, "victorias": 0,
                "pesadillas": 0, "oro_total": 0, "mejor_puntaje": 0}
    return dict(fila)


def _limite(limite, defecto=10, maximo=100):
    try:
        return max(1, min(maximo, int(limite)))
    except (TypeError, ValueError):
        return defecto


def partidas_recientes(limite=15):
    """Ultimas partidas subidas (para el feed publico)."""
    limite = _limite(limite, 15, 50)
    try:
        with _conectar() as con:
            filas = con.execute(
                "SELECT nombre, clase, dificultad, puntaje, nivel, oleada, "
                "enemigos, oro, tiempo, victoria, fecha FROM partidas "
                "ORDER BY fecha DESC, id DESC LIMIT ?", (limite,)).fetchall()
    except sqlite3.Error:
        return []
    return [dict(r) for r in filas]


def leaderboard(tipo="puntaje", limite=10):
    """Devuelve un ranking publico.

    Tipos disponibles: puntaje, oro, oro_max, enemigos, mazmorra, nivel,
    victorias, pesadillas, tiempo y recientes.
    """
    limite = _limite(limite)
    tipo = str(tipo or "puntaje").lower()
    consultas = {
        "puntaje": (
            "SELECT nombre, clase, dificultad, puntaje AS valor, oleada, "
            "nivel, victoria, fecha FROM partidas "
            "ORDER BY puntaje DESC, fecha ASC LIMIT ?"),
        "oro": (
            "SELECT nombre, "
            "(SELECT clase FROM partidas p2 WHERE p2.jugador_id = p.jugador_id "
            " ORDER BY puntaje DESC LIMIT 1) AS clase, "
            "SUM(oro) AS valor, COUNT(*) AS partidas, SUM(victoria) AS victorias "
            "FROM partidas p GROUP BY jugador_id, nombre "
            "ORDER BY valor DESC, partidas DESC LIMIT ?"),
        "oro_max": (
            "SELECT nombre, clase, dificultad, oro AS valor, puntaje, oleada, "
            "fecha FROM partidas ORDER BY oro DESC, puntaje DESC LIMIT ?"),
        "enemigos": (
            "SELECT nombre, "
            "(SELECT clase FROM partidas p2 WHERE p2.jugador_id = p.jugador_id "
            " ORDER BY puntaje DESC LIMIT 1) AS clase, "
            "SUM(enemigos) AS valor, COUNT(*) AS partidas, SUM(victoria) AS victorias "
            "FROM partidas p GROUP BY jugador_id, nombre "
            "ORDER BY valor DESC, partidas DESC LIMIT ?"),
        "mazmorra": (
            "SELECT nombre, clase, dificultad, oleada AS valor, puntaje, "
            "nivel, fecha FROM partidas "
            "ORDER BY oleada DESC, puntaje DESC LIMIT ?"),
        "nivel": (
            "SELECT nombre, clase, dificultad, nivel AS valor, puntaje, "
            "oleada, fecha FROM partidas "
            "ORDER BY nivel DESC, puntaje DESC LIMIT ?"),
        "victorias": (
            "SELECT nombre, "
            "(SELECT clase FROM partidas p2 WHERE p2.jugador_id = p.jugador_id "
            " ORDER BY puntaje DESC LIMIT 1) AS clase, "
            "SUM(victoria) AS valor, COUNT(*) AS partidas, "
            "MAX(puntaje) AS puntaje, MAX(oleada) AS oleada "
            "FROM partidas p GROUP BY jugador_id, nombre "
            "HAVING valor > 0 ORDER BY valor DESC, puntaje DESC LIMIT ?"),
        "pesadillas": (
            "SELECT nombre, "
            "(SELECT clase FROM partidas p2 WHERE p2.jugador_id = p.jugador_id "
            " ORDER BY puntaje DESC LIMIT 1) AS clase, "
            "SUM(CASE WHEN victoria = 1 AND dificultad = 'pesadilla' "
            "         THEN 1 ELSE 0 END) AS valor, "
            "COUNT(*) AS partidas, MAX(puntaje) AS puntaje "
            "FROM partidas p GROUP BY jugador_id, nombre "
            "HAVING valor > 0 ORDER BY valor DESC, puntaje DESC LIMIT ?"),
        "tiempo": (
            "SELECT nombre, clase, dificultad, tiempo AS valor, puntaje, "
            "oleada, fecha FROM partidas WHERE victoria = 1 "
            "ORDER BY tiempo ASC, puntaje DESC LIMIT ?"),
        "recientes": (
            "SELECT nombre, clase, dificultad, puntaje AS valor, oleada, "
            "nivel, victoria, fecha FROM partidas "
            "ORDER BY fecha DESC, id DESC LIMIT ?"),
    }
    sql = consultas.get(tipo, consultas["puntaje"])
    try:
        with _conectar() as con:
            filas = con.execute(sql, (limite,)).fetchall()
    except sqlite3.Error:
        return []
    return [dict(r) for r in filas]

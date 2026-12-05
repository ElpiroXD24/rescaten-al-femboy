"""
ARCHIVO: compilar.py
Genera el ejecutable descargable del juego y publica la version en la web.

Que hace:
1. Empaqueta el juego con PyInstaller en modo --onedir (carpeta portable).
2. Copia assets/ y web/ junto al .exe para que las rutas relativas funcionen.
3. Comprime la carpeta en descargas/RescatenAlFemboy_vX.Y.Z.zip.
4. Calcula tamano y SHA-256 del ZIP.
5. Escribe descargas/manifiesto.json y actualiza descargas/historial.json.

Uso:
    python compilar.py                 # compila y publica
    python compilar.py --omitir-build  # reutiliza dist/RescatenAlFemboy
    python compilar.py --sin-zip       # compila pero no genera el ZIP

Requisitos:
    pip install pyinstaller
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime

import version

NOMBRE_EXE = "RescatenAlFemboy"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(BASE_DIR, "dist")
BUILD_DIR = os.path.join(BASE_DIR, "build_pyinstaller")
APP_DIR = os.path.join(DIST_DIR, NOMBRE_EXE)
DESCARGAS_DIR = os.path.join(BASE_DIR, "descargas")
MANIFIESTO_PATH = os.path.join(DESCARGAS_DIR, "manifiesto.json")
HISTORIAL_PATH = os.path.join(DESCARGAS_DIR, "historial.json")
LEEME_PATH = os.path.join(DESCARGAS_DIR, "LEEME.txt")


# ============================================================
# UTILIDADES
# ============================================================
def _log(texto=""):
    print(texto, flush=True)


def _sha256(ruta):
    digest = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(bloque)
    return digest.hexdigest()


def _clave_version(texto):
    """Tupla comparable a partir de '2.0.0'."""
    partes = []
    for trozo in str(texto or "").lstrip("vV").replace("-", ".").split("."):
        try:
            partes.append(int("".join(c for c in trozo if c.isdigit()) or 0))
        except ValueError:
            partes.append(0)
    return tuple(partes) if partes else (0,)


def _leer_json(ruta, defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def _escribir_json(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    temporal = ruta + ".tmp"
    with open(temporal, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(temporal, ruta)


# ============================================================
# EMPAQUETADO
# ============================================================
def compilar_pyinstaller():
    """Ejecuta PyInstaller y devuelve la carpeta de la app empaquetada."""
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit(
            "PyInstaller no esta instalado.\n"
            "Instalalo con:  pip install pyinstaller")

    if not os.path.isfile(os.path.join(BASE_DIR, "principal.py")):
        raise SystemExit("No se encontro principal.py en la carpeta del juego.")

    orden = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name", NOMBRE_EXE,
        "--distpath", DIST_DIR,
        "--workpath", BUILD_DIR,
        "--specpath", BUILD_DIR,
        os.path.join(BASE_DIR, "principal.py"),
    ]
    _log("=" * 64)
    _log("  COMPILANDO CON PYINSTALLER")
    _log("=" * 64)
    _log(" ".join(f'"{p}"' if " " in p else p for p in orden))
    resultado = subprocess.run(orden, cwd=BASE_DIR)
    if resultado.returncode != 0:
        raise SystemExit(f"PyInstaller termino con codigo {resultado.returncode}.")
    if not os.path.isdir(APP_DIR):
        raise SystemExit(f"No se genero la carpeta esperada: {APP_DIR}")
    return APP_DIR


def copiar_recursos(destino):
    """Copia assets/ y web/ junto al ejecutable."""
    for nombre in ("assets", "web"):
        origen = os.path.join(BASE_DIR, nombre)
        if not os.path.isdir(origen):
            _log(f"  Aviso: no existe {nombre}/, se omite.")
            continue
        objetivo = os.path.join(destino, nombre)
        _log(f"  Copiando {nombre}/ ...")
        shutil.copytree(origen, objetivo, dirs_exist_ok=True)
        _quitar_solo_lectura(objetivo)

    icono = os.path.join(BASE_DIR, "assets", "icono.ico")
    if os.path.isfile(icono):
        shutil.copy2(icono, os.path.join(destino, "icono.ico"))
        _quitar_solo_lectura(os.path.join(destino, "icono.ico"))


def _quitar_solo_lectura(ruta):
    """Quita el atributo de solo lectura para que se pueda reconstruir.

    ``shutil.copy2`` conserva los permisos del origen. Si un recurso es de
    solo lectura, la siguiente ejecucion de PyInstaller no puede borrar
    ``dist/`` y falla con PermissionError.
    """
    if os.name != "nt":
        return
    if os.path.isfile(ruta):
        archivos = [ruta]
    else:
        archivos = [os.path.join(raiz, archivo)
                    for raiz, _dirs, nombres in os.walk(ruta)
                    for archivo in nombres]
    for archivo in archivos:
        try:
            os.chmod(archivo, 0o666)
        except OSError:
            pass


def crear_leeme():
    """Guia rapida que se entrega junto al ZIP."""
    texto = f"""{version.NOMBRE}
Version {version.VERSION} ({version.FECHA})

COMO JUGAR
1. Descomprime TODO el contenido del ZIP en una carpeta.
2. Ejecuta {NOMBRE_EXE}.exe
3. No muevas el .exe fuera de su carpeta: necesita assets/, web/ y _internal/.

ACTUALIZACIONES
- Abre el juego y entra en: menu principal -> Actualizaciones.
- El juego comprueba la version, descarga el paquete y se reinicia solo.
- Si usas el juego desde el codigo fuente, descarga el ZIP desde la web.

SERVIDOR DE ACTUALIZACIONES
- Inicia la web con: python servidor.py --abrir
- En red local:      python servidor.py --lan
- Descargas y API:   /descargas/  y  /api/version
"""
    os.makedirs(DESCARGAS_DIR, exist_ok=True)
    with open(LEEME_PATH, "w", encoding="utf-8") as f:
        f.write(texto)
    return LEEME_PATH


def crear_zip(carpeta, destino):
    """Comprime el contenido de ``carpeta`` en la raiz del ZIP."""
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    temporal = destino + ".tmp"
    total = 0
    with zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=6) as z:
        for raiz, _dirs, archivos in os.walk(carpeta):
            for archivo in archivos:
                completo = os.path.join(raiz, archivo)
                relativo = os.path.relpath(completo, carpeta).replace("\\", "/")
                z.write(completo, relativo)
                total += 1
    os.replace(temporal, destino)
    return total


# ============================================================
# MANIFIESTO E HISTORIAL
# ============================================================
def publicar(zip_path, num_archivos):
    """Escribe manifiesto.json y actualiza historial.json."""
    nombre_zip = os.path.basename(zip_path)
    tam = os.path.getsize(zip_path)
    hash_zip = _sha256(zip_path)

    paquete = {
        "nombre": nombre_zip,
        "url": f"/descargas/{nombre_zip}",
        "tam": tam,
        "sha256": hash_zip,
    }
    manifiesto = {
        "juego": version.NOMBRE,
        "version": version.VERSION,
        "fecha": version.FECHA,
        "canal": version.CANAL,
        "notas": version.NOTAS,
        "paquete": paquete,
        "generado": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    _escribir_json(MANIFIESTO_PATH, manifiesto)

    historial = _leer_json(HISTORIAL_PATH, [])
    if not isinstance(historial, list):
        historial = []
    entrada = {
        "version": version.VERSION,
        "fecha": version.FECHA,
        "canal": version.CANAL,
        "notas": version.NOTAS,
        "paquete": dict(paquete),
    }
    historial = [h for h in historial
                 if isinstance(h, dict) and
                 str(h.get("version")) != str(version.VERSION)]
    historial.append(entrada)
    historial.sort(key=lambda h: _clave_version(h.get("version")),
                   reverse=True)
    _escribir_json(HISTORIAL_PATH, historial)

    _log("")
    _log("=" * 64)
    _log("  VERSION PUBLICADA")
    _log("=" * 64)
    _log(f"  Juego:    {version.NOMBRE}")
    _log(f"  Version:  {version.VERSION} ({version.FECHA})")
    _log(f"  ZIP:      {zip_path}")
    _log(f"  Archivos: {num_archivos}")
    _log(f"  Tamano:   {tam / (1024 * 1024):.1f} MB")
    _log(f"  SHA-256:  {hash_zip}")
    _log(f"  Web:      /api/version  ·  /descargas/{nombre_zip}")
    _log("")
    _log("Siguiente paso: inicia el servidor con 'python servidor.py --abrir'")
    _log("o 'python servidor.py --lan' para compartirlo en tu red local.")
    return manifiesto


# ============================================================
# PRINCIPAL
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description="Compila y publica el ejecutable del juego.")
    parser.add_argument("--omitir-build", action="store_true",
                        help="Reutiliza dist/RescatenAlFemboy si ya existe")
    parser.add_argument("--sin-zip", action="store_true",
                        help="Compila pero no genera el ZIP ni el manifiesto")
    args = parser.parse_args()

    if args.omitir_build:
        if not os.path.isdir(APP_DIR):
            raise SystemExit(
                f"No existe {APP_DIR}. Ejecuta primero sin --omitir-build.")
        _log(f"Reutilizando {APP_DIR}")
    else:
        compilar_pyinstaller()

    _log("")
    _log("Preparando archivos junto al ejecutable...")
    copiar_recursos(APP_DIR)
    crear_leeme()

    if args.sin_zip:
        _log("")
        _log(f"Listo: {APP_DIR} (sin ZIP por --sin-zip)")
        return 0

    zip_path = os.path.join(
        DESCARGAS_DIR, f"{NOMBRE_EXE}_v{version.VERSION}.zip")
    _log("")
    _log(f"Comprimiendo en {zip_path} ...")
    inicio = time.time()
    num_archivos = crear_zip(APP_DIR, zip_path)
    _log(f"  {num_archivos} archivos en {time.time() - inicio:.1f} s")
    publicar(zip_path, num_archivos)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

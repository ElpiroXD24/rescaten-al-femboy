"""
ARCHIVO: rutas.py
Resolucion de rutas para que el juego funcione igual desde el codigo fuente
que desde un ejecutable empaquetado con PyInstaller.

Cuando el juego se ejecuta como .exe, los archivos modificables (saves, datos,
ajustes, recompensas, error.log) deben quedar junto al ejecutable, no dentro
de la carpeta temporal de PyInstaller. ``dir_programa()`` centraliza eso.
"""

import os
import sys


def es_android():
    """True cuando el juego corre dentro de un APK Android (python-for-android)."""
    return (hasattr(sys, "getandroidapilevel")
            or "ANDROID_ARGUMENT" in os.environ
            or "P4A_BOOTSTRAP" in os.environ)


def es_ejecutable():
    """True si el juego corre empaquetado como .exe."""
    return bool(getattr(sys, "frozen", False))


def dir_programa():
    """Carpeta del juego (junto al .exe o la carpeta del codigo fuente)."""
    if es_ejecutable():
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def ruta(*partes):
    """Ruta absoluta dentro de la carpeta del juego."""
    return os.path.join(dir_programa(), *partes)


def dir_datos():
    """Carpeta escribible para guardados, ajustes y base de datos.

    En escritorio es la misma carpeta del juego. En Android los assets van
    dentro del APK (solo lectura), asi que los datos se guardan en el
    almacenamiento privado de la app.
    """
    if es_android():
        base = (os.environ.get("ANDROID_PRIVATE")
                or os.environ.get("ANDROID_ARGUMENT")
                or os.path.expanduser("~"))
        destino = os.path.join(base, "datos_juego")
    else:
        destino = dir_programa()
    try:
        os.makedirs(destino, exist_ok=True)
    except OSError:
        destino = dir_programa()
    return destino


def ruta_datos(*partes):
    """Ruta absoluta dentro de la carpeta escribible de datos."""
    return os.path.join(dir_datos(), *partes)


def preparar_entorno():
    """Cambia el directorio de trabajo a la carpeta del juego.

    Asi las rutas relativas historicas ("assets/...", "saves/...",
    "ajustes.json") siguen funcionando aunque el .exe se abra desde otro lugar.
    """
    destino = dir_programa()
    try:
        if os.path.abspath(os.getcwd()) != os.path.abspath(destino):
            os.chdir(destino)
    except OSError:
        pass
    return destino

"""
ARCHIVO: recompensas.py
Guarda las recompensas meta de la cuenta local:
- Partidas con bonus de oro tras completar Pesadilla.
- Usos de la Vampira temporal (solo disponibles en Pesadilla).
- Contador de Pesadillas completadas.

Los datos se guardan en recompensas.json y sobreviven al cierre del juego.
La ruta se puede cambiar con la variable de entorno JUEGO_RECOMPENSAS para
facilitar las pruebas automatizadas.
"""

import json
import os

try:
    import rutas
    BASE_DIR = rutas.dir_programa()
except Exception:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARCHIVO = os.environ.get(
    "JUEGO_RECOMPENSAS", os.path.join(BASE_DIR, "recompensas.json"))

BONUS_PARTIDAS = 3          # Partidas bonificadas tras completar Pesadilla
BONUS_ORO = 1.5             # Multiplicador de oro del bonus
VAMPIRA_USOS = 1            # Usos de Vampira temporal por Pesadilla completada

_DEFAULT = {
    "bonus_partidas": 0,
    "bonus_oro_mult": BONUS_ORO,
    "vampira_usos": 0,
    "pesadillas_completadas": 0,
}


def _entero(valor, defecto=0):
    try:
        return int(valor)
    except (TypeError, ValueError):
        return defecto


def cargar():
    """Devuelve el estado de recompensas, con valores por defecto si falta."""
    datos = dict(_DEFAULT)
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            guardado = json.load(f)
        if isinstance(guardado, dict):
            for clave in _DEFAULT:
                if clave in guardado:
                    datos[clave] = guardado[clave]
    except (OSError, ValueError):
        pass
    datos["bonus_partidas"] = max(0, _entero(datos.get("bonus_partidas")))
    datos["vampira_usos"] = max(0, _entero(datos.get("vampira_usos")))
    datos["pesadillas_completadas"] = max(
        0, _entero(datos.get("pesadillas_completadas")))
    try:
        datos["bonus_oro_mult"] = max(1.0, float(datos.get("bonus_oro_mult",
                                                            BONUS_ORO)))
    except (TypeError, ValueError):
        datos["bonus_oro_mult"] = BONUS_ORO
    return datos


def guardar(datos):
    """Persiste el estado de recompensas en disco."""
    try:
        with open(ARCHIVO, "w", encoding="utf-8") as f:
            json.dump(datos, f, indent=2, ensure_ascii=False)
    except OSError:
        pass


def otorgar_pesadilla():
    """Otorga las recompensas por completar una partida en Pesadilla.

    - Reinicia el contador de 3 partidas con oro bonificado.
    - Suma un uso de la Vampira temporal (solo Pesadilla).
    """
    datos = cargar()
    datos["bonus_partidas"] = BONUS_PARTIDAS
    datos["bonus_oro_mult"] = BONUS_ORO
    datos["vampira_usos"] = _entero(datos.get("vampira_usos")) + VAMPIRA_USOS
    datos["pesadillas_completadas"] = _entero(
        datos.get("pesadillas_completadas")) + 1
    guardar(datos)
    return datos


def consumir_bonus():
    """Consume una partida del bonus de oro.

    Retorna (activo, multiplicador, partidas_restantes).
    """
    datos = cargar()
    restantes = _entero(datos.get("bonus_partidas"))
    if restantes <= 0:
        return False, 1.0, 0
    datos["bonus_partidas"] = restantes - 1
    guardar(datos)
    return True, float(datos.get("bonus_oro_mult", BONUS_ORO)), restantes - 1


def vampira_disponible():
    """True si hay algun uso de Vampira temporal pendiente."""
    return _entero(cargar().get("vampira_usos")) > 0


def usos_vampira():
    """Cantidad de usos temporales de Vampira pendientes."""
    return _entero(cargar().get("vampira_usos"))


def consumir_vampira():
    """Consume un uso de Vampira temporal. Retorna True si se pudo usar."""
    datos = cargar()
    usos = _entero(datos.get("vampira_usos"))
    if usos <= 0:
        return False
    datos["vampira_usos"] = usos - 1
    guardar(datos)
    return True


def texto_estado():
    """Resumen corto para menus. Cadena vacia si no hay recompensas activas."""
    datos = cargar()
    partes = []
    if datos["bonus_partidas"] > 0:
        partes.append(
            f"BONO DE ORO: {datos['bonus_partidas']} partida(s) x"
            f"{datos['bonus_oro_mult']:.1f}")
    if datos["vampira_usos"] > 0:
        partes.append(
            f"VAMPIRA TEMPORAL: {datos['vampira_usos']} uso(s) (solo Pesadilla)")
    return "   ·   ".join(partes)


def info():
    """Resumen legible del estado de recompensas."""
    return cargar()

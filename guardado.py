"""
ARCHIVO: guardado.py
Sistema de persistencia del juego: guardado, carga y records.
Usa archivos JSON para almacenar:
- savegame.json: top 10 records
- saves/save_{slot}.json: partidas guardadas en 5 slots
"""

import json, os
from datetime import datetime
from configuracion import DIFICULTAD_DEFAULT, obtener_dificultad
import rutas

ARCHIVO = "savegame.json"     # Archivo de records
SAVES_DIR = "saves"           # Directorio de partidas guardadas


def _archivo_records():
    return rutas.ruta_datos(ARCHIVO)


def _dir_saves():
    return rutas.ruta_datos(SAVES_DIR)


# ============================================================
# SISTEMA DE RECORDS
# ============================================================
def cargar_records():
    """Carga la lista de records (top 10) desde savegame.json.
    Retorna una lista vacia si el archivo no existe o esta corrupto."""
    try:
        with open(_archivo_records()) as f:
            data = json.load(f)
        if isinstance(data, list):
            return data
    except:
        pass
    return []


def guardar_record(nombre, clase, puntaje, nivel, oleada,
                   dificultad=DIFICULTAD_DEFAULT):
    """Guarda un nuevo record en savegame.json.
    
    Los records se ordenan por puntaje descendente y se conservan
    solo los 10 mejores. Cada record incluye: nombre, clase,
    puntaje, nivel, oleada, dificultad y fecha.
    """
    records = cargar_records()
    records.append({
        "nombre": nombre,
        "clase": clase,
        "puntaje": puntaje,
        "nivel": nivel,
        "oleada": oleada,
        "dificultad": str(dificultad or DIFICULTAD_DEFAULT).lower(),
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
    })
    records.sort(key=lambda r: r["puntaje"], reverse=True)
    with open(_archivo_records(), "w") as f:
        json.dump(records[:10], f, indent=2)


# ============================================================
# SISTEMA DE PARTIDAS GUARDADAS (5 slots)
# ============================================================
def _get_slot_path(slot):
    """Retorna la ruta del archivo de guardado para un slot (1-5)."""
    return os.path.join(_dir_saves(), f"save_{slot}.json")


def guardar_partida(jugador, waves, tiendas, slot):
    """Guarda el estado completo del juego en un slot.
    
    Incluye: stats del jugador, estado de oleadas y niveles
    de mejoras de todas las tiendas. Los datos se serializan a JSON.
    """
    os.makedirs(_dir_saves(), exist_ok=True)
    # Serializar estado de las tiendas
    tiendas_data = []
    for t in tiendas:
        mejoras = [
            {"nivel": m["nivel"], "costo": m["costo"],
             "max_nivel": m["max_nivel"]}
            for m in t.mejoras
        ]
        tiendas_data.append(mejoras)

    data = {
        "clase": jugador.clase,
        "dificultad": str(getattr(jugador, "dificultad",
                                  DIFICULTAD_DEFAULT)).lower(),
        "vida": jugador.vida,
        "max_vida": jugador.max_vida,
        "ataque": jugador.ataque,
        "defensa": jugador.defensa,
        "vel": jugador.vel,
        "nivel": jugador.nivel,
        "exp": jugador.exp,
        "oro": jugador.oro,
        "regeneracion": jugador.regeneracion,
        "contador_regen": jugador.contador_regen,
        "vidas_extra": jugador.vidas_extra,
        "score": jugador.score,
        "tiempo_vida": jugador.tiempo_vida,
        "enemigos_eliminados": jugador.enemigos_eliminados,
        "bonus_oro_activo": bool(getattr(jugador, "bonus_oro_activo", False)),
        "bonus_oro_mult": float(getattr(jugador, "bonus_oro_mult", 1.0)),
        "vampira_temporal": bool(getattr(jugador, "vampira_temporal", False)),
        # Posicion del jugador dentro del mundo (para recentrar la camara)
        "x": jugador.rect.x,
        "y": jugador.rect.y,
        "oleada": waves.oleada,
        "estado": waves.estado,
        "enemigos_restantes": waves.enemigos_restantes,
        "tiempo_descanso": waves.tiempo_descanso,
        "contador_descanso": waves.contador_descanso,
        "contador_spawn": waves.contador_spawn,
        "spawn_rate": waves.spawn_rate,
        "total_enemigos_oleada": waves.total_enemigos_oleada,
        "enemigos_muertos_oleada": waves.enemigos_muertos_oleada,
        "max_enemigos_pantalla": waves.max_enemigos_pantalla,
        "boss_activo": waves.boss_activo,
        "boss_spawneado": waves.boss_spawneado,
        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "tiendas": tiendas_data,
    }
    with open(_get_slot_path(slot), "w") as f:
        json.dump(data, f, indent=2)


def cargar_partida(slot):
    """Carga el estado del juego desde un slot.
    Retorna None si el slot no existe."""
    path = _get_slot_path(slot)
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def listar_partidas():
    """Lista todas las partidas guardadas con su informacion basica.
    
    Retorna una lista de diccionarios ordenada por slot,
    cada uno con: slot, clase, nivel, score, oleada, fecha.
    """
    os.makedirs(_dir_saves(), exist_ok=True)
    saves = []
    d = _dir_saves()
    if not os.path.isdir(d):
        return []
    for fname in sorted(os.listdir(d)):
        if fname.startswith("save_") and fname.endswith(".json"):
            slot = fname.replace("save_", "").replace(".json", "")
            try:
                with open(os.path.join(d, fname)) as f:
                    data = json.load(f)
                saves.append({
                    "slot": int(slot),
                    "clase": data.get("clase", "?"),
                    "dificultad": str(data.get("dificultad",
                                               DIFICULTAD_DEFAULT)).lower(),
                    "nivel": data.get("nivel", 0),
                    "score": data.get("score", 0),
                    "oleada": data.get("oleada", 0),
                    "fecha": data.get("fecha", ""),
                    "vampira_temporal": bool(data.get("vampira_temporal", False)),
                })
            except:
                pass
    saves.sort(key=lambda s: s["slot"])
    return saves


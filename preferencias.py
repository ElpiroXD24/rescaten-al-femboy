"""
ARCHIVO: preferencias.py
Configuracion persistente del jugador: teclas, colores de menu y volumenes.
Todos los modulos que necesiten una tecla, un color o un sonido deben usar
este archivo para que los ajustes se apliquen en todo el juego.
"""

import json
import os
import pygame

import rutas

ARCHIVO = "ajustes.json"


def _archivo():
    """Ruta del archivo de ajustes (escribible en Android)."""
    return rutas.ruta_datos(ARCHIVO)

# Teclas por defecto. Las direcciones tienen una tecla principal (flechas)
# y una alternativa (WASD) para conservar el control original del juego.
TECLAS_DEFAULT = {
    "arriba": pygame.K_UP,
    "abajo": pygame.K_DOWN,
    "izquierda": pygame.K_LEFT,
    "derecha": pygame.K_RIGHT,
    "arriba_alt": pygame.K_w,
    "abajo_alt": pygame.K_s,
    "izquierda_alt": pygame.K_a,
    "derecha_alt": pygame.K_d,
    "disparo": pygame.K_SPACE,
    "hab_primaria": pygame.K_z,
    "hab_secundaria": pygame.K_x,
    "hab_terciaria": pygame.K_y,
    "ultimate": pygame.K_c,
    "pausa": pygame.K_ESCAPE,
    "rendirse": pygame.K_p,
    "guardar": pygame.K_F5,
    "tiendas": pygame.K_t,
    "comprar": pygame.K_e,
    "tienda_1": pygame.K_1,
    "tienda_2": pygame.K_2,
    "tienda_3": pygame.K_3,
    "pantalla_completa": pygame.K_F11,
}

ETIQUETAS_TECLAS = [
    ("arriba", "Arriba"),
    ("abajo", "Abajo"),
    ("izquierda", "Izquierda"),
    ("derecha", "Derecha"),
    ("arriba_alt", "Arriba (alternativa)"),
    ("abajo_alt", "Abajo (alternativa)"),
    ("izquierda_alt", "Izquierda (alternativa)"),
    ("derecha_alt", "Derecha (alternativa)"),
    ("disparo", "Disparar"),
    ("hab_primaria", "Habilidad 1"),
    ("hab_secundaria", "Habilidad 2"),
    ("hab_terciaria", "Habilidad 3"),
    ("ultimate", "Ultimate"),
    ("pausa", "Pausa / volver"),
    ("rendirse", "Rendirse"),
    ("guardar", "Guardar partida"),
    ("tiendas", "Mostrar tiendas"),
    ("comprar", "Comprar mejora"),
    ("tienda_1", "Mejora 1"),
    ("tienda_2", "Mejora 2"),
    ("tienda_3", "Mejora 3"),
    ("pantalla_completa", "Pantalla completa"),
]

# Temas listos para usar. Cada color se puede cambiar despues de forma individual.
TEMAS = {
    "Aurora": {
        "acento": (110, 220, 255),
        "texto": (240, 248, 255),
        "resaltado": (70, 130, 200),
        "panel": (16, 24, 40),
        "boton": (32, 52, 78),
    },
    "Ocaso": {
        "acento": (255, 170, 90),
        "texto": (255, 245, 230),
        "resaltado": (200, 90, 80),
        "panel": (38, 20, 24),
        "boton": (72, 36, 40),
    },
    "Violeta": {
        "acento": (205, 150, 255),
        "texto": (245, 238, 255),
        "resaltado": (140, 85, 210),
        "panel": (24, 16, 40),
        "boton": (52, 36, 82),
    },
    "Esmeralda": {
        "acento": (110, 240, 170),
        "texto": (235, 255, 242),
        "resaltado": (50, 160, 110),
        "panel": (14, 34, 26),
        "boton": (30, 66, 48),
    },
    "Clasico": {
        "acento": (255, 215, 0),
        "texto": (255, 255, 255),
        "resaltado": (150, 120, 40),
        "panel": (22, 20, 18),
        "boton": (52, 46, 30),
    },
}

COLORES_DEFAULT = dict(TEMAS["Aurora"])
COLORES_DEFAULT["tema"] = "Aurora"

DEFAULT = {
    "teclas": dict(TECLAS_DEFAULT),
    "colores": dict(COLORES_DEFAULT),
    "volumenes": {"efectos": 0.7, "musica": 0.6},
    # Servidor de actualizaciones. Vacío = usar el valor de configuracion.py.
    "actualizaciones": {"url": "", "auto": True},
}

# Registro de sonidos creados con cargar_sonido() para poder cambiar su volumen en vivo.
_SONIDOS = []
_PREFERENCIAS = None


def _normalizar(data):
    """Mezcla los datos guardados con los defaults para evitar claves faltantes."""
    resultado = {
        "teclas": dict(TECLAS_DEFAULT),
        "colores": dict(COLORES_DEFAULT),
        "volumenes": dict(DEFAULT["volumenes"]),
        "actualizaciones": dict(DEFAULT["actualizaciones"]),
    }
    if not isinstance(data, dict):
        return resultado

    for k, v in data.get("teclas", {}).items():
        if k in resultado["teclas"] and isinstance(v, int):
            resultado["teclas"][k] = v
    for k, v in data.get("colores", {}).items():
        if k == "tema" and isinstance(v, str):
            resultado["colores"]["tema"] = v
        elif k in COLORES_DEFAULT and isinstance(v, (list, tuple)) and len(v) == 3:
            try:
                resultado["colores"][k] = tuple(int(c) for c in v)
            except (TypeError, ValueError):
                pass
    for k in ("efectos", "musica"):
        v = data.get("volumenes", {}).get(k)
        if isinstance(v, (int, float)):
            resultado["volumenes"][k] = max(0.0, min(1.0, float(v)))
    act = data.get("actualizaciones")
    if isinstance(act, dict):
        url = act.get("url")
        if isinstance(url, str):
            resultado["actualizaciones"]["url"] = url.strip()[:300]
        auto = act.get("auto")
        if isinstance(auto, bool):
            resultado["actualizaciones"]["auto"] = auto
    return resultado


def cargar():
    """Carga las preferencias desde disco (o crea unas por defecto)."""
    global _PREFERENCIAS
    if _PREFERENCIAS is not None:
        return _PREFERENCIAS
    datos = None
    try:
        with open(_archivo(), encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError):
        pass
    _PREFERENCIAS = _normalizar(datos)
    return _PREFERENCIAS


def guardar():
    """Guarda las preferencias actuales en disco."""
    datos = cargar()
    serializable = {
        "teclas": dict(datos["teclas"]),
        "colores": {k: list(v) if isinstance(v, tuple) else v
                    for k, v in datos["colores"].items()},
        "volumenes": dict(datos["volumenes"]),
        "actualizaciones": dict(datos["actualizaciones"]),
    }
    try:
        ruta = _archivo()
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(serializable, f, indent=2, ensure_ascii=False)
    except OSError:
        pass


def tecla(accion):
    """Devuelve el codigo pygame.K_* asignado a una accion."""
    return cargar()["teclas"].get(accion, TECLAS_DEFAULT.get(accion))


def asignar_tecla(accion, codigo):
    """Asigna una tecla a una accion y guarda el cambio."""
    if accion in TECLAS_DEFAULT and isinstance(codigo, int):
        cargar()["teclas"][accion] = codigo
        guardar()


def presionada(teclas, accion):
    """Consulta segura de pygame.key.get_pressed() para una accion."""
    codigo = tecla(accion)
    if codigo is None or codigo < 0 or codigo >= len(teclas):
        return False
    return bool(teclas[codigo])


def nombre_tecla(codigo):
    """Nombre legible de una tecla pygame."""
    if codigo is None:
        return "---"
    nombre = pygame.key.name(codigo)
    especiales = {
        "up": "↑", "down": "↓", "left": "←", "right": "→",
        "space": "ESPACIO", "escape": "ESC", "backspace": "RETROCESO",
        "return": "ENTER", "f1": "F1", "f2": "F2", "f3": "F3", "f4": "F4",
        "f5": "F5", "f6": "F6", "f7": "F7", "f8": "F8", "f9": "F9",
        "f10": "F10", "f11": "F11", "f12": "F12",
        "lshift": "SHIFT", "rshift": "SHIFT", "lctrl": "CTRL", "rctrl": "CTRL",
        "lalt": "ALT", "ralt": "ALT", "caps lock": "BLOQ MAYUS",
        "page up": "AV PAG", "page down": "RE PAG",
    }
    return especiales.get(nombre, nombre.upper())


def color(clave):
    """Devuelve un color del tema actual como tupla RGB."""
    valor = cargar()["colores"].get(clave, COLORES_DEFAULT.get(clave))
    return tuple(valor) if isinstance(valor, (list, tuple)) else COLORES_DEFAULT[clave]


def color_acento():
    return color("acento")


def color_texto():
    return color("texto")


def color_resaltado():
    return color("resaltado")


def color_panel():
    return color("panel")


def color_boton():
    return color("boton")


def aplicar_tema(nombre):
    """Aplica uno de los temas predefinidos."""
    if nombre in TEMAS:
        cargar()["colores"].update({k: tuple(v) for k, v in TEMAS[nombre].items()})
        cargar()["colores"]["tema"] = nombre
        guardar()


def cambiar_color(clave, paso=1):
    """Rota el color indicado por la paleta disponible (para editar el tema)."""
    paleta = [
        (110, 220, 255), (255, 170, 90), (205, 150, 255), (110, 240, 170),
        (255, 215, 0), (255, 110, 140), (255, 255, 255), (120, 140, 180),
        (16, 24, 40), (38, 20, 24), (24, 16, 40), (14, 34, 26), (22, 20, 18),
        (32, 52, 78), (72, 36, 40), (52, 36, 82), (30, 66, 48), (52, 46, 30),
    ]
    if clave not in COLORES_DEFAULT or clave == "tema":
        return
    actual = list(color(clave))
    idx = 0
    while idx < len(paleta) and tuple(paleta[idx]) != tuple(actual):
        idx += 1
    cargar()["colores"][clave] = paleta[(idx + paso) % len(paleta)]
    cargar()["colores"]["tema"] = "Personalizado"
    guardar()


def volumen(clave):
    """Volumen actual (0.0 - 1.0) de efectos o musica."""
    return cargar()["volumenes"].get(clave, DEFAULT["volumenes"].get(clave, 0.6))


def cambiar_volumen(clave, valor):
    """Ajusta un volumen, lo guarda y lo aplica inmediatamente."""
    if clave in ("efectos", "musica"):
        cargar()["volumenes"][clave] = max(0.0, min(1.0, float(valor)))
        guardar()
        aplicar_volumenes()


def cargar_sonido(ruta):
    """Crea un Sound con el volumen de efectos actual y lo registra."""
    candidatos = [ruta]
    try:
        candidatos.append(rutas.ruta(ruta))
    except Exception:
        pass
    sonido = None
    for r in candidatos:
        try:
            if r and os.path.exists(str(r)):
                sonido = pygame.mixer.Sound(str(r))
                break
        except (OSError, pygame.error):
            continue
    if sonido is None:
        # ultimo intento: dejar que pygame resuelva
        try:
            sonido = pygame.mixer.Sound(ruta)
        except (OSError, pygame.error):
            return None
    sonido.set_volume(volumen("efectos"))
    if sonido not in _SONIDOS:
        _SONIDOS.append(sonido)
    return sonido


def aplicar_volumenes():
    """Aplica los volumenes guardados a musica y a todos los sonidos creados."""
    try:
        pygame.mixer.music.set_volume(volumen("musica"))
    except pygame.error:
        pass
    for sonido in _SONIDOS:
        try:
            sonido.set_volume(volumen("efectos"))
        except pygame.error:
            pass


def reproducir(sonido):
    """Reproduce un sonido respetando el volumen configurado."""
    if sonido is None:
        return
    try:
        sonido.set_volume(volumen("efectos"))
        sonido.play()
    except pygame.error:
        pass

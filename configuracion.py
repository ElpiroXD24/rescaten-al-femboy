"""
ARCHIVO: configuracion.py
Constantes globales del juego: dimensiones de pantalla, colores, stats de clases,
y parametros de balance (experiencia, oro, spawn, bosses).
Contiene tambien la funcion cargar_img() para cargar sprites desde assets/.
"""

import pygame, os
import sys

pygame.init()

# ============================================================
# DETECCION DE ANDROID
# ============================================================
# python-for-android define estas marcas. En Android usamos una resolucion
# logica fija de 1280x720 y pygame.SCALED la adapta a la pantalla del movil
# conservando la proporcion (con bandas negras si hace falta).
ES_ANDROID = (hasattr(sys, "getandroidapilevel")
              or "ANDROID_ARGUMENT" in os.environ
              or "P4A_BOOTSTRAP" in os.environ)

# ============================================================
# DIMENSIONES DE PANTALLA (se adaptan al monitor actual)
# ============================================================
if ES_ANDROID:
    info = None
    ANCHO = 1280
    ALTO = 720
else:
    info = pygame.display.Info()
    ANCHO = info.current_w   # Ancho total en pixeles (fullscreen)
    ALTO = info.current_h    # Alto total en pixeles

# ============================================================
# SERVIDOR DE ACTUALIZACIONES
# ============================================================
# URL base de la web que sirve /api/version y /descargas/. Se puede cambiar
# desde el menu Actualizaciones (se guarda en ajustes.json) o con la variable
# de entorno JUEGO_ACTUALIZACIONES. Para LAN usa, por ejemplo:
#   http://192.168.1.50:8000
URL_ACTUALIZACIONES = os.environ.get(
    "JUEGO_ACTUALIZACIONES", "http://127.0.0.1:8000")
# En Android no hay autoactualizacion: la app se instala desde el APK.
COMPROBAR_ACTUALIZACIONES_AL_INICIAR = not ES_ANDROID

# ============================================================
# MUNDO MAS GRANDE QUE LA PANTALLA + CAMARA
# ============================================================
# El mundo (mapa jugable) es mas grande que la ventana. La camara sigue al
# jugador y el HUD permanece fijo en pantalla.
MUNDO_ESCALA = 1.7
MUNDO_ANCHO = int(ANCHO * MUNDO_ESCALA)
MUNDO_ALTO = int(ALTO * MUNDO_ESCALA)
MUNDO_RECT = pygame.Rect(0, 0, MUNDO_ANCHO, MUNDO_ALTO)
# El fondo se mueve a una velocidad ligeramente distinta que las entidades
# para dar sensacion de profundidad (parallax). 1.0 = pegado al mundo.
FONDO_PARALLAX = 0.82

# ============================================================
# PALETA DE COLORES
# ============================================================
BLANCO = (255, 255, 255)
NEGRO = (0, 0, 0)
ROJO = (255, 0, 0)
VERDE = (0, 255, 0)
AZUL = (0, 0, 255)
AMARILLO = (255, 255, 0)
NARANJA = (255, 165, 0)
MORADO = (128, 0, 128)
CYAN = (0, 255, 255)
GRIS = (128, 128, 128)
ROSA = (255, 192, 203)

# ============================================================
# CLASES JUGABLES
# ============================================================
# Cada clase tiene stats base: vida, ataque, defensa, velocidad de movimiento.
# Vampira es desbloqueable con un codigo secreto en los menus.
CLASES = {
    "Guerrera": {"vida": 150, "ataque": 15, "defensa": 5, "vel": 4},
    "Maga":     {"vida": 90,  "ataque": 25, "defensa": 2, "vel": 5},
    "Arquera":  {"vida": 110, "ataque": 18, "defensa": 3, "vel": 6},
    "Tanque":   {"vida": 250, "ataque": 10, "defensa": 8, "vel": 3},
    "Asesina":  {"vida": 80,  "ataque": 30, "defensa": 1, "vel": 8},
    "Vampira":  {"vida": 70, "ataque": 90, "defensa": 40, "vel": 9},
}

# ============================================================
# CONSTANTES DE JUEGO
# ============================================================
FPS = 60                    # Frames por segundo (maximo)
SPAWN_DIST_MIN = 300        # Distancia minima para spawn de enemigos respecto al jugador
EXP_POR_ENEMIGO = 20        # Experiencia ganada por cada enemigo eliminado
EXP_POR_NIVEL = 100         # Experiencia base para subir de nivel (escala 50% por nivel)
ORO_POR_ENEMIGO = 10        # Oro obtenido por enemigo normal
TIEMPO_DESCANSO_BASE = 180  # Frames de descanso entre oleadas (se reduce con el avance)
RETRASO_MENU_NIVEL = 75     # Frames de espera tras acabar la oleada antes del menu de nivel
RESPIRO_POST_MENU = 120     # Frames minimos de descanso despues de cerrar el menu de nivel
OLEADA_ENEMIGOS_BASE = 12   # Enemigos minimos en la oleada 1
OLEADA_ENEMIGOS_POR_OLEADA = 5  # Enemigos extra que se agregan por oleada
BOSS_VIDA_BASE = 250        # Vida base de los jefes (escala con oleada)
BOSS_VIDA_POR_OLEADA = 80   # Vida extra que ganan los jefes por cada oleada
BOSS_TAM = 128              # Tamano en pixeles de los sprites de jefes
TOTAL_DUNGEONS = 20          # Total de oleadas/mazmorras para completar el juego

# ============================================================
# ZONA SEGURA (esquina superior derecha)
# ============================================================
# Area cerrada donde viven las tiendas de mejoras. Los enemigos no pueden
# aparecer ni entrar en ella, asi que funciona como lugar de descanso.
ZONA_SEGURA_ANCHO = min(450, max(330, ANCHO // 4))
ZONA_SEGURA_ALTO = min(340, max(280, ALTO // 3))
# La zona segura vive en la esquina superior derecha DEL MUNDO (no de la
# pantalla), asi que con la camara puede quedar fuera de vista al explorar.
ZONA_SEGURA = pygame.Rect(MUNDO_ANCHO - ZONA_SEGURA_ANCHO - 16, 16,
                          ZONA_SEGURA_ANCHO, ZONA_SEGURA_ALTO)


# Escalado de dificultad: los enemigos ganan vida y danio por oleada
ESCALADO_VIDA_POR_OLEADA = 0.06   # +6% de vida por oleada
ESCALADO_DMG_POR_OLEADA = 0.05    # +5% de danio por oleada

# ============================================================
# DIFICULTADES
# ============================================================
# Cada dificultad modifica de verdad la partida:
# - vida_enemigos / vida_boss: multiplicador de vida de enemigos y jefes.
# - dano_enemigos: multiplicador de TODO el dano recibido por el jugador
#   (contacto, explosiones, acido, proyectiles y habilidades de jefes).
# - vel_enemigos: multiplicador de velocidad de movimiento.
# - cantidad_enemigos: multiplicador de enemigos por oleada.
# - spawn_rate: multiplicador del intervalo de aparicion (menor = mas rapido).
# - oro_mult / exp_mult / puntaje_mult: multiplicadores de recompensas.
# - vidas_extra: vidas adicionales gratis al empezar.
DIFICULTAD_DEFAULT = "normal"

DIFICULTADES = {
    "facil": {
        "nombre": "Fácil",
        "lema": "EXPLORADOR",
        "descripcion": "Menos enemigos, menos dano y una vida extra. Ideal para aprender.",
        "color": (110, 230, 150),
        "vida_enemigos": 0.75,
        "vida_boss": 0.80,
        "dano_enemigos": 0.60,
        "vel_enemigos": 0.88,
        "cantidad_enemigos": 0.70,
        "spawn_rate": 1.30,
        "oro_mult": 0.85,
        "exp_mult": 0.85,
        "puntaje_mult": 0.75,
        "vidas_extra": 1,
        "curacion_mult": 1.15,
        "curacion_vampira_mult": 1.0,
        "dano_vampira_mult": 1.0,
        "defensa_ignorada": 0.0,
    },
    "normal": {
        "nombre": "Normal",
        "lema": "EQUILIBRADO",
        "descripcion": "La experiencia pensada para jugar. Sin ventajas ni castigos.",
        "color": (120, 190, 255),
        "vida_enemigos": 1.00,
        "vida_boss": 1.00,
        "dano_enemigos": 1.00,
        "vel_enemigos": 1.00,
        "cantidad_enemigos": 1.00,
        "spawn_rate": 1.00,
        "oro_mult": 1.00,
        "exp_mult": 1.00,
        "puntaje_mult": 1.00,
        "vidas_extra": 0,
        "curacion_mult": 1.0,
        "curacion_vampira_mult": 1.0,
        "dano_vampira_mult": 1.0,
        "defensa_ignorada": 0.0,
    },
    "dificil": {
        "nombre": "Difícil",
        "lema": "CAZADOR",
        "descripcion": "Mas enemigos, mas rapidos y con mas vida. Recompensas mayores.",
        "color": (255, 200, 80),
        "vida_enemigos": 1.35,
        "vida_boss": 1.35,
        "dano_enemigos": 1.35,
        "vel_enemigos": 1.10,
        "cantidad_enemigos": 1.25,
        "spawn_rate": 0.85,
        "oro_mult": 1.25,
        "exp_mult": 1.20,
        "puntaje_mult": 1.35,
        "vidas_extra": 0,
        "curacion_mult": 0.85,
        "curacion_vampira_mult": 0.85,
        "dano_vampira_mult": 1.10,
        "defensa_ignorada": 0.15,
    },
    "pesadilla": {
        "nombre": "Pesadilla",
        "lema": "LEYENDA",
        "descripcion": ("Oleadas brutales, jefes enormes y una maldicion de "
                        "sangre: la Vampira cura mucho menos y recibe mas dano. "
                        "Solo para veteranos."),
        "color": (255, 90, 110),
        "vida_enemigos": 1.75,
        "vida_boss": 1.80,
        "dano_enemigos": 1.75,
        "vel_enemigos": 1.25,
        "cantidad_enemigos": 1.55,
        "spawn_rate": 0.70,
        "oro_mult": 1.60,
        "exp_mult": 1.50,
        "puntaje_mult": 2.00,
        "vidas_extra": 0,
        "curacion_mult": 0.45,
        "curacion_vampira_mult": 0.55,
        "dano_vampira_mult": 1.35,
        "defensa_ignorada": 0.50,
    },
}

ORDEN_DIFICULTADES = ["facil", "normal", "dificil", "pesadilla"]


def obtener_dificultad(clave):
    """Devuelve la configuracion de una dificultad, con Normal como respaldo."""
    return DIFICULTADES.get(str(clave).lower(), DIFICULTADES[DIFICULTAD_DEFAULT])


RUTA_IMAGENES = "assets/images/"


def cargar_img(nombre, escala):
    """Carga una imagen desde assets/images/, la redimensiona y retorna.
    
    Si el archivo no existe o hay un error, retorna None para que el
    codigo use un fallback de dibujo por rectangulos coloreados.
    """
    try:
        ruta = rutas.ruta(RUTA_IMAGENES, nombre)
        if not os.path.exists(ruta):
            ruta = os.path.join(RUTA_IMAGENES, nombre)
        img = pygame.image.load(ruta).convert_alpha()
        return pygame.transform.scale(img, escala)
    except Exception:
        return None

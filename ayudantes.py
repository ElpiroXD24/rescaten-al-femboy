"""
ARCHIVO: ayudantes.py
Funciones compartidas que centralizan patrones repetidos en main.py:
- Efectos visuales (particulas, anillos, espadas, flechas)
- Manejo de muerte de enemigos (recompensas, division, oleadas)
- Utilidades de direccion y distancia
- Efectos de ultimate burst para cada clase
"""

import math, random, pygame
import preferencias
from configuracion import (ANCHO, ALTO, MUNDO_ANCHO, MUNDO_ALTO,
                           ORO_POR_ENEMIGO, EXP_POR_ENEMIGO)
from enemigos import EnemigoDivisor

# ============================================================
# EFECTOS VISUALES
# ============================================================

def particulas(efectos, cx, cy, count, color, **kw):
    """Crea una explosion de particulas alrededor de un punto central.
    
    Args:
        efectos: lista de efectos (donde se agregan)
        cx, cy: centro de la explosion
        count: numero de particulas
        color: color RGB fijo o tupla (R, G, B)
        **kw: velocidad_min, velocidad_max, timer_min, timer_max, tam_min, tam_max
    """
    vmin = kw.get("vmin", 2); vmax = kw.get("vmax", 6)
    tmin = kw.get("tmin", 15); tmax = kw.get("tmax", 30)
    smin = kw.get("smin", 3); smax = kw.get("smax", 6)
    for _ in range(count):
        ang = random.uniform(0, math.pi * 2)
        vel = random.uniform(vmin, vmax)
        efectos.append({
            "tipo": "particula", "x": cx, "y": cy,
            "dx": math.cos(ang) * vel, "dy": math.sin(ang) * vel,
            "timer": random.randint(tmin, tmax),
            "color": color, "tam": random.randint(smin, smax),
        })


def anillo(efectos, cx, cy, max_r, color, **kw):
    """Crea un anillo expansivo (efecto de onda circular).
    
    Args:
        efectos: lista de efectos
        cx, cy: centro del anillo
        max_r: radio maximo en pixeles
        color: color RGB
        **kw: timer (frames de duracion), ancho (px)
    """
    timer = kw.get("timer", 25)
    ancho = kw.get("ancho", 4)
    efectos.append({
        "tipo": "anillo", "x": cx, "y": cy,
        "timer": timer, "max_r": max_r,
        "color": color, "ancho": ancho,
    })


def espada_efecto(efectos, x, y, dx, dy, timer, color, danio, tam):
    """Agrega un efecto de espada (proyectil visual con colision)."""
    efectos.append({
        "tipo": "espada", "x": x, "y": y,
        "dx": dx, "dy": dy, "timer": timer,
        "color": color, "danio": danio, "tam": tam,
    })


def flecha_efecto(efectos, x, y, dx, dy, timer, color):
    """Agrega un efecto de flecha (linea visual, sin colision)."""
    efectos.append({
        "tipo": "flecha", "x": x, "y": y,
        "dx": dx, "dy": dy, "timer": timer, "color": color,
    })


def burst_ultimate(efectos, cx, cy, color_anillo, color_particula, 
                   ring_max=400, ring_ancho=8, ring_timer=60,
                   particulas_count=50, pvmin=4, pvmax=10,
                   ptmin=25, ptmax=45, psmin=3, psmax=7):
    """Crea el efecto visual de activacion de ultimate: anillo + particulas."""
    anillo(efectos, cx, cy, ring_max, color_anillo,
           timer=ring_timer, ancho=ring_ancho)
    particulas(efectos, cx, cy, particulas_count, color_particula,
               vmin=pvmin, vmax=pvmax, tmin=ptmin, tmax=ptmax,
               smin=psmin, smax=psmax)


# ============================================================
# MANEJO DE MUERTE DE ENEMIGOS (patron repetido ~15 veces en main.py)
# ============================================================

def matar_enemigo(enemigo, enemigos, jugador, waves, efectos, carga_ulti=0):
    """Elimina un enemigo: recompensas, division, oleada y efecto visual.
    
    Centraliza el bloque de ~12 lineas que aparecia repetido en cada
    habilidad/ult/bala que puede matar enemigos.
    
    Args:
        carga_ulti: ganancia de barra ultimate (0 = no aplicar, 
                    positivo = forzar ese valor)
    """
    if enemigo.vida > 0:
        return  # No esta muerto, no procesar

    # Division: el EnemigoDivisor crea 2 copias mas pequenas
    if isinstance(enemigo, EnemigoDivisor):
        enemigo.dividir(enemigos)

    # Recompensas base, ajustadas por la dificultad elegida y por el bono
    # temporal de oro que se obtiene al completar Pesadilla.
    mult_oro = getattr(jugador, "oro_mult", 1.0)
    if getattr(jugador, "bonus_oro_activo", False):
        mult_oro *= getattr(jugador, "bonus_oro_mult", 1.0)
    mult_puntaje = getattr(jugador, "puntaje_mult", 1.0)
    mult_exp = getattr(jugador, "exp_mult", 1.0)
    jugador.oro += int(round(ORO_POR_ENEMIGO * mult_oro))
    jugador.score += int(round(enemigo.puntaje * mult_puntaje))
    jugador.enemigos_eliminados += 1
    waves.enemigo_muerto()

    # Recompensas extra por boss
    if enemigo.tipo == "boss":
        waves.boss_muerto()
        jugador.oro += int(round(50 * mult_oro))
        jugador.score += int(round(200 * mult_puntaje))

    # Experiencia
    jugador.ganar_exp(int(round(EXP_POR_ENEMIGO * mult_exp)))

    # Barra de ultimate (si se especifica para este contexto)
    if carga_ulti > 0:
        jugador.ultimate_bar = min(jugador.ultimate_max, 
                                   jugador.ultimate_bar + carga_ulti)

    # Particulas de muerte (efecto visual sutil)
    particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 6,
               (255, 100, 50), vmin=1, vmax=3, tmin=8, tmax=16,
               smin=2, smax=4)

    # Remover de la lista de enemigos activos
    enemigos.remove(enemigo)


# ============================================================
# UTILIDADES DE DIRECCION Y DISTANCIA
# ============================================================

def direccion_teclas():
    """Retorna (dx, dy) normalizado segun WASD/flechas presionadas.
    
    Si no hay direccion, retorna (0, -1) (arriba por defecto).
    Normaliza la diagonal para que no sea mas rapida.
    """
    t = pygame.key.get_pressed()
    dx = dy = 0
    if preferencias.presionada(t, "arriba") or preferencias.presionada(t, "arriba_alt"): dy -= 1
    if preferencias.presionada(t, "abajo") or preferencias.presionada(t, "abajo_alt"): dy += 1
    if preferencias.presionada(t, "izquierda") or preferencias.presionada(t, "izquierda_alt"): dx -= 1
    if preferencias.presionada(t, "derecha") or preferencias.presionada(t, "derecha_alt"): dx += 1
    if dx == 0 and dy == 0:
        dy = -1  # Arriba por defecto
    d = math.hypot(dx, dy)
    return dx / d, dy / d


def enemigo_mas_cercano(enemigos, x, y):
    """Retorna el enemigo mas cercano a (x, y), o None si no hay."""
    mejor = None
    menor_d = float("inf")
    for e in enemigos:
        d = math.hypot(e.rect.centerx - x, e.rect.centery - y)
        if d < menor_d:
            menor_d = d
            mejor = e
    return mejor


def enemigos_en_rango(enemigos, x, y, radio):
    """Retorna lista de enemigos dentro del radio desde (x, y)."""
    return [
        e for e in enemigos
        if math.hypot(e.rect.centerx - x, e.rect.centery - y) < radio
    ]


# ============================================================
# EFECTOS DE ULTIMATE POR CLASE
# ============================================================

def burst_guerrera(efectos, cx, cy, color=(255, 200, 50)):
    """Burst de activacion de ultimate de Guerrera: espadas + anillo.

    Las espadas caen sobre la vista actual del jugador, por lo que se generan
    en coordenadas del mundo alrededor de (cx, cy).
    """
    for _ in range(30):
        sx = cx + random.randint(-ANCHO // 2 + 50, ANCHO // 2 - 50)
        sy = cy - ALTO // 2 - random.randint(0, 120)
        sx = max(20, min(MUNDO_ANCHO - 20, sx))
        sy = max(20, min(MUNDO_ALTO - 20, sy))
        espada_efecto(efectos, sx, sy, 0, random.uniform(5, 10),
                      60 + random.randint(0, 30), color, 0, random.randint(4, 7))
    particulas(efectos, cx, cy, 50, (255, random.randint(150, 255), random.randint(50, 100)),
               vmin=4, vmax=10, tmin=25, tmax=45, smin=3, smax=7)


def burst_vampira(efectos, cx, cy):
    """Burst de Frenesi de Sangre: particulas rojas/violetas."""
    particulas(efectos, cx, cy, 80, (180, 10, 60), vmin=4, vmax=12,
               tmin=30, tmax=50, smin=3, smax=8)
    for _ in range(15):
        ang = random.uniform(0, math.pi * 2)
        r = random.randint(50, 250)
        efectos.append({
            "tipo": "particula",
            "x": cx + math.cos(ang) * r, "y": cy + math.sin(ang) * r,
            "dx": math.cos(ang) * -2, "dy": math.sin(ang) * -2,
            "timer": random.randint(15, 30),
            "color": (180, 10, 60), "tam": random.randint(4, 7),
        })


def burst_asesina(efectos, cx, cy):
    """Burst de Danza Mortal."""
    particulas(efectos, cx, cy, 40, (120, 0, 80), vmin=3, vmax=9,
               tmin=20, tmax=35, smin=3, smax=7)


def burst_maga(efectos, cx, cy):
    """Burst de Tormenta Arcana."""
    particulas(efectos, cx, cy, 60, (100, 100, 255), vmin=4, vmax=10,
               tmin=25, tmax=45, smin=3, smax=7)


def burst_arquera(efectos, cx, cy):
    """Burst de Lluvia Celestial."""
    particulas(efectos, cx, cy, 50, (100, 255, 100), vmin=4, vmax=10,
               tmin=25, tmax=45, smin=3, smax=7)


def burst_tanque(efectos, cx, cy):
    """Burst de Muro Inquebrantable."""
    particulas(efectos, cx, cy, 50, (180, 150, 80), vmin=4, vmax=10,
               tmin=25, tmax=45, smin=3, smax=7)

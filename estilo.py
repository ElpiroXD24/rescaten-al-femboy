"""
ARCHIVO: estilo.py
Utilidades visuales compartidas por todos los menus: tipografia moderna,
textos con sombra, paneles, botones, barras y titulos decorados.
"""

import math
import random

import pygame
import preferencias
import configuracion

_FUENTES = {}
_RUTA_FUENTE = None
_RUTA_FUENTE_NEGRITA = None


def _ruta_fuente(negrita=False):
    """Busca una fuente bonita del sistema y la reutiliza."""
    global _RUTA_FUENTE, _RUTA_FUENTE_NEGRITA
    # En Android no hay fontconfig/fc-list (pygame.sysfont falla con PermissionError).
    if getattr(configuracion, "ES_ANDROID", False):
        return None
    if negrita:
        if _RUTA_FUENTE_NEGRITA is None:
            try:
                _RUTA_FUENTE_NEGRITA = (
                    pygame.font.match_font("segoeui", bold=True)
                    or pygame.font.match_font("verdana", bold=True)
                    or pygame.font.match_font("tahoma", bold=True)
                    or pygame.font.match_font("arial", bold=True)
                    or pygame.font.get_default_font()
                )
            except Exception:
                _RUTA_FUENTE_NEGRITA = None
        return _RUTA_FUENTE_NEGRITA
    if _RUTA_FUENTE is None:
        try:
            _RUTA_FUENTE = (
                pygame.font.match_font("segoeui")
                or pygame.font.match_font("verdana")
                or pygame.font.match_font("tahoma")
                or pygame.font.match_font("arial")
                or pygame.font.get_default_font()
            )
        except Exception:
            _RUTA_FUENTE = None
    return _RUTA_FUENTE


def fuente(tamano, negrita=False):
    """Devuelve una fuente cacheada del sistema."""
    clave = (int(tamano), bool(negrita))
    if clave not in _FUENTES:
        ruta = None
        try:
            ruta = _ruta_fuente(negrita)
        except Exception:
            ruta = None
        try:
            _FUENTES[clave] = pygame.font.Font(ruta, int(tamano))
        except Exception:
            # Fallback seguro (no usa fc-list/sysfont).
            _FUENTES[clave] = pygame.font.Font(None, int(tamano))
    return _FUENTES[clave]


def texto(superficie, cadena, x, y, tam=26, color=None, sombra=True,
          centrado=False, negrita=False, fuente_propia=None):
    """Dibuja texto con sombra suave. Retorna el rectangulo dibujado."""
    color = color or preferencias.color_texto()
    f = fuente_propia or fuente(tam, negrita)
    img = f.render(str(cadena), True, color)
    if centrado:
        x -= img.get_width() // 2
    r = img.get_rect(topleft=(int(x), int(y)))
    if sombra:
        som = f.render(str(cadena), True, (0, 0, 0))
        superficie.blit(som, (r.x + 2, r.y + 2))
    superficie.blit(img, r)
    return r


def texto_centrado(superficie, cadena, y, tam=26, color=None, **kw):
    """Texto centrado horizontalmente en la pantalla."""
    ancho, _ = superficie.get_size()
    return texto(superficie, cadena, ancho // 2, y, tam=tam, color=color,
                 centrado=True, **kw)


# ============================================================
# ANIMACIONES Y PARTICULAS DE INTERFAZ
# ============================================================
def suavizar(progreso):
    """Curva de salida suave (ease-out) para animaciones de 0 a 1."""
    p = max(0.0, min(1.0, float(progreso)))
    return 1.0 - (1.0 - p) ** 3


def escala_color(color, factor):
    """Multiplica un color para simular un desvanecido sin usar alpha."""
    factor = max(0.0, min(1.0, float(factor)))
    return tuple(int(max(0, min(255, c * factor))) for c in color)


def _con_alpha(img, alpha):
    """Devuelve una copia de la superficie con su alpha multiplicado."""
    img = img.copy()
    img.fill((255, 255, 255, max(0, min(255, int(alpha)))),
             special_flags=pygame.BLEND_RGBA_MULT)
    return img


def con_alpha(img, alpha):
    """Version publica de :func:`_con_alpha` para otras pantallas."""
    return _con_alpha(img, alpha)


ANIMACIONES = ("fade", "rise", "slide", "wipe", "scale", "typewriter", "glow")

# Cada pantalla usa una animacion de entrada propia para sus botones y opciones.
# Asi el menu principal mantiene una animacion uniforme y cada apartado se
# siente distinto al entrar.
ANIM_PANTALLAS = {
    "principal": "rise",
    "records": "slide",
    "teclas": "wipe",
    "ajustes": "zoom",
    "cambiar_teclas": "rise",
    "colores": "slide",
    "volumen": "fade",
    "creditos": "fade",
    "habilidades": "glow",
    "clases": "wipe",
    "dificultad": "scale",
    "slots": "rise",
    "pausa": "zoom",
    "gameover": "slide",
    "nivel": "scale",
    "victoria": "glow",
    "tienda": "rise",
    "intro": "typewriter",
    "aviso": "fade",
    "cuenta": "rise",
    "recompensa": "scale",
}


def anim_pantalla(clave):
    """Devuelve la animacion asignada a una pantalla (con respaldo)."""
    return ANIM_PANTALLAS.get(clave, "rise")


def texto_animado(superficie, cadena, x, y, progreso=1.0, tipo="fade",
                  tam=26, color=None, negrita=False, centrado=False,
                  fuente_propia=None, sombra=True, direccion=1):
    """Dibuja texto con una animacion de entrada distinta segun ``tipo``.

    Tipos disponibles:
        fade       -> aparece con desvanecido.
        rise       -> sube mientras aparece.
        slide      -> entra deslizandose desde un lado.
        wipe       -> se revela de izquierda a derecha (barrido).
        scale      -> aparece con un pequeno zoom.
        typewriter -> se escribe letra a letra.
        glow       -> aparece con un halo pulsante.

    Retorna el rectangulo ocupado por el texto dibujado.
    """
    color = color or preferencias.color_texto()
    f = fuente_propia or fuente(tam, negrita)
    cadena = str(cadena)
    p = max(0.0, min(1.0, float(progreso)))
    pe = suavizar(p)

    if tipo == "typewriter":
        cadena = cadena[:max(0, int(round(len(cadena) * p)))]
        if not cadena:
            return pygame.Rect(int(x), int(y), 0, 0)

    img = f.render(cadena, True, color)
    sombra_img = f.render(cadena, True, (0, 0, 0)) if sombra else None
    w, h = img.get_size()

    px = int(x) - (w // 2 if centrado else 0)
    py = int(y)

    if tipo == "slide":
        signo = 1 if direccion >= 0 else -1
        px -= signo * int(90 * (1 - pe))
    elif tipo == "rise":
        py += int(60 * (1 - pe))
    elif tipo == "scale":
        esc = 0.60 + 0.40 * pe
        nw, nh = max(1, int(w * esc)), max(1, int(h * esc))
        img = pygame.transform.smoothscale(img, (nw, nh))
        if sombra_img is not None:
            sombra_img = pygame.transform.smoothscale(sombra_img, (nw, nh))
        w, h = nw, nh
        px = int(x) - (w // 2 if centrado else 0)
    elif tipo == "glow":
        pulso = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.006)
        gw, gh = max(1, int(w * 1.25)), max(1, int(h * 1.7))
        halo = pygame.transform.smoothscale(img, (gw, gh))
        halo = _con_alpha(halo, (45 + 70 * pulso) * pe)
        hx = int(x) - (gw // 2 if centrado else 0)
        superficie.blit(halo, (hx, py - (gh - h) // 2))
    elif tipo == "wipe":
        corte = max(0, min(w, int(w * pe)))
        if corte <= 0:
            return pygame.Rect(px, py, 0, h)
        img = img.subsurface((0, 0, corte, h)).copy()
        if sombra_img is not None:
            sombra_img = sombra_img.subsurface((0, 0, corte, h)).copy()
        w = corte

    alpha = int(255 * pe)
    if sombra_img is not None:
        superficie.blit(_con_alpha(sombra_img, alpha), (px + 2, py + 2))
    superficie.blit(_con_alpha(img, alpha), (px, py))
    return pygame.Rect(px, py, w, h)


def texto_animado_centrado(superficie, cadena, y, progreso=1.0, tipo="fade",
                           **kw):
    """Version centrada horizontalmente de :func:`texto_animado`."""
    ancho, _ = superficie.get_size()
    return texto_animado(superficie, cadena, ancho // 2, y, progreso=progreso,
                         tipo=tipo, centrado=True, **kw)


def barrido_seleccion(superficie, rect, tiempo_ms, color=None, velocidad=0.35,
                      ancho_banda=None):
    """Dibuja un brillo diagonal que recorre la opcion seleccionada."""
    rect = pygame.Rect(rect)
    if rect.width <= 0 or rect.height <= 0:
        return
    color = color or preferencias.color_acento()
    if ancho_banda is None:
        ancho_banda = max(50, rect.width // 3)
    fase = (tiempo_ms * velocidad / 1000.0) % 1.0
    x = int(rect.x - ancho_banda + (rect.width + ancho_banda * 2) * fase)
    banda = pygame.Surface((ancho_banda, rect.height), pygame.SRCALPHA)
    medio = ancho_banda / 2.0
    for i in range(ancho_banda):
        a = int(85 * max(0.0, 1 - abs(i - medio) / medio))
        pygame.draw.line(banda, (*color, a), (i, 0), (i, rect.height))
    clip_previo = superficie.get_clip()
    superficie.set_clip(rect)
    superficie.blit(banda, (x, rect.y))
    superficie.set_clip(clip_previo)


class ParticulasAmbiente:
    """Sistema ligero de particulas para dar vida a los menus.

    Sirve para brasas que suben, luciernagas que flotan, estrellas que titilan,
    etc. Se actualiza una vez por frame y se dibuja en una sola capa.
    """

    def __init__(self, cantidad=40, colores=None, velocidad=0.7, tam=(1, 3),
                 subir=True, titilar=True, area=None):
        self.colores = colores or ((255, 190, 110), (255, 120, 90), (255, 230, 160))
        self.velocidad = velocidad
        self.tam = tam
        self.subir = subir
        self.titilar = titilar
        self.area = area
        self.particulas = [self._nueva() for _ in range(cantidad)]

    def _dimensiones(self):
        if self.area:
            return self.area
        sup = pygame.display.get_surface()
        return sup.get_size() if sup else (800, 600)

    def _nueva(self, abajo=False):
        ancho, alto = self._dimensiones()
        x = random.uniform(0, ancho)
        y = random.uniform(0, alto)
        if abajo:
            y = alto + random.uniform(0, 40)
        vel = random.uniform(0.25, 1.0) * self.velocidad
        vy = -vel if self.subir else vel
        return {
            "x": x, "y": y,
            "vx": random.uniform(-0.25, 0.25),
            "vy": vy,
            "r": random.randint(self.tam[0], self.tam[1]),
            "color": random.choice(self.colores),
            "fase": random.uniform(0, math.tau),
            "deriva": random.uniform(0.4, 1.4),
        }

    def actualizar(self, multiplicador=1.0):
        ancho, alto = self._dimensiones()
        t = pygame.time.get_ticks() * 0.001
        for p in self.particulas:
            p["x"] += (p["vx"] + math.sin(t * p["deriva"] + p["fase"]) * 0.2) * multiplicador
            p["y"] += p["vy"] * multiplicador
            if self.subir and p["y"] < -8:
                p.update(self._nueva(abajo=True))
            elif not self.subir and p["y"] > alto + 8:
                p.update(self._nueva(abajo=False))
            if p["x"] < -8:
                p["x"] = ancho + 8
            elif p["x"] > ancho + 8:
                p["x"] = -8

    def dibujar(self, pantalla):
        """Dibuja todas las particulas en una sola banda horizontal.

        La capa solo cubre el alto donde hay particulas para no gastar
        tiempo limpiando una superficie del tamano completo de la pantalla.
        """
        if not self.particulas:
            return
        ancho, alto = pantalla.get_size()
        ys = [p["y"] for p in self.particulas]
        r_max = max(p["r"] for p in self.particulas) + 2
        y0 = max(0, int(min(ys)) - r_max)
        y1 = min(alto, int(max(ys)) + r_max)
        if y1 <= y0:
            return
        alto_banda = y1 - y0
        if (getattr(self, "_capa", None) is None
                or self._capa.get_size() != (ancho, alto_banda)):
            self._capa = pygame.Surface((ancho, alto_banda), pygame.SRCALPHA)
        capa = self._capa
        capa.fill((0, 0, 0, 0))
        t = pygame.time.get_ticks() * 0.003
        for p in self.particulas:
            a = 255
            if self.titilar:
                a = int(110 + 120 * (0.5 + 0.5 * math.sin(t + p["fase"])))
            pygame.draw.circle(capa, (*p["color"], max(0, min(255, a))),
                               (int(p["x"]), int(p["y"]) - y0), p["r"])
        pantalla.blit(capa, (0, y0))



# ------------------------------------------------------------
# Ayudantes de entrada escalonada
# ------------------------------------------------------------
def progreso_entrada(inicio_ms, retraso_ms=0, duracion_ms=520, tiempo_ms=None):
    """Progreso de 0 a 1 para una entrada escalonada por tiempo."""
    t = pygame.time.get_ticks() if tiempo_ms is None else tiempo_ms
    transcurrido = max(0.0, float(t - (inicio_ms + retraso_ms)))
    return min(1.0, transcurrido / max(1.0, float(duracion_ms)))


def tono_animado(progreso, color, desde=(80, 80, 80)):
    """Interpola un color mientras el texto entra en escena."""
    p = suavizar(progreso)
    return tuple(int(desde[i] + (color[i] - desde[i]) * p) for i in range(3))


def linea_animada(superficie, cadena, x, y, progreso=1.0, tipo="fade",
                  tam=26, color=None, negrita=False, fuente_propia=None,
                  sombra=True):
    """Texto con animacion de entrada alineado a la izquierda con x fijo.

    A diferencia de :func:`texto_animado`, aqui ``x`` siempre es el borde
    izquierdo del texto, incluso cuando se usa un barrido.
    """
    return texto_animado(superficie, cadena, x, y, progreso=progreso,
                         tipo=tipo, tam=tam, color=color, negrita=negrita,
                         centrado=False, fuente_propia=fuente_propia,
                         sombra=sombra)


def boton_animado(superficie, rect, etiqueta, activo=False, hover=False,
                  tam=28, progreso=1.0, tipo="slide", direccion=-1,
                  color=None, icono="", radio=14):
    """Boton con entrada animada; el rect de colision no se mueve.

    El rect original sigue siendo el hitbox real, pero se dibuja desplazado,
    escalado o desvanecido segun ``tipo``. Devuelve el rect final.
    """
    rect = pygame.Rect(rect)
    p = max(0.0, min(1.0, float(progreso)))
    pe = suavizar(p)
    if p <= 0.0:
        return rect

    if tipo == "slide":
        signo = -1 if direccion < 0 else 1
        destino = rect.move(int(signo * 110 * (1 - pe)), 0)
    elif tipo == "rise":
        destino = rect.move(0, int(55 * (1 - pe)))
    elif tipo == "zoom":
        esc = 0.72 + 0.28 * pe
        destino = pygame.Rect(0, 0, max(2, int(rect.width * esc)),
                              max(2, int(rect.height * esc)))
        destino.center = rect.center
    else:
        destino = rect

    if tipo in ("fade", "wipe", "typewriter", "glow", "zoom"):
        capa = pygame.Surface(destino.size, pygame.SRCALPHA)
        local = pygame.Rect(0, 0, destino.width, destino.height)
        boton(capa, local, etiqueta, activo=activo, hover=hover, tam=tam,
              color=color, icono=icono, radio=radio)
        if tipo == "wipe":
            corte = int(destino.width * pe)
            if corte <= 0:
                return rect
            capa = capa.subsurface((0, 0, corte, destino.height)).copy()
        superficie.blit(_con_alpha(capa, int(255 * pe)), destino.topleft)
    else:
        boton(superficie, destino, etiqueta, activo=activo, hover=hover,
              tam=tam, color=color, icono=icono, radio=radio)
    return rect


def overlay(superficie, alpha=175):
    """Oscurece la pantalla con una capa semitransparente."""
    capa = pygame.Surface(superficie.get_size(), pygame.SRCALPHA)
    capa.fill((4, 6, 12, alpha))
    superficie.blit(capa, (0, 0))


def panel(superficie, rect, borde=None, fondo=None, radio=18, sombra=True, ancho=2):
    """Dibuja un panel redondeado con borde y sombra."""
    rect = pygame.Rect(rect)
    borde = borde or preferencias.color_acento()
    fondo = fondo or preferencias.color_panel()
    if sombra:
        pygame.draw.rect(superficie, (0, 0, 0), rect.move(5, 6), border_radius=radio)
    pygame.draw.rect(superficie, fondo, rect, border_radius=radio)
    pygame.draw.rect(superficie, borde, rect, ancho, border_radius=radio)
    # Brillo superior para dar sensacion de profundidad
    brillo = pygame.Rect(rect.x + ancho + 2, rect.y + ancho + 2,
                         max(0, rect.width - 2 * ancho - 4), 2)
    if brillo.width:
        pygame.draw.rect(superficie, (*borde,), brillo, border_radius=2)
    return rect


def texto_ajustado(superficie, cadena, rect, tam=28, color=None, negrita=False,
                   centrar=True, padding_x=20, padding_y=7):
    """Dibuja texto encogiendo la fuente hasta que quepa dentro del rectangulo.

    Evita que las etiquetas de los botones se salgan de su recuadro, tanto a lo
    ancho como a lo alto. Devuelve la fuente usada.
    """
    rect = pygame.Rect(rect)
    color = color or preferencias.color_texto()
    cadena = str(cadena)
    max_ancho = max(20, rect.width - padding_x * 2)
    max_alto = max(14, rect.height - padding_y * 2)
    tam = max(12, int(tam))
    f = fuente(tam, negrita)
    while tam > 12:
        ancho, alto = f.size(cadena)
        if ancho <= max_ancho and alto <= max_alto:
            break
        tam -= 1
        f = fuente(tam, negrita)

    img = f.render(cadena, True, color)
    if centrar:
        pos = img.get_rect(center=rect.center)
    else:
        pos = img.get_rect(midleft=(rect.x + padding_x, rect.centery))
    sombra = f.render(cadena, True, (0, 0, 0))
    superficie.blit(sombra, pos.move(2, 2))
    superficie.blit(img, pos)
    return f


def boton(superficie, rect, etiqueta, activo=False, hover=False, tam=28,
          color=None, icono="", centrar=True, radio=14):
    """Dibuja un boton redondeado. El texto siempre queda dentro del recuadro."""
    rect = pygame.Rect(rect)
    acento = color or preferencias.color_acento()
    base = preferencias.color_boton()
    if activo:
        fondo = preferencias.color_resaltado()
        borde = acento
    elif hover:
        fondo = tuple(min(255, c + 22) for c in base)
        borde = tuple(min(255, c + 35) for c in acento)
    else:
        fondo = base
        borde = tuple(max(0, c - 25) for c in acento)

    pygame.draw.rect(superficie, (0, 0, 0), rect.move(3, 4), border_radius=radio)
    pygame.draw.rect(superficie, fondo, rect, border_radius=radio)
    pygame.draw.rect(superficie, borde, rect, 2 if activo or hover else 1, border_radius=radio)
    # Franja lateral de acento
    pygame.draw.rect(superficie, acento, (rect.x + 3, rect.y + 8, 4, max(0, rect.height - 16)),
                     border_radius=2)

    txt = f"{icono}  {etiqueta}" if icono else etiqueta
    color_txt = preferencias.color_texto() if activo else tuple(
        min(255, c + 40) for c in preferencias.color_texto())
    texto_ajustado(superficie, txt, rect, tam=tam, color=color_txt,
                   negrita=activo, centrar=centrar)
    return rect


def titulo(superficie, cadena, y=28, tam=58, color=None, ancho=None,
           progreso=None, tipo="glow", fuente_propia=None):
    """Titulo centrado con una linea decorativa que crece al entrar.

    Si ``progreso`` es None se dibuja de inmediato (compatibilidad con las
    pantallas que aun no lo usan). ``tipo`` controla la animacion del texto.
    """
    ancho_pantalla, _ = superficie.get_size()
    color = color or preferencias.color_acento()
    cadena = str(cadena)
    f = fuente_propia or fuente(tam, True)

    # Se permiten saltos de linea explicitos en los titulos largos
    lineas = cadena.split("\n") if "\n" in cadena else [cadena]
    if progreso is None:
        for i, linea in enumerate(lineas):
            texto_centrado(superficie, linea, y + i * (tam + 6), tam=tam,
                           color=color, negrita=True, fuente_propia=f)
        pe = 1.0
    else:
        pe = suavizar(progreso)
        for i, linea in enumerate(lineas):
            propio = max(0.0, min(1.0, (progreso - i * 0.18) / max(0.01, 1 - i * 0.18)))
            texto_animado_centrado(superficie, linea, y + i * (tam + 6),
                                   progreso=propio, tipo=tipo, tam=tam,
                                   color=tono_animado(propio, color),
                                   negrita=True, fuente_propia=f)

    alto_txt = len(lineas) * (tam + 6)
    w = ancho or min(620, max(240, len(max(lineas, key=len)) * (tam // 2)))
    x = ancho_pantalla // 2 - w // 2
    ly = y + alto_txt + 6
    # La linea decorativa crece desde el centro hacia los lados
    w_actual = int(w * pe)
    if w_actual > 0:
        lx = ancho_pantalla // 2 - w_actual // 2
        pygame.draw.line(superficie, color, (lx, ly), (lx + w_actual, ly), 2)
        if pe > 0.85:
            for px in (lx, lx + w_actual):
                pygame.draw.circle(superficie, color, (px, ly), 4)
    return ly


def boton_volver(superficie, f=None, etiqueta="ESC  Volver", y=None,
                 progreso=1.0, tipo="fade"):
    """Boton de volver abajo a la izquierda. Retorna su rectangulo.

    ``progreso`` y ``tipo`` permiten animar su entrada sin mover el hitbox.
    """
    ancho_pantalla, alto_pantalla = superficie.get_size()
    f = f or fuente(22)
    w = f.size(etiqueta)[0] + 44
    r = pygame.Rect(28, y if y is not None else alto_pantalla - 64, w, 42)
    hover = r.collidepoint(pygame.mouse.get_pos())
    if progreso < 1.0:
        boton_animado(superficie, r, etiqueta, hover=hover, tam=22,
                      progreso=progreso, tipo=tipo, radio=12)
    else:
        boton(superficie, r, etiqueta, hover=hover, tam=22, radio=12)
    return r


def barra(superficie, rect, valor, color=None, etiqueta=None):
    """Barra de progreso redondeada con porcentaje opcional."""
    rect = pygame.Rect(rect)
    color = color or preferencias.color_acento()
    pygame.draw.rect(superficie, (10, 12, 20), rect, border_radius=10)
    pygame.draw.rect(superficie, tuple(max(0, c - 60) for c in color), rect, 1, border_radius=10)
    relleno = pygame.Rect(rect.x + 3, rect.y + 3,
                          max(0, int((rect.width - 6) * max(0.0, min(1.0, valor)))),
                          rect.height - 6)
    if relleno.width:
        pygame.draw.rect(superficie, color, relleno, border_radius=8)
    if etiqueta:
        texto(superficie, etiqueta, rect.centerx, rect.y - 26, tam=22,
              color=color, centrado=True, negrita=True)
    return rect


def es_clic(evento, rect):
    """True si el evento es un clic izquierdo dentro del rectangulo."""
    return (evento.type == pygame.MOUSEBUTTONDOWN and evento.button == 1
            and pygame.Rect(rect).collidepoint(evento.pos))


def hover(rect):
    """True si el mouse esta sobre el rectangulo."""
    return pygame.Rect(rect).collidepoint(pygame.mouse.get_pos())


def _dibujar_flecha(superficie, rect, direccion, hover=False):
    """Dibuja la flecha base en la superficie indicada."""
    rect = pygame.Rect(rect)
    color = preferencias.color_acento()
    pygame.draw.rect(superficie, (25, 28, 40), rect, border_radius=10)
    pygame.draw.rect(superficie, color if hover else tuple(max(0, c - 40) for c in color),
                     rect, 2, border_radius=10)
    cx, cy = rect.center
    if direccion == "izq":
        puntos = [(cx + 6, cy - 11), (cx - 6, cy), (cx + 6, cy + 11)]
    else:
        puntos = [(cx - 6, cy - 11), (cx + 6, cy), (cx - 6, cy + 11)]
    pygame.draw.polygon(superficie, color, puntos)
    return rect


def flecha(superficie, rect, direccion, hover=False, progreso=1.0, tipo="fade"):
    """Boton pequeno con una flecha. direccion: 'izq' o 'der'.

    Admite una animacion de entrada (``progreso``/``tipo``) manteniendo el
    rectangulo original como hitbox.
    """
    rect = pygame.Rect(rect)
    p = max(0.0, min(1.0, float(progreso)))
    if p >= 1.0:
        return _dibujar_flecha(superficie, rect, direccion, hover)
    if p <= 0.0:
        return rect
    pe = suavizar(p)
    capa = pygame.Surface((max(1, rect.width), max(1, rect.height)),
                          pygame.SRCALPHA)
    _dibujar_flecha(capa, pygame.Rect(0, 0, rect.width, rect.height),
                    direccion, hover)
    destino = rect.copy()
    if tipo == "slide":
        signo = -1 if direccion == "izq" else 1
        destino.x += int(signo * 30 * (1 - pe))
    elif tipo == "rise":
        destino.y += int(24 * (1 - pe))
    elif tipo == "zoom":
        esc = 0.60 + 0.40 * pe
        destino = pygame.Rect(0, 0, max(2, int(rect.width * esc)),
                              max(2, int(rect.height * esc)))
        destino.center = rect.center
        capa = pygame.transform.smoothscale(capa, destino.size)
    elif tipo == "wipe":
        corte = max(1, int(rect.width * pe))
        capa = capa.subsurface((0, 0, corte, rect.height)).copy()
        destino.width = corte
    superficie.blit(_con_alpha(capa, int(255 * pe)), destino.topleft)
    return rect

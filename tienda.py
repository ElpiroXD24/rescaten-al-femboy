"""
ARCHIVO: tienda.py
Sistema de tiendas NPC que aparecen en el mapa durante el juego.
Cada tienda ofrece mejoras comprables con oro, que aumentan de precio
con cada nivel adquirido. Las tiendas solo son interactuables
durante los periodos de descanso entre oleadas.
"""

import pygame
import preferencias
import estilo
from configuracion import ANCHO, ALTO, ZONA_SEGURA, cargar_img

# Cargar sonido de compra (respeta el volumen de efectos configurado)
SONIDO_COMPRA = preferencias.cargar_sonido("assets/audio/dinero_gastado.mp3")


class Tienda:
    """NPC de tienda que ofrece mejoras comprables con oro.
    
    Cada tienda tiene un nombre, posicion en el mapa, color y lista de mejoras.
    El jugador puede comprar mejoras cuando esta cerca y tiene suficiente oro.
    Los precios aumentan 50% con cada compra.
    """

    def __init__(self, nombre, x, y, color, img_file=None):
        """Inicializa una tienda en una posicion del mapa.
        
        Args:
            nombre: Nombre visible de la tienda
            x, y: Posicion en el mapa
            color: Color del rectangulo (fallback si no hay imagen)
            img_file: Nombre del archivo de imagen del NPC
        """
        self.nombre = nombre
        self.rect = pygame.Rect(x, y, 50, 50)
        self.color = color
        self.mejoras = []              # Lista de mejoras disponibles
        self.indice_seleccionado = 0   # Indice de mejora seleccionada
        self.img = cargar_img(img_file, (50, 50)) if img_file else None
        # Control de la animacion de entrada del menu de la tienda
        self._menu_inicio = 0
        self._menu_ultimo = 0

    def agregar_mejora(self, nombre, costo, desc, aplicar):
        """Agrega una mejora comprable a la tienda.
        
        Args:
            nombre: Nombre de la mejora
            costo: Precio inicial en oro
            desc: Descripcion corta (ej: "+5 ATQ")
            aplicar: Funcion que recibe al jugador y aplica la mejora
        """
        self.mejoras.append({
            "nombre": nombre, "costo": costo, "desc": desc,
            "aplicar": aplicar, "nivel": 0, "max_nivel": 5,
        })

    def comprar(self, jugador, idx, font):
        """Intenta comprar la mejora en el indice dado.
        
        Retorna:
            "OK" si se compro exitosamente
            "MAX" si ya alcanzo el nivel maximo
            "NO_ORO" si no tiene suficiente oro
            None si el indice es invalido
        """
        if idx < 0 or idx >= len(self.mejoras):
            return None
        m = self.mejoras[idx]
        if m["nivel"] >= m["max_nivel"]:
            return "MAX"
        if jugador.oro < m["costo"]:
            return "NO_ORO"
        jugador.oro -= m["costo"]
        m["aplicar"](jugador)
        m["nivel"] += 1
        m["costo"] = int(m["costo"] * 1.5)
        if SONIDO_COMPRA: SONIDO_COMPRA.play()
        return "OK"

    def dibujar(self, pantalla, font, camara=None):
        """Dibuja el icono de la tienda en el mapa (sprite o rectangulo)."""
        ox = camara.ix if camara is not None else 0
        oy = camara.iy if camara is not None else 0
        r = self.rect.move(-ox, -oy)
        # Halo suave para que cada tienda resalte dentro de la zona segura
        halo = pygame.Surface((r.width + 18, r.height + 18), pygame.SRCALPHA)
        pygame.draw.circle(halo, (*self.color, 60), (halo.get_width() // 2, halo.get_height() // 2),
                           halo.get_width() // 2)
        pantalla.blit(halo, (r.x - 9, r.y - 9))
        if self.img:
            pantalla.blit(self.img, r)
        else:
            pygame.draw.rect(pantalla, self.color, r, border_radius=10)
        pygame.draw.rect(pantalla, preferencias.color_acento(), r, 2, border_radius=10)
        # Nombre de la tienda debajo del icono
        f = estilo.fuente(16, True)
        etiqueta = f.render(self.nombre, True, preferencias.color_texto())
        pantalla.blit(etiqueta, (r.centerx - etiqueta.get_width() // 2,
                                 r.bottom + 7))

    def dibujar_menu(self, pantalla, font, jugador, teclas):
        """Dibuja el menu de mejoras de la tienda como un panel moderno.

        Se dibuja a la izquierda de la pantalla para no tapar la zona segura.
        Devuelve la lista de rectangulos de las filas para permitir clics.
        """
        f_titulo = estilo.fuente(27, True)
        f_nombre = estilo.fuente(21, True)
        f_desc = estilo.fuente(16)
        f_precio = estilo.fuente(21, True)
        f_peq = estilo.fuente(16)

        w = min(540, ANCHO - 80)
        h = 158 + len(self.mejoras) * 58
        x = 30
        y = max(250, min(ALTO - h - 26, (ALTO - h) // 2))
        panel_r = pygame.Rect(x, y, w, h)
        estilo.panel(pantalla, panel_r, fondo=(18, 24, 34), radio=22)

        # Reinicia la entrada cuando el jugador vuelve a abrir la tienda
        ahora = pygame.time.get_ticks()
        if ahora - self._menu_ultimo > 250:
            self._menu_inicio = ahora
        self._menu_ultimo = ahora
        tipo_anim = estilo.anim_pantalla("tienda")
        p_cab = estilo.progreso_entrada(self._menu_inicio, 0, 360,
                                        tiempo_ms=ahora)

        # Cabecera: nombre de la tienda y oro disponible
        estilo.linea_animada(pantalla, f"TIENDA  {self.nombre.upper()}",
                             panel_r.x + 22, panel_r.y + 18, progreso=p_cab,
                             tipo=tipo_anim, tam=27, color=self.color,
                             negrita=True, fuente_propia=f_titulo)
        oro_txt = f"Oro: ${jugador.oro}"
        estilo.texto_animado(
            pantalla, oro_txt, panel_r.right - 22 - f_peq.size(oro_txt)[0],
            panel_r.y + 24, progreso=p_cab, tipo=tipo_anim, tam=16,
            color=(255, 214, 90), negrita=True, fuente_propia=f_peq)
        pygame.draw.line(pantalla, (*self.color,), (panel_r.x + 20, panel_r.y + 54),
                         (panel_r.right - 20, panel_r.y + 54), 1)

        rects = []
        for i, m in enumerate(self.mejoras):
            r = pygame.Rect(panel_r.x + 16, panel_r.y + 68 + i * 58, panel_r.width - 32, 50)
            rects.append(r)
            p = estilo.progreso_entrada(self._menu_inicio, 110 + i * 60, 380,
                                        tiempo_ms=ahora)
            pe = estilo.suavizar(p)
            dy = int(30 * (1 - pe)) if tipo_anim == "rise" else 0
            rd = r.move(0, dy)
            seleccionada = i == self.indice_seleccionado
            if seleccionada:
                pygame.draw.rect(pantalla, preferencias.color_resaltado(), rd, border_radius=12)
            else:
                pygame.draw.rect(pantalla, (26, 32, 46), rd, border_radius=12)
            pygame.draw.rect(pantalla, self.color if seleccionada else (44, 54, 70),
                             rd, 2 if seleccionada else 1, border_radius=12)

            if m["nivel"] >= m["max_nivel"]:
                col = (150, 158, 172)
                txt_precio = "MAX"
            elif jugador.oro < m["costo"]:
                col = (255, 120, 120)
                txt_precio = f"${m['costo']}"
            else:
                col = (255, 214, 90)
                txt_precio = f"${m['costo']}"

            estilo.texto(pantalla, m["nombre"], rd.x + 16, rd.y + 5, tam=21,
                         color=col if m["nivel"] < m["max_nivel"] else (170, 178, 190),
                         negrita=True, fuente_propia=f_nombre)
            estilo.texto(pantalla, f"{m['desc']}   Nv {m['nivel']}/{m['max_nivel']}",
                         rd.x + 16, rd.y + 29, tam=16, color=(158, 172, 196),
                         fuente_propia=f_desc)
            px = rd.right - 16 - f_precio.size(txt_precio)[0]
            estilo.texto(pantalla, txt_precio, px, rd.y + 11, tam=21, color=col,
                         negrita=True, fuente_propia=f_precio)

        estilo.texto(pantalla,
                     f"{preferencias.nombre_tecla(preferencias.tecla('tienda_1'))}-"
                     f"{preferencias.nombre_tecla(preferencias.tecla('tienda_3'))} elegir   "
                     f"{preferencias.nombre_tecla(preferencias.tecla('comprar'))} comprar",
                     panel_r.x + 22, panel_r.bottom - 28, tam=17,
                     color=(150, 168, 190), fuente_propia=f_peq)
        return rects



# ============================================================
# FUNCIONES AUXILIARES DE MEJORA
# ============================================================
def _mejorar_vida(j, hp):
    """Agrega vida maxima y cura esa misma cantidad.

    La curacion pasa por ``Jugador.curar`` para que la Pesadilla tambien
    limite el sustain obtenido en la tienda.
    """
    j.max_vida += hp
    j.curar(hp)


def _mejorar_ataque(j, v):
    """Aumenta el ataque del jugador."""
    j.ataque += v


def _mejorar_defensa(j, v):
    """Aumenta la defensa del jugador."""
    j.defensa += v


def _mejorar_vel(j, v):
    """Aumenta la velocidad del jugador."""
    j.vel += v


def _mejorar_regen(j, v):
    """Aumenta la regeneracion de vida del jugador."""
    j.regeneracion += v


def crear_tiendas():
    """Crea las 5 tiendas con sus mejoras y las posiciona en el mapa.
    
    Tiendas disponibles:
    1. Armeria: mejora ataque (3 niveles)
    2. Armadura: mejora defensa (3 niveles)
    3. Vida: mejora vida maxima (3 niveles)
    4. Velocidad: mejora velocidad (2 niveles)
    5. Regeneracion: mejora regeneracion (2 niveles)
    """
    ts = []
    z = ZONA_SEGURA
    # Las 5 tiendas viven dentro de la zona segura de la esquina superior derecha.
    # Fila superior: 3 tiendas. Fila inferior: 2 tiendas centradas.
    fila_1 = z.y + 82
    fila_2 = z.y + 182
    x_sup = [z.left + 40, z.centerx - 25, z.right - 90]
    x_inf = [z.centerx - 85, z.centerx + 35]
    posiciones = [
        (x_sup[0], fila_1), (x_sup[1], fila_1), (x_sup[2], fila_1),
        (x_inf[0], fila_2), (x_inf[1], fila_2),
    ]
    indice = {"i": 0}

    def _pos():
        p = posiciones[indice["i"] % len(posiciones)]
        indice["i"] += 1
        return p

    t = Tienda("Armeria", *_pos(), (230, 120, 60), "tienda.png")
    t.agregar_mejora("Espada +", 50, "+5 ATQ", lambda j: _mejorar_ataque(j, 5))
    t.agregar_mejora("Filo critico", 100, "+8 ATQ", lambda j: _mejorar_ataque(j, 8))
    t.agregar_mejora("Arma legendaria", 200, "+15 ATQ", lambda j: _mejorar_ataque(j, 15))
    ts.append(t)

    t = Tienda("Armadura", *_pos(), (110, 140, 240), "tienda.png")
    t.agregar_mejora("Escudo +", 40, "+2 DEF", lambda j: _mejorar_defensa(j, 2))
    t.agregar_mejora("Armadura +", 80, "+3 DEF", lambda j: _mejorar_defensa(j, 3))
    t.agregar_mejora("Armadura pesada", 180, "+5 DEF", lambda j: _mejorar_defensa(j, 5))
    ts.append(t)

    t = Tienda("Vida", *_pos(), (70, 220, 110), "tienda.png")
    t.agregar_mejora("Corazon +", 30, "+25 HP", lambda j: _mejorar_vida(j, 25))
    t.agregar_mejora("Corazon ++", 70, "+50 HP", lambda j: _mejorar_vida(j, 50))
    t.agregar_mejora("Vida eterna", 150, "+75 HP", lambda j: _mejorar_vida(j, 75))
    ts.append(t)

    t = Tienda("Velocidad", *_pos(), (230, 220, 80), "tienda.png")
    t.agregar_mejora("Botas +", 40, "+1 VEL", lambda j: _mejorar_vel(j, 1))
    t.agregar_mejora("Botas ++", 100, "+2 VEL", lambda j: _mejorar_vel(j, 2))
    ts.append(t)

    t = Tienda("Regeneracion", *_pos(), (80, 220, 220), "tienda.png")
    t.agregar_mejora("Regen +", 60, "+1 HP/s", lambda j: _mejorar_regen(j, 1))
    t.agregar_mejora("Regen ++", 120, "+2 HP/s", lambda j: _mejorar_regen(j, 2))
    ts.append(t)

    return ts

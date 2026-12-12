"""
ARCHIVO: fondos.py
Sistema de fondos dinamicos que cambian segun el rango de oleadas.

Los JPG originales son de altisima resolucion (4K-7K), asi que se escalan
para cubrir TODO el mundo (no solo la pantalla) manteniendo su proporcion.
El fondo se dibuja con un leve parallax para dar profundidad mientras la
camara sigue al jugador.
"""

import pygame
from configuracion import (ANCHO, ALTO, MUNDO_ANCHO, MUNDO_ALTO,
                           FONDO_PARALLAX)
from pathlib import Path
import os
import rutas

RUTA_IMAGENES = Path("assets") / "images"

# Mapeo de rangos de oleadas a archivos de imagen de fondo:
# - Oleadas 1-5:  fondo1.jpg  (zonas exteriores)
# - Oleadas 6-10: fondo2.jpg  (interiores)
# - Oleadas 11-15: fondo3.jpg (profundidades)
# - Oleadas 16-19: fondo4.jpg (mazmorras finales)
# - Oleada 20:    fondo_castillo.jpg (castillo del dragon)
MAPEO_FONDOS = [
    (1, 5, "fondo1.jpg"),
    (6, 10, "fondo2.jpg"),
    (11, 15, "fondo3.jpg"),
    (16, 19, "fondo4.jpg"),
    (20, 20, "fondo_castillo.jpg"),
]


class FondoOleada:
    """Gestiona el fondo del mundo segun la oleada actual.

    Mantiene en memoria solo el fondo de la oleada activa (cada uno ocupa
    bastante RAM al escalarse al mundo completo).
    """

    def __init__(self):
        self.oleada_actual = -1  # Oleada del ultimo fondo cargado
        self.surface = None      # Superficie de fondo actual (tamano mundo)
        self._archivo = None     # Archivo cargado actualmente

    def _cargar_imagen(self, ruta):
        """Carga una imagen y la escala para CUBRIR el mundo sin deformarla."""
        try:
            img = pygame.image.load(str(ruta))
        except Exception:
            return None

        iw, ih = img.get_size()
        if iw <= 0 or ih <= 0:
            return None

        # Escala "cover": cubre todo el mundo recortando el sobrante.
        escala = max(MUNDO_ANCHO / iw, MUNDO_ALTO / ih)
        nw = max(1, int(iw * escala + 0.5))
        nh = max(1, int(ih * escala + 0.5))
        try:
            img = pygame.transform.smoothscale(img, (nw, nh))
        except Exception:
            img = pygame.transform.scale(img, (nw, nh))

        # Lienzo del tamano exacto del mundo, con la imagen centrada.
        surf = pygame.Surface((MUNDO_ANCHO, MUNDO_ALTO)).convert()
        surf.fill((0, 0, 0))
        surf.blit(img, ((MUNDO_ANCHO - nw) // 2, (MUNDO_ALTO - nh) // 2))
        # Oscurecer para que jugador, enemigos y efectos resalten.
        surf.fill((155, 155, 155), special_flags=pygame.BLEND_RGB_MULT)
        return surf

    def generar(self, oleada):
        """Retorna la superficie de fondo correspondiente a la oleada."""
        if oleada == self.oleada_actual and self.surface is not None:
            return self.surface
        self.oleada_actual = oleada

        # Buscar el archivo de imagen correspondiente a esta oleada
        archivo = "fondo1.jpg"  # Default: primera imagen
        for inicio, fin, img in MAPEO_FONDOS:
            if inicio <= oleada <= fin:
                archivo = img
                break

        # Solo se conserva el fondo actual para no disparar la memoria.
        if archivo != self._archivo or self.surface is None:
            ruta_img = rutas.ruta("assets", "images", archivo)
            if not os.path.exists(ruta_img):
                ruta_img = str(RUTA_IMAGENES / archivo)
            img = self._cargar_imagen(ruta_img)
            if img is None:
                img = pygame.Surface((MUNDO_ANCHO, MUNDO_ALTO)).convert()
                img.fill((20, 20, 30))
            self.surface = img
            self._archivo = archivo
        return self.surface

    def dibujar(self, pantalla, camara=None, oleada=None):
        """Dibuja el trozo visible del fondo con parallax.

        El fondo se mueve un poco mas lento que las entidades para que se
        perciba profundidad, sin dejar nunca bordes vacios.
        """
        if oleada is not None:
            self.generar(oleada)
        if self.surface is None:
            return

        cx = camara.ix if camara is not None else 0
        cy = camara.iy if camara is not None else 0

        # Recorrido disponible del fondo (mundo - pantalla).
        disp_x = max(0, self.surface.get_width() - ANCHO)
        disp_y = max(0, self.surface.get_height() - ALTO)

        # Posicion (negativa) del fondo en pantalla, centrando el recorrido
        # para que el parallax nunca descubra un borde.
        px = -cx * FONDO_PARALLAX - disp_x * (1.0 - FONDO_PARALLAX) / 2.0
        py = -cy * FONDO_PARALLAX - disp_y * (1.0 - FONDO_PARALLAX) / 2.0
        px = min(0.0, max(-disp_x, px))
        py = min(0.0, max(-disp_y, py))

        area = pygame.Rect(int(-px), int(-py),
                           min(ANCHO, self.surface.get_width()),
                           min(ALTO, self.surface.get_height()))
        pantalla.blit(self.surface, (0, 0), area)

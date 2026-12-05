"""
ARCHIVO: camara.py
Camara 2D que sigue al jugador por un mundo mas grande que la pantalla.

La camara guarda la esquina superior izquierda de la vista en coordenadas
del mundo. El renderizado de las entidades resta (camara.ix, camara.iy)
para pasar de mundo a pantalla; el HUD nunca se desplaza.
"""

from configuracion import ANCHO, ALTO, MUNDO_ANCHO, MUNDO_ALTO


def _limitar(valor, minimo, maximo):
    if valor < minimo:
        return minimo
    if valor > maximo:
        return maximo
    return valor


class Camara:
    """Ventana de visualizacion sobre el mundo, centrada en el jugador."""

    def __init__(self, suavizado=0.22):
        self.x = 0.0
        self.y = 0.0
        # Limites para no mostrar fuera del mapa.
        self.max_x = max(0, MUNDO_ANCHO - ANCHO)
        self.max_y = max(0, MUNDO_ALTO - ALTO)
        self.suavizado = suavizado

    def _objetivo(self, rect):
        """Posicion ideal de la camara para centrar el rect dado."""
        tx = _limitar(rect.centerx - ANCHO / 2, 0, self.max_x)
        ty = _limitar(rect.centery - ALTO / 2, 0, self.max_y)
        return tx, ty

    def centrar(self, rect):
        """Coloca la camara de golpe (sin transicion). Util al iniciar/cargar."""
        self.x, self.y = self._objetivo(rect)

    def seguir(self, rect):
        """Suaviza la camara hacia el objetivo para un seguimiento agradable."""
        tx, ty = self._objetivo(rect)
        self.x += (tx - self.x) * self.suavizado
        self.y += (ty - self.y) * self.suavizado
        # Evita micro-jitter cuando ya esta practicamente centrada.
        if abs(tx - self.x) < 0.5:
            self.x = tx
        if abs(ty - self.y) < 0.5:
            self.y = ty
        self.x = _limitar(self.x, 0, self.max_x)
        self.y = _limitar(self.y, 0, self.max_y)

    @property
    def ix(self):
        """Offset horizontal entero que se resta al dibujar el mundo."""
        return int(round(self.x))

    @property
    def iy(self):
        """Offset vertical entero que se resta al dibujar el mundo."""
        return int(round(self.y))

    def a_mundo(self, pos):
        """Convierte una posicion de pantalla a coordenadas del mundo."""
        return (pos[0] + self.ix, pos[1] + self.iy)

    def a_pantalla(self, pos):
        """Convierte una posicion del mundo a coordenadas de pantalla."""
        return (pos[0] - self.ix, pos[1] - self.iy)

"""
ARCHIVO: balas.py
Sistema de proyectiles del jugador. Define la clase Bala (proyectil basico),
SistemaDisparo (control de disparo por clase), y DrenajeVitalBala (bala especial
de Vampira con efecto homing y curacion).
"""

import pygame, math

import android_touch


class Bala:
    """Proyectil basico del jugador. Viaja en linea recta hasta su distancia maxima.
    
    Atributos clave:
    - penetrante: si es True, atraviesa enemigos sin desaparecer (solo aplica danio una vez por enemigo)
    - max_dist: distancia maxima que puede recorrer antes de desaparecer
    - hit_enemies: lista de enemigos ya daniados (para no daniar dos veces en modo penetrante)
    """

    def __init__(self, x, y, dx, dy, dmg, max_dist, color=(255, 255, 255), tam=5, penetrante=False):
        self.x = x          # Posicion X actual
        self.y = y          # Posicion Y actual
        self.dx = dx        # Velocidad en X (pixeles/frame)
        self.dy = dy        # Velocidad en Y
        self.dmg = dmg      # Danio al impactar
        self.dist = 0       # Distancia recorrida acumulada
        self.max_dist = max_dist  # Distancia maxima antes de desaparecer
        self.color = color  # Color RGB del dibujo
        self.tam = tam      # Diametro en pixeles
        self.penetrante = penetrante  # Si atraviesa enemigos
        self.hit_enemies = []  # Enemigos ya impactados (evita doble danio)

    def update(self):
        """Avanza la bala segun su velocidad y acumula distancia recorrida."""
        self.x += self.dx
        self.y += self.dy
        self.dist += math.hypot(self.dx, self.dy)

    def fuera_de_rango(self):
        """Retorna True si la bala supero su distancia maxima de recorrido."""
        return self.dist >= self.max_dist

    def get_rect(self):
        """Rectangulo para deteccion de colisiones con enemigos."""
        return pygame.Rect(self.x - self.tam // 2, self.y - self.tam // 2, self.tam, self.tam)

    def dibujar(self, pantalla, camara=None):
        """Dibuja la bala como un circulo coloreado (con offset de camara)."""
        ox = camara.ix if camara is not None else 0
        oy = camara.iy if camara is not None else 0
        pygame.draw.circle(pantalla, self.color,
                           (int(self.x) - ox, int(self.y) - oy), self.tam // 2)


class SistemaDisparo:
    """Controla el disparo del jugador.
    
    Cada clase tiene un patron de disparo unico:
    - Guerrera: 3 balas en abanico
    - Maga: 1 bala grande y lenta
    - Arquera: 1 bala rapida
    - Tanque: 8 balas en circulo
    - Asesina: 1 bala penetrante muy rapida
    - Vampira: 1 bala penetrante con robo de vida
    """

    def __init__(self, jugador):
        self.jugador = jugador  # Referencia al jugador para obtener stats
        self.balas = []         # Lista de proyectiles activos
        self.cooldown = 0       # Frames restantes para poder disparar de nuevo

    def update(self):
        """Reduce el cooldown de disparo y actualiza todas las balas activas.
        
        Las balas que superan su distancia maxima son eliminadas.
        """
        if self.cooldown > 0:
            self.cooldown -= 1
        for bala in self.balas[:]:
            bala.update()
            if bala.fuera_de_rango():
                self.balas.remove(bala)

    def disparar(self, camara=None):
        """Dispara segun la clase del jugador. Cada clase tiene un patron unico.
        
        Calcula la direccion desde el jugador hacia el mouse y crea las balas
        correspondientes segun el patron de la clase actual. El mouse esta en
        coordenadas de pantalla, por lo que se convierte a coordenadas del
        mundo sumando el offset de la camara.
        """
        if self.cooldown > 0:
            return
        j = self.jugador
        # En Android se apunta automaticamente al enemigo mas cercano.
        direccion = android_touch.direccion_apuntado(j)
        if direccion is not None:
            dx, dy = direccion
        else:
            mx, my = pygame.mouse.get_pos()
            ox = camara.ix if camara is not None else 0
            oy = camara.iy if camara is not None else 0
            dx = (mx + ox) - j.rect.centerx
            dy = (my + oy) - j.rect.centery
            dist = math.hypot(dx, dy)
            if dist == 0:
                return
            dx /= dist
            dy /= dist

        if j.clase == "Guerrera":
            # 3 balas en abanico (angulos -0.2, 0, +0.2 radianes)
            for ang in [-0.2, 0, 0.2]:
                self.balas.append(Bala(j.rect.centerx, j.rect.centery,
                    dx * 10 + ang * 5, dy * 10 + ang * 5, j.ataque * 1.5, 150, (200, 200, 255)))
            self.cooldown = int(25 * j.cadencia)

        elif j.clase == "Maga":
            # 1 bala grande y lenta, alto danio
            self.balas.append(Bala(j.rect.centerx, j.rect.centery,
                dx * 8, dy * 8, j.ataque * 2.5, 400, (150, 50, 255), 8))
            self.cooldown = int(40 * j.cadencia)

        elif j.clase == "Arquera":
            # 1 bala rapida, cadencia alta
            self.balas.append(Bala(j.rect.centerx, j.rect.centery,
                dx * 14, dy * 14, j.ataque, 600, (100, 255, 100), 4))
            self.cooldown = int(10 * j.cadencia)

        elif j.clase == "Tanque":
            # 8 balas en circulo completo (360 grados, cada 45 grados)
            for ang in range(0, 360, 45):
                rad = math.radians(ang)
                self.balas.append(Bala(j.rect.centerx, j.rect.centery,
                    math.cos(rad) * 6, math.sin(rad) * 6, j.ataque, 120, (255, 200, 100), 6))
            self.cooldown = int(50 * j.cadencia)

        elif j.clase == "Asesina":
            # 1 bala penetrante, muy rapida, alto danio
            self.balas.append(Bala(j.rect.centerx, j.rect.centery,
                dx * 16, dy * 16, j.ataque * 2, 100, (255, 100, 100), 4, True))
            self.cooldown = int(8 * j.cadencia)

        elif j.clase == "Vampira":
            # 1 bala penetrante con robo de vida (la curacion se maneja en main.py)
            self.balas.append(Bala(j.rect.centerx, j.rect.centery,
                dx * 15, dy * 15, j.ataque * 1.2, 350, (200, 50, 80), 6, True))
            self.cooldown = int(12 * j.cadencia)

    def dibujar(self, pantalla, camara=None):
        """Dibuja todas las balas activas en pantalla."""
        for b in self.balas:
            b.dibujar(pantalla, camara)


class DrenajeVitalBala(Bala):
    """Bala especial de Vampira (habilidad X: Drenaje Vital).
    
    Tiene efecto homing (sigue al enemigo mas cercano) y animacion
    palpitante. La curacion se aplica al impactar en main.py.
    """

    def __init__(self, x, y, dx, dy, dmg, max_dist):
        super().__init__(x, y, dx, dy, dmg, max_dist, (120, 0, 80), 10, False)

    def update(self):
        """Actualiza posicion y animacion palpitante."""
        super().update()
        # Efecto palpitante: el tamano oscila con la distancia recorrida
        self.tam = 10 + int(3 * math.sin(self.dist * 0.1))

    def dibujar(self, pantalla, camara=None):
        """Dibuja la bala con 3 capas para un efecto de energia oscura."""
        ox = camara.ix if camara is not None else 0
        oy = camara.iy if camara is not None else 0
        x, y = int(self.x) - ox, int(self.y) - oy
        pygame.draw.circle(pantalla, (80, 0, 60), (x, y), self.tam // 2 + 2)
        pygame.draw.circle(pantalla, (200, 50, 150), (x, y), self.tam // 2)
        pygame.draw.circle(pantalla, (255, 100, 200), (x, y), self.tam // 4)

"""
ARCHIVO: enemigos.py
Define todos los tipos de enemigos y jefes del juego.
Incluye la clase base Enemigo con movimiento y separacion,
enemigos especializados (explosivo, divisor, invocador),
y jefes con habilidades unicas (carga, invocacion, acido, nova).
El jefe final DragonFinal tiene 2 fases y 7 habilidades.
"""

import pygame, random, math
import estilo
from configuracion import (ANCHO, ALTO, MUNDO_ANCHO, MUNDO_ALTO, MUNDO_RECT,
                    SPAWN_DIST_MIN, BOSS_VIDA_BASE,
                    BOSS_VIDA_POR_OLEADA, BOSS_TAM, ZONA_SEGURA, cargar_img,
                    ESCALADO_VIDA_POR_OLEADA, ESCALADO_DMG_POR_OLEADA,
                    DIFICULTAD_DEFAULT, obtener_dificultad)


# ============================================================
# UTILIDADES DE CAMARA Y ARENA
# ============================================================
def _offset_cam(camara):
    """Retorna el offset (x, y) que hay que restar para pasar mundo->pantalla."""
    if camara is None:
        return 0, 0
    return camara.ix, camara.iy


def _arena_jugador(jugador_rect):
    """Ventana visible centrada en el jugador, limitada a los bordes del mundo.

    Los jefes se mantienen dentro de esta arena para que la camara no los
    pierda en un mapa grande.
    """
    ax = max(0, min(MUNDO_ANCHO - ANCHO, jugador_rect.centerx - ANCHO // 2))
    ay = max(0, min(MUNDO_ALTO - ALTO, jugador_rect.centery - ALTO // 2))
    return pygame.Rect(ax, ay, ANCHO, ALTO)


# ============================================================
# CLASE BASE DE ENEMIGOS
# ============================================================
class Enemigo:
    """Clase base de la que heredan todos los enemigos.
    
    Proporciona:
    - Movimiento hacia el jugador con separacion (evita stacking)
    - Barra de vida visual
    - Efecto de stun (circulos amarillos)
    - Soporte para sprites (con fallback a rectangulo coloreado)
    """

    def __init__(self, x, y, vida, vel, tam, color, dmg, puntaje, img_file=None, oleada=1):
        """Inicializa un enemigo con posicion, stats y color."""
        self.rect = pygame.Rect(x, y, tam, tam)
        self.vida = vida
        self.vida_max = vida
        self.vel = vel
        self.color = color
        # El danio escala ligeramente con la oleada (+0.5 por oleada)
        self.dmg = dmg + int(oleada * 0.5)
        self.puntaje = puntaje
        self.tipo = "normal"
        self.stunned = 0  # Frames restantes de stun (0 = no aturdido)
        self.img = cargar_img(img_file, (tam, tam)) if img_file else None

    def mover(self, jugador_rect, enemigos=None):
        """Persigue al jugador con separacion de otros enemigos.
        
        La separacion evita que los enemigos se solapen entre si,
        usando una fuerza de repulsion cuando estan muy cerca.
        Si esta stuneado, no se mueve.
        """
        if self.stunned > 0:
            self.stunned -= 1
            return
        # Direccion hacia el jugador
        dx = jugador_rect.centerx - self.rect.centerx
        dy = jugador_rect.centery - self.rect.centery
        dist = math.hypot(dx, dy)
        if dist:
            dir_x = dx / dist
            dir_y = dy / dist
        else:
            dir_x = dir_y = 0

        # Fuerza de separacion entre enemigos (evita que se apilen)
        if enemigos:
            rep_x = rep_y = 0
            for otro in enemigos:
                if otro is self:
                    continue
                ex = self.rect.centerx - otro.rect.centerx
                ey = self.rect.centery - otro.rect.centery
                edist = math.hypot(ex, ey)
                min_sep = (self.rect.width + otro.rect.width) * 0.75
                if 0 < edist < min_sep:
                    fuerza = 1.0 - edist / min_sep
                    rep_x += (ex / edist) * fuerza * 4
                    rep_y += (ey / edist) * fuerza * 4
            dir_x += rep_x
            dir_y += rep_y
            final_dist = math.hypot(dir_x, dir_y)
            if final_dist:
                dir_x /= final_dist
                dir_y /= final_dist

        self.rect.x += dir_x * self.vel
        self.rect.y += dir_y * self.vel

    def update(self, jugador_rect, enemigos=None):
        """Actualiza al enemigo cada frame (movimiento por defecto)."""
        self.mover(jugador_rect, enemigos)

    def dibujar(self, pantalla, camara=None):
        """Dibuja al enemigo con sprite o rectangulo, barra de vida y stun."""
        ox, oy = _offset_cam(camara)
        r = self.rect.move(-ox, -oy)
        if self.img:
            pantalla.blit(self.img, r)
        else:
            pygame.draw.rect(pantalla, self.color, r)
        # Barra de vida (rojo de fondo, verde de vida actual)
        ratio = self.vida / self.vida_max
        barra_w = r.width
        pygame.draw.rect(pantalla, (255, 0, 0), (r.x, r.y - 6, barra_w, 4))
        pygame.draw.rect(pantalla, (0, 255, 0), (r.x, r.y - 6, barra_w * ratio, 4))
        # Indicador de stun: 3 circulos amarillos sobre la cabeza
        if self.stunned > 0:
            pygame.draw.circle(pantalla, (255, 255, 0), (r.centerx, r.y - 10), 5)
            pygame.draw.circle(pantalla, (255, 255, 0), (r.centerx - 6, r.y - 14), 4)
            pygame.draw.circle(pantalla, (255, 255, 0), (r.centerx + 6, r.y - 14), 4)


# ============================================================
# TIPOS DE ENEMIGOS NORMALES
# ============================================================
class EnemigoNormal(Enemigo):
    """Enemigo basico: stats equilibrados, color rojo."""
    def __init__(self, x, y, oleada):
        vida = 35 + oleada * 6
        vel = 1.5 + oleada * 0.15
        super().__init__(x, y, vida, vel, 60, (255, 0, 0), 4, 10, "zombie.png", oleada)
        self.tipo = "normal"


class EnemigoRapido(Enemigo):
    """Enemigo veloz pero fragil: alta velocidad, poca vida, color amarillo."""
    def __init__(self, x, y, oleada):
        vida = 18 + oleada * 4
        vel = 3.5 + oleada * 0.2
        super().__init__(x, y, vida, vel, 44, (255, 255, 0), 3, 15, "zombie.png", oleada)
        self.tipo = "rapido"


class EnemigoInvocador(Enemigo):
    """Enemigo que invoca mini-enemigos. Se mantiene a distancia del jugador.
    
    Mientras el jugador esta lejos (>200px), se acerca lentamente.
    Cuando esta cerca, se detiene e invoca mini-enemigos periodicamente.
    """
    def __init__(self, x, y, oleada):
        vida = 55 + oleada * 10
        vel = 1.0 + oleada * 0.08
        super().__init__(x, y, vida, vel, 80, (128, 0, 128), 3, 30, "zombie.png", oleada)
        self.tipo = "invocador"
        self.tiempo_invocacion = 0
        self.invocar_cooldown = max(40, 120 - oleada * 3)

    def update(self, jugador_rect, enemigos=None):
        """Solo se mueve si el jugador esta lejos (>200px). Acumula tiempo de invocacion."""
        dist = math.hypot(jugador_rect.centerx - self.rect.centerx,
                          jugador_rect.centery - self.rect.centery)
        if dist > 200:
            self.mover(jugador_rect, enemigos)
        self.tiempo_invocacion += 1

    def puede_invocar(self):
        """Retorna True si el cooldown de invocacion termino."""
        if self.tiempo_invocacion >= self.invocar_cooldown:
            self.tiempo_invocacion = 0
            return True
        return False

    def invocar_minion(self, enemigos):
        """Crea 2 mini-enemigos alrededor de su posicion."""
        dificultad = getattr(self, "dificultad", DIFICULTAD_DEFAULT)
        for _ in range(2):
            ex = self.rect.x + random.randint(-30, 30)
            ey = self.rect.y + random.randint(-30, 30)
            mini = EnemigoMini(ex, ey, dificultad)
            mini.rect.clamp_ip(MUNDO_RECT)
            enemigos.append(mini)


class EnemigoMini(Enemigo):
    """Mini-enemigo invocado: debil, pequeno, color violeta claro."""
    def __init__(self, x, y, dificultad=DIFICULTAD_DEFAULT):
        info = obtener_dificultad(dificultad)
        super().__init__(x, y, max(1, int(10 * info["vida_enemigos"])),
                         2.5 * info["vel_enemigos"], 30, (200, 100, 200),
                         2, 5, "zombie.png")


class EnemigoDivisor(Enemigo):
    """Al morir se divide en 2 EnemigoMitad mas pequenos.
    
    Estrategia: priorizar su eliminacion lejos del jugador
    para evitar que las mitades aparezcan cerca.
    """
    def __init__(self, x, y, oleada):
        vida = 45 + oleada * 8
        vel = 1.8 + oleada * 0.15
        super().__init__(x, y, vida, vel, 70, (0, 255, 0), 4, 20, "zombie.png", oleada)
        self.tipo = "divisor"
        self.oleada = oleada

    def dividir(self, enemigos):
        """Crea 2 EnemigoMitad en su lugar al morir."""
        dificultad = getattr(self, "dificultad", DIFICULTAD_DEFAULT)
        for _ in range(2):
            ex = self.rect.x + random.randint(-15, 15)
            ey = self.rect.y + random.randint(-15, 15)
            mitad = EnemigoMitad(ex, ey, self.oleada, dificultad)
            mitad.rect.clamp_ip(MUNDO_RECT)
            enemigos.append(mitad)


class EnemigoMitad(Enemigo):
    """Version reducida del EnemigoDivisor, creada al dividirse.
    Es mas pequena, debil y rapida que el original."""
    def __init__(self, x, y, oleada, dificultad=DIFICULTAD_DEFAULT):
        info = obtener_dificultad(dificultad)
        vida = 18 + oleada * 4
        vel = 2.5 + oleada * 0.15
        super().__init__(x, y, max(1, int(vida * info["vida_enemigos"])),
                         vel * info["vel_enemigos"], 40, (100, 200, 100),
                         3, 10, "zombie_divido.png", oleada)


class EnemigoExplosivo(Enemigo):
    """Explota al acercarse al jugador, daniando en area.
    
    Cuando el jugador entra en su radio de explosion, comienza
    una cuenta regresiva de 30 frames. Al llegar a 0, explota
    daniando al jugador y a otros enemigos cercanos.
    """
    def __init__(self, x, y, oleada):
        vida = 25 + oleada * 5
        vel = 2.2 + oleada * 0.15
        super().__init__(x, y, vida, vel, 56, (255, 165, 0), 8, 25, "zombie.png", oleada)
        self.tipo = "explosivo"
        self.radio_explosion = 80
        self.explotando = False
        self.tiempo_explosion = 0

    def update(self, jugador_rect, enemigos=None):
        """Si el jugador esta dentro del radio, comienza la cuenta regresiva."""
        dist = math.hypot(jugador_rect.centerx - self.rect.centerx,
                          jugador_rect.centery - self.rect.centery)
        if dist < self.radio_explosion and not self.explotando:
            self.explotando = True
            self.tiempo_explosion = 30
        if self.explotando:
            self.tiempo_explosion -= 1
        else:
            self.mover(jugador_rect, enemigos)

    def debe_explotar(self):
        """Retorna True si ya termino la cuenta regresiva de explosion."""
        return self.explotando and self.tiempo_explosion <= 0

    def explotar(self, jugador_rect, enemigos):
        """Dania en area a otros enemigos.
        Retorna True si el jugador esta dentro del radio de explosion."""
        for enemigo in enemigos[:]:
            if enemigo is not self:
                d = math.hypot(enemigo.rect.centerx - self.rect.centerx,
                               enemigo.rect.centery - self.rect.centery)
                if d < self.radio_explosion:
                    enemigo.vida -= self.dmg * 2
        d = math.hypot(jugador_rect.centerx - self.rect.centerx,
                       jugador_rect.centery - self.rect.centery)
        return d < self.radio_explosion

    def dibujar(self, pantalla, camara=None):
        super().dibujar(pantalla, camara)
        # Circulo de explosion expandiendose durante la cuenta regresiva
        if self.explotando:
            ox, oy = _offset_cam(camara)
            radio = int(self.radio_explosion * (1 - self.tiempo_explosion / 30))
            centro = (self.rect.centerx - ox, self.rect.centery - oy)
            pygame.draw.circle(pantalla, (255, 100, 0), centro, radio, 2)


# ============================================================
# CLASE BASE DE JEFES (BOSSES)
# ============================================================
class Boss(Enemigo):
    """Clase base de todos los jefes.
    
    Caracteristicas:
    - Entra desde arriba de la pantalla (animacion de entrada)
    - Se mueve aleatoriamente rebotando en los bordes
    - Tiene balas propias (balas_boss) y timer de ataque
    - Muestra "BOSS ROUND" durante la animacion de entrada
    """
    def __init__(self, oleada):
        vida = BOSS_VIDA_BASE + BOSS_VIDA_POR_OLEADA * oleada
        vel = 1.5 + oleada * 0.15
        x = ANCHO // 2 - BOSS_TAM // 2
        y = -BOSS_TAM  # Comienza fuera de la pantalla (arriba)
        super().__init__(x, y, vida, vel, BOSS_TAM, (255, 0, 0), 10 + oleada, 100, "boss.png", oleada)
        self.tipo = "boss"
        self.oleada = oleada
        self.entrando = True           # Animacion de entrada activa
        self._entrada_y = 50           # Altura a la que termina de entrar
        self.dir_x = random.choice([-1, 1])
        self.dir_y = random.choice([-1, 1])
        self.cambio_timer = 0
        self.ataque_timer = 0
        self.ataque_cooldown = 180
        self.balas_boss = []           # Lista de proyectiles del boss

    def update(self, jugador_rect, enemigos=None):
        """Animacion de entrada, luego movimiento aleatorio con rebote."""
        if self.entrando:
            self.rect.y += 2  # Desciende desde arriba de la vista
            if self.rect.y >= self._entrada_y:
                self.rect.y = self._entrada_y
                self.entrando = False
            return
        # Cambiar direccion aleatoriamente cada 30-90 frames
        self.cambio_timer -= 1
        if self.cambio_timer <= 0:
            ang = random.uniform(0, math.pi * 2)
            self.dir_x = math.cos(ang)
            self.dir_y = math.sin(ang)
            self.cambio_timer = random.randint(30, 90)
        self.rect.x += self.dir_x * self.vel
        self.rect.y += self.dir_y * self.vel
        # Rebotar dentro de la ventana visible del jugador para no perderse
        arena = _arena_jugador(jugador_rect)
        if self.rect.left < arena.left or self.rect.right > arena.right:
            self.dir_x *= -1
            self.rect.clamp_ip(arena)
        if self.rect.top < arena.top or self.rect.bottom > arena.bottom:
            self.dir_y *= -1
            self.rect.clamp_ip(arena)

    def dibujar(self, pantalla, camara=None):
        super().dibujar(pantalla, camara)
        if self.entrando:
            txt = estilo.fuente(40).render(f"BOSS ROUND {self.oleada}!", True, (255, 255, 0))
            pantalla.blit(txt, (ANCHO // 2 - txt.get_width() // 2, ALTO // 2 - 100))


# ============================================================
# TIPOS DE JEFES
# ============================================================
class BossCargador(Boss):
    """Jefe que carga hacia el jugador a alta velocidad.
    
    Alterna entre: movimiento aleatorio normal y cargas rapidas
    en linea recta hacia la posicion del jugador.
    """
    def __init__(self, oleada):
        super().__init__(oleada)
        self.color = (255, 50, 50)
        self.cargando = False
        self.carga_timer = 0
        self.carga_cooldown = 0
        self.carga_dx = 0
        self.carga_dy = 0
        self.vel = 1.5 + oleada * 0.3

    def update(self, jugador_rect, enemigos=None):
        super().update(jugador_rect, enemigos)
        if self.entrando:
            return
        if self.carga_cooldown > 0:
            self.carga_cooldown -= 1
        if self.cargando:
            self.carga_timer -= 1
            self.rect.x += self.carga_dx * 8
            self.rect.y += self.carga_dy * 8
            self.rect.clamp_ip(_arena_jugador(jugador_rect))
            if self.carga_timer <= 0:
                self.cargando = False
                self.vel = 1.5 + self.oleada * 0.1
        else:
            if self.carga_cooldown <= 0:
                self.cargando = True
                self.carga_timer = 30
                self.carga_cooldown = 180
                dx = jugador_rect.centerx - self.rect.centerx
                dy = jugador_rect.centery - self.rect.centery
                d = math.hypot(dx, dy)
                if d:
                    self.carga_dx = dx / d
                    self.carga_dy = dy / d

    def dibujar(self, pantalla, camara=None):
        super().dibujar(pantalla, camara)
        if self.cargando:
            ox, oy = _offset_cam(camara)
            centro = (self.rect.centerx - ox, self.rect.centery - oy)
            r = self.rect.width // 2 + 8
            pygame.draw.circle(pantalla, (255, 100, 50, 80), centro, r, 3)
            pygame.draw.circle(pantalla, (255, 50, 0, 40), centro, r + 5, 2)


class BossInvocador(Boss):
    """Jefe que invoca mini-enemigos y dispara balas en abanico.
    
    Habilidades:
    - Disparo en abanico (3 balas, intervalo segun oleada)
    - Invocacion de 3 mini-enemigos periodicamente
    """
    def __init__(self, oleada):
        super().__init__(oleada)
        self.color = (128, 0, 128)
        self.tiempo_invoca = 0
        self.invoca_cooldown = max(60, 240 - oleada * 15)
        self.disparo_timer = 0
        self.disparo_cooldown = max(30, 90 - oleada * 2)

    def update(self, jugador_rect, enemigos=None):
        super().update(jugador_rect, enemigos)
        if self.entrando:
            return
        self.tiempo_invoca += 1
        self.disparo_timer += 1
        if self.disparo_timer >= self.disparo_cooldown:
            self.disparo_timer = 0
            dx = jugador_rect.centerx - self.rect.centerx
            dy = jugador_rect.centery - self.rect.centery
            d = math.hypot(dx, dy)
            if d:
                dx /= d; dy /= d
            # Dispara 3 balas en abanico (-0.3, 0, +0.3 radianes)
            for ang_offset in [-0.3, 0, 0.3]:
                a = math.atan2(dy, dx) + ang_offset
                self.balas_boss.append({
                    "x": self.rect.centerx, "y": self.rect.centery,
                    "dx": math.cos(a) * 6, "dy": math.sin(a) * 6,
                    "dmg": 5, "tam": 6, "dist": 0, "max_dist": 400,
                    "color": (180, 50, 200),
                })

    def invocar(self, enemigos):
        """Invoca 3 mini-enemigos si el cooldown lo permite."""
        if self.tiempo_invoca >= self.invoca_cooldown:
            self.tiempo_invoca = 0
            for _ in range(3):
                ex = self.rect.x + random.randint(-40, 40)
                ey = self.rect.y + random.randint(-40, 40)
                enemigos.append(EnemigoMini(
                    ex, ey, getattr(self, "dificultad", DIFICULTAD_DEFAULT)))
            return True
        return False


class BossExplosivo(Boss):
    """Jefe que deja charcos de acido en el suelo.
    
    Cada cierto tiempo crea un charco de acido en su posicion
    que dania al jugador si entra en contacto.
    """
    def __init__(self, oleada):
        super().__init__(oleada)
        self.color = (255, 165, 0)
        self.golpe_timer = 0
        self.golpe_cooldown = max(60, 180 - oleada * 5)
        self.acid_cooldown = 0

    def update(self, jugador_rect, enemigos=None):
        super().update(jugador_rect, enemigos)
        if self.entrando:
            return
        if self.golpe_cooldown > 0:
            self.golpe_cooldown -= 1
        if self.acid_cooldown > 0:
            self.acid_cooldown -= 1

    def hacer_golpe(self, acid_pools):
        """Crea un charco de acido en la posicion del boss."""
        if self.golpe_cooldown <= 0:
            self.golpe_cooldown = 180
            acid_pools.append({
                "x": self.rect.centerx, "y": self.rect.centery,
                "radio": 40, "timer": 120, "danio": 3,
            })
            return True
        return False


class BossSupremo(Boss):
    """Jefe combinado con todas las habilidades: carga, invoca, dispara, acido y nova.
    
    Es el jefe mas versatil (aparece desde oleada 10).
    Combina los patrones de BossCargador, BossInvocador y BossExplosivo,
    con una habilidad nova adicional.
    """
    def __init__(self, oleada):
        super().__init__(oleada)
        self.color = (200, 100, 200)
        self.cargando = False
        self.carga_timer = 0
        self.carga_cooldown = 0
        self.carga_dx = 0
        self.carga_dy = 0
        self.tiempo_invoca = 0
        self.invoca_cooldown = max(60, 120 - oleada * 3)
        self.disparo_timer = 0
        self.disparo_cooldown = max(25, 60 - oleada * 2)
        self.golpe_cooldown = 0
        self.nova_cooldown = 0

    def update(self, jugador_rect, enemigos=None):
        super().update(jugador_rect, enemigos)
        if self.entrando:
            return
        # Logica de carga
        if self.carga_cooldown > 0:
            self.carga_cooldown -= 1
        if self.cargando:
            self.carga_timer -= 1
            self.rect.x += self.carga_dx * 8
            self.rect.y += self.carga_dy * 8
            self.rect.clamp_ip(_arena_jugador(jugador_rect))
            if self.carga_timer <= 0:
                self.cargando = False
        else:
            if self.carga_cooldown <= 0:
                self.cargando = True
                self.carga_timer = 20
                self.carga_cooldown = 120
                dx = jugador_rect.centerx - self.rect.centerx
                dy = jugador_rect.centery - self.rect.centery
                d = math.hypot(dx, dy)
                if d:
                    self.carga_dx = dx / d
                    self.carga_dy = dy / d
        self.tiempo_invoca += 1
        self.disparo_timer += 1
        # Disparo en abanico (5 balas)
        if self.disparo_timer >= self.disparo_cooldown:
            self.disparo_timer = 0
            dx = jugador_rect.centerx - self.rect.centerx
            dy = jugador_rect.centery - self.rect.centery
            d = math.hypot(dx, dy)
            if d:
                dx /= d; dy /= d
            for ang_offset in [-0.4, -0.2, 0, 0.2, 0.4]:
                a = math.atan2(dy, dx) + ang_offset
                self.balas_boss.append({
                    "x": self.rect.centerx, "y": self.rect.centery,
                    "dx": math.cos(a) * 7, "dy": math.sin(a) * 7,
                    "dmg": 8, "tam": 8, "dist": 0, "max_dist": 500,
                    "color": (200, 50, 200),
                })
        if self.golpe_cooldown > 0:
            self.golpe_cooldown -= 1
        if self.nova_cooldown > 0:
            self.nova_cooldown -= 1

    def invocar(self, enemigos):
        """Invoca 4 mini-enemigos."""
        if self.tiempo_invoca >= self.invoca_cooldown:
            self.tiempo_invoca = 0
            for _ in range(4):
                ex = self.rect.x + random.randint(-40, 40)
                ey = self.rect.y + random.randint(-40, 40)
                enemigos.append(EnemigoMini(
                    ex, ey, getattr(self, "dificultad", DIFICULTAD_DEFAULT)))
            return True
        return False

    def hacer_golpe(self, acid_pools):
        """Crea 3 charcos de acido."""
        if self.golpe_cooldown <= 0:
            self.golpe_cooldown = 120
            for _ in range(3):
                acid_pools.append({
                    "x": self.rect.centerx + random.randint(-60, 60),
                    "y": self.rect.centery + random.randint(-60, 60),
                    "radio": 30, "timer": 90, "danio": 3,
                })
            return True
        return False

    def nova(self, jugador, enemigos):
        """Nova que dania a todos los enemigos en 300px."""
        if self.nova_cooldown <= 0:
            self.nova_cooldown = 300
            for enemigo in enemigos[:]:
                if enemigo is not self:
                    d = math.hypot(enemigo.rect.centerx - self.rect.centerx,
                                   enemigo.rect.centery - self.rect.centery)
                    if d < 300:
                        enemigo.vida -= 15
            return True
        return False


# ============================================================
# JEFE FINAL: DRAGON (Oleada 20)
# ============================================================
class DragonFinal(Enemigo):
    """Jefe final del juego. 5000 HP base, 2 fases, 7 habilidades.
    
    Fase 1 (100%-50% HP): movimiento normal, habilidades basicas.
    Fase 2 (50%-0% HP): movimiento mas rapido, habilidades mejoradas.
    
    Habilidades:
    - Fuego: disparo en abanico de 13 balas
    - Lluvia: 15 balas cayendo desde arriba
    - Golpe: 5 proyectiles radiales
    - Invocar: mini-enemigos (5 en F1, 8 en F2)
    - Carga: embestida hacia el jugador
    - Pilares: 6 zonas de fuego estacionarias
    - Nova: danio masivo en area + stun (solo F2)
    """

    def __init__(self, oleada):
        tam = 180
        vida = 5000
        vel = 3.0
        x = MUNDO_ANCHO // 2 - tam // 2
        y = -tam
        super().__init__(x, y, vida, vel, tam, (200, 50, 50), 30, 500, "dragon.png", oleada)
        self.tipo = "boss"
        self.oleada = oleada
        self.entrando = True
        self._entrada_y = 50
        self.dir_x = random.choice([-1, 1])
        self.dir_y = random.choice([-1, 1])
        self.cambio_timer = 0
        self.balas_boss = []
        self.fase = 1
        self.ability_cooldown = 60
        self.fuego_cooldown = 0
        self.lluvia_cooldown = 0
        self.golpe_cooldown = 0
        self.invocacion_cooldown = 0
        self.carga_cooldown = 0
        self.cargando = False
        self.carga_timer = 0
        self.carga_dx = 0
        self.carga_dy = 0
        self.nova_cooldown = 200
        self.pilares_cooldown = 0
        self.pilares = []
        self._tiempo = 0

    def update(self, jugador_rect, enemigos=None):
        """Actualiza al dragon: entrada, cambio de fase, uso de habilidades."""
        self._tiempo += 1
        if self.entrando:
            self.rect.y += 2
            if self.rect.y >= self._entrada_y:
                self.rect.y = self._entrada_y
                self.entrando = False
            return

        # Cambio de fase al 50% de vida
        hp_ratio = self.vida / self.vida_max
        self.fase = 2 if hp_ratio <= 0.5 else 1

        # Reducir todos los cooldowns
        for attr in ['fuego_cooldown', 'lluvia_cooldown', 'golpe_cooldown',
                     'invocacion_cooldown', 'carga_cooldown', 'nova_cooldown',
                     'pilares_cooldown']:
            v = getattr(self, attr, 0)
            if v > 0:
                setattr(self, attr, v - 1)
        if self.carga_cooldown > 0:
            self.carga_cooldown -= 1

        # Movimiento mas rapido en fase 2
        vel_mult = 1.5 if self.fase == 2 else 1.0
        self.cambio_timer -= 1
        if self.cambio_timer <= 0:
            ang = random.uniform(0, math.pi * 2)
            self.dir_x = math.cos(ang)
            self.dir_y = math.sin(ang)
            self.cambio_timer = random.randint(15, 40)
        self.rect.x += self.dir_x * self.vel * vel_mult
        self.rect.y += self.dir_y * self.vel * vel_mult
        # Rebotar dentro de la ventana visible del jugador
        arena = _arena_jugador(jugador_rect)
        if self.rect.left < arena.left or self.rect.right > arena.right:
            self.dir_x *= -1
        if self.rect.top < arena.top or self.rect.bottom > arena.bottom:
            self.dir_y *= -1
        self.rect.clamp_ip(arena)

        # Logica de carga
        if self.cargando:
            self.carga_timer -= 1
            self.rect.x += self.carga_dx * 10
            self.rect.y += self.carga_dy * 10
            self.rect.clamp_ip(_arena_jugador(jugador_rect))
            if self.carga_timer <= 0:
                self.cargando = False

        # Timer de habilidad: elegir una aleatoria cada 20 frames
        self.ability_cooldown -= 1
        if self.ability_cooldown <= 0:
            self.ability_cooldown = 20
            self._usar_habilidad(jugador_rect, enemigos)

        # Actualizar pilares de fuego
        for p in self.pilares[:]:
            p["timer"] -= 1
            if p["timer"] <= 0:
                self.pilares.remove(p)

    def _usar_habilidad(self, jugador_rect, enemigos):
        """Elige y ejecuta una habilidad aleatoria disponible.
        
        Las habilidades disponibles dependen de los cooldowns y la fase actual.
        Nova solo esta disponible en fase 2.
        """
        habs = []
        if self.fuego_cooldown <= 0:
            habs.append("fuego")
        if self.golpe_cooldown <= 0:
            habs.append("golpe")
        if self.carga_cooldown <= 0 and not self.cargando:
            habs.append("carga")
        if self.pilares_cooldown <= 0:
            habs.append("pilares")
        if self.fase == 2 and self.nova_cooldown <= 0:
            habs.append("nova")
        if self.invocacion_cooldown <= 0:
            habs.append("invocar")
        if self.lluvia_cooldown <= 0:
            habs.append("lluvia")
        if not habs:
            return

        hab = random.choice(habs)
        if hab == "fuego":
            self._fuego_breath(jugador_rect)
        elif hab == "lluvia":
            self._lluvia_fuego(jugador_rect)
        elif hab == "golpe":
            self._golpe_tierra()
        elif hab == "invocar":
            self._invocar_minions(enemigos)
        elif hab == "carga":
            self._cargar(jugador_rect)
        elif hab == "pilares":
            self._pilares_fuego(jugador_rect)
        elif hab == "nova":
            self._nova_inferno(jugador_rect, enemigos)

    def _fuego_breath(self, jugador_rect):
        """Disparo en abanico de 13 balas de fuego."""
        dx = jugador_rect.centerx - self.rect.centerx
        dy = jugador_rect.centery - self.rect.centery
        d = math.hypot(dx, dy)
        if d:
            dx /= d; dy /= d
        for ang_offset in [x * 0.08 for x in range(-6, 7)]:
            a = math.atan2(dy, dx) + ang_offset
            self.balas_boss.append({
                "x": self.rect.centerx, "y": self.rect.centery,
                "dx": math.cos(a) * 10, "dy": math.sin(a) * 10,
                "dmg": 8, "tam": 7, "dist": 0, "max_dist": 600,
                "color": (255, random.randint(50, 150), 0),
            })
        self.fuego_cooldown = 50

    def _lluvia_fuego(self, jugador_rect):
        """Lluvia de 15 balas de fuego cayendo sobre la vista del jugador."""
        arriba = jugador_rect.centery - ALTO // 2 - 40
        for _ in range(15):
            x = jugador_rect.centerx + random.randint(-ANCHO // 2 + 50, ANCHO // 2 - 50)
            x = max(20, min(MUNDO_ANCHO - 20, x))
            self.balas_boss.append({
                "x": x, "y": arriba,
                "dx": 0, "dy": random.uniform(5, 10),
                "dmg": 12, "tam": 9, "dist": 0, "max_dist": ALTO * 3,
                "color": (255, 50, 0),
            })
        self.lluvia_cooldown = 150

    def _golpe_tierra(self):
        """5 proyectiles que se alejan del dragon en forma radial."""
        for _ in range(5):
            ang = random.uniform(0, math.pi * 2)
            r = random.randint(20, 80)
            self.balas_boss.append({
                "x": self.rect.centerx + math.cos(ang) * r,
                "y": self.rect.centery + math.sin(ang) * r,
                "dx": math.cos(ang) * 3, "dy": math.sin(ang) * 3,
                "dmg": 10, "tam": 10, "dist": 0, "max_dist": 200,
                "color": (200, 100, 50),
            })
        self.golpe_cooldown = 100

    def _invocar_minions(self, enemigos):
        """Invoca mini-enemigos (5 en fase 1, 8 en fase 2)."""
        for _ in range(5 if self.fase == 1 else 8):
            ex = self.rect.x + random.randint(-50, 50)
            ey = self.rect.y + random.randint(-50, 50)
            enemigos.append(EnemigoMini(
                ex, ey, getattr(self, "dificultad", DIFICULTAD_DEFAULT)))
        self.invocacion_cooldown = 150 if self.fase == 1 else 100

    def _cargar(self, jugador_rect):
        """Carga hacia el jugador a alta velocidad."""
        self.cargando = True
        self.carga_timer = 40
        self.carga_cooldown = 130
        dx = jugador_rect.centerx - self.rect.centerx
        dy = jugador_rect.centery - self.rect.centery
        d = math.hypot(dx, dy)
        if d:
            self.carga_dx = dx / d
            self.carga_dy = dy / d

    def _pilares_fuego(self, jugador_rect):
        """Crea 6 pilares de fuego estacionarios alrededor del jugador."""
        for _ in range(6):
            x = jugador_rect.centerx + random.randint(-ANCHO // 2 + 80, ANCHO // 2 - 80)
            y = jugador_rect.centery + random.randint(-ALTO // 2 + 80, ALTO // 2 - 80)
            x = max(60, min(MUNDO_ANCHO - 60, x))
            y = max(60, min(MUNDO_ALTO - 60, y))
            self.pilares.append({"x": x, "y": y, "timer": 90, "radio": 35, "danio": 15})
        self.pilares_cooldown = 180

    def _nova_inferno(self, jugador_rect, enemigos):
        """Nova que dania a todos los enemigos en 400px y los stunea.
        
        NOTA: Solo afecta a otros enemigos, no al jugador directamente.
        El danio al jugador se maneja en main.py mediante el rectangulo
        de colision del dragon.
        """
        for enemigo in enemigos[:]:
            if enemigo is not self:
                d = math.hypot(enemigo.rect.centerx - self.rect.centerx,
                               enemigo.rect.centery - self.rect.centery)
                if d < 400:
                    enemigo.vida -= 30
                    enemigo.stunned = 60
        self.nova_cooldown = 250

    # Metodos stub para compatibilidad con interfaces de boss en main.py
    def invocar(self, enemigos):
        return False

    def hacer_golpe(self, acid_pools):
        return False

    def nova(self, jugador, enemigos):
        """Stub que retorna False - el Dragon maneja su propia nova internamente.
        
        NOTA: A diferencia de BossSupremo, el Dragon NO activa el efecto visual
        de nova desde main.py. Esto es intencional para no sobrecargar la
        pelea con demasiados efectos simultaneos.
        """
        return False

    def dibujar(self, pantalla, camara=None):
        """Dibuja el dragon con sprite, aura palpitante, barra de fase, HP y pilares."""
        ox, oy = _offset_cam(camara)
        cx, cy = self.rect.centerx - ox, self.rect.centery - oy
        if self.entrando:
            txt = estilo.fuente(48).render("DRAGON FINAL", True, (255, 100, 0))
            pantalla.blit(txt, (ANCHO // 2 - txt.get_width() // 2, ALTO // 2 - 100))
            return

        r = self.rect.move(-ox, -oy)

        # Sprite del dragon
        if self.img:
            sprite = pygame.transform.scale(self.img, (self.rect.w, self.rect.h))
            pantalla.blit(sprite, r)
        else:
            pygame.draw.rect(pantalla, (200, 50, 50), r)

        # Fase 2: brillo rojo palpitante alrededor
        if self.fase == 2:
            pulso = 5 * math.sin(self._tiempo * 0.1)
            r_brillo = self.rect.w // 2 + 15 + pulso
            surf = pygame.Surface((int(r_brillo * 2), int(r_brillo * 2)), pygame.SRCALPHA)
            alpha = int(80 + 40 * math.sin(self._tiempo * 0.08))
            pygame.draw.circle(surf, (255, 0, 0, alpha),
                               (int(r_brillo), int(r_brillo)), int(r_brillo), 3)
            pantalla.blit(surf, (cx - r_brillo, cy - r_brillo))

        # Aura palpitante (siempre visible)
        pulso = 5 * math.sin(self._tiempo * 0.05)
        aura_r = self.rect.w // 2 + 20 + pulso
        aura = pygame.Surface((int(aura_r * 2), int(aura_r * 2)), pygame.SRCALPHA)
        pygame.draw.circle(aura, (255, 50, 0, 35), (int(aura_r), int(aura_r)), int(aura_r))
        pygame.draw.circle(aura, (255, 100, 0, 15), (int(aura_r), int(aura_r)), int(aura_r + 10))
        pantalla.blit(aura, (cx - aura_r, cy - aura_r))

        # Etiqueta y barra de vida (HUD fijo, no se mueve con la camara)
        label = estilo.fuente(36).render("DRAGON FINAL", True, (255, 100, 0))
        pantalla.blit(label, (ANCHO // 2 - label.get_width() // 2, 10))
        pt = estilo.fuente(24).render(
            f"FASE {'2' if self.fase == 2 else '1'}", True,
            (255, 50, 0) if self.fase == 2 else (255, 200, 0))
        pantalla.blit(pt, (ANCHO // 2 - pt.get_width() // 2, 45))

        bar_w, bar_h = 400, 20
        bx = ANCHO // 2 - bar_w // 2
        by = 25
        ratio = self.vida / self.vida_max
        pygame.draw.rect(pantalla, (60, 0, 0), (bx, by, bar_w, bar_h))
        c = (255, 0, 0) if ratio <= 0.3 else (255, 50, 0)
        pygame.draw.rect(pantalla, c, (bx, by, bar_w * ratio, bar_h))
        pygame.draw.rect(pantalla, (255, 200, 0), (bx, by, bar_w, bar_h), 2)
        hp = estilo.fuente(22).render(
            f"{max(0, int(self.vida))}/{self.vida_max}", True, (255, 255, 255))
        pantalla.blit(hp, (bx + bar_w // 2 - hp.get_width() // 2, by + 2))

        # Pilares de fuego (coordenadas del mundo -> pantalla)
        for p in self.pilares:
            alpha = int(255 * (p["timer"] / 90))
            px, py = int(p["x"]) - ox, int(p["y"]) - oy
            pygame.draw.circle(pantalla, (255, alpha // 2, 0),
                               (px, py), p["radio"], 3)
            s = pygame.Surface((p["radio"] * 2, p["radio"] * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 100, 0, max(0, alpha - 100)),
                               (p["radio"], p["radio"]), p["radio"] // 2)
            pantalla.blit(s, (px - p["radio"], py - p["radio"]))

        pygame.draw.rect(pantalla, (255, 255, 255), r, 2)


# ============================================================
# FUNCIONES DE CREACION DE ENEMIGOS
# ============================================================
def _aplicar_escalado(enemigo, oleada, dificultad=DIFICULTAD_DEFAULT):
    """Multiplica vida, velocidad y dano del enemigo segun oleada y dificultad.

    Escala por oleada: +6% vida y +5% dano por cada oleada por encima de 1.
    La dificultad aplica ademas sus multiplicadores de vida, velocidad y
    (para jefes) vida extra. El dano al jugador se aplica en
    ``Jugador.recibir_danio`` para cubrir tambien proyectiles y habilidades.
    """
    info = obtener_dificultad(dificultad)
    escala_vida = 1.0 + (oleada - 1) * ESCALADO_VIDA_POR_OLEADA
    es_boss = getattr(enemigo, "tipo", "") == "boss"
    mult_vida = info["vida_boss"] if es_boss else info["vida_enemigos"]
    enemigo.vida = max(1, int(enemigo.vida * escala_vida * mult_vida))
    enemigo.vida_max = enemigo.vida
    enemigo.vel *= info["vel_enemigos"]
    # Guardar la dificultad para que los enemigos invocados/divididos
    # hereden el mismo escalado.
    enemigo.dificultad = str(dificultad).lower()
    return enemigo


def crear_enemigo(oleada, jugador_rect, dificultad=DIFICULTAD_DEFAULT):
    """Crea un enemigo aleatorio segun la oleada y la dificultad elegida.
    
    Los tipos de enemigos se desbloquean progresivamente:
    - Oleada 1: solo normales
    - Oleada 2+: rapidos
    - Oleada 3+: explosivos
    - Oleada 4+: divisores
    - Oleada 5+: invocadores
    
    La posicion se elige aleatoriamente pero siempre a >= SPAWN_DIST_MIN
    de distancia del jugador.
    """
    tipos_disponibles = [EnemigoNormal]
    if oleada >= 2:
        tipos_disponibles.append(EnemigoRapido)
    if oleada >= 3:
        tipos_disponibles.append(EnemigoExplosivo)
    if oleada >= 4:
        tipos_disponibles.append(EnemigoDivisor)
    if oleada >= 5:
        tipos_disponibles.append(EnemigoInvocador)

    tipo = random.choice(tipos_disponibles)
    # Spawn en un anillo alrededor del jugador, dentro del mundo y fuera de la
    # zona segura. Asi los enemigos siempre aparecen cerca de la accion aunque
    # el mapa sea mucho mas grande que la pantalla.
    zona_prohibida = ZONA_SEGURA.inflate(60, 60)
    centro_x, centro_y = jugador_rect.center
    radio_min = SPAWN_DIST_MIN
    radio_max = max(SPAWN_DIST_MIN + 80, int(max(ANCHO, ALTO) * 0.62))
    for _ in range(200):
        ang = random.uniform(0, math.pi * 2)
        radio = random.uniform(radio_min, radio_max)
        x = int(centro_x + math.cos(ang) * radio)
        y = int(centro_y + math.sin(ang) * radio)
        x = max(0, min(MUNDO_ANCHO - 90, x))
        y = max(0, min(MUNDO_ALTO - 90, y))
        dist = math.hypot(x - centro_x, y - centro_y)
        if dist < radio_min * 0.8:
            continue
        if zona_prohibida.colliderect(pygame.Rect(x, y, 90, 90)):
            continue
        return _aplicar_escalado(tipo(x, y, oleada), oleada, dificultad)
    # Fallback: al lado del jugador, sin salir del mundo ni de la zona segura.
    ang = random.uniform(0, math.pi * 2)
    x = int(centro_x + math.cos(ang) * SPAWN_DIST_MIN)
    y = int(centro_y + math.sin(ang) * SPAWN_DIST_MIN)
    x = max(0, min(MUNDO_ANCHO - 90, x))
    y = max(0, min(MUNDO_ALTO - 90, y))
    return _aplicar_escalado(tipo(x, y, oleada), oleada, dificultad)


def mantener_fuera_de_zona(enemigo, zona=None):
    """Empuja un enemigo fuera de la zona segura si llego a colarse dentro.

    La zona toca el borde superior y derecho del MUNDO, asi que la salida
    valida es por la izquierda o por abajo. Se elige la mas cercana.
    """
    zona = zona or ZONA_SEGURA
    r = enemigo.rect
    if not r.colliderect(zona):
        return
    salida_izq = r.right - zona.left
    salida_aba = r.bottom - zona.top
    if salida_izq <= salida_aba:
        r.right = zona.left - 1
    else:
        r.top = zona.bottom + 1
    r.clamp_ip(MUNDO_RECT)



def _preparar_boss(jefe, jugador_rect=None):
    """Coloca al jefe cerca de la vista del jugador.

    Los jefes entran descendiendo desde arriba de la vista actual. Sin esto,
    con un mundo mas grande que la pantalla podrian aparecer lejisimos del
    jugador. Tambien se limita su posicion al mundo.
    """
    tam = jefe.rect.width
    if jugador_rect is not None:
        arena = _arena_jugador(jugador_rect)
        x = arena.centerx - tam // 2
        x = max(arena.left, min(arena.right - tam, x))
        jefe.rect.x = x
        # Empieza justo encima de la vista actual y desciende hasta su borde.
        jefe.rect.y = arena.top - tam
        jefe._entrada_y = arena.top + 50
    else:
        jefe.rect.clamp_ip(MUNDO_RECT)
    return jefe


def crear_boss(oleada, dificultad=DIFICULTAD_DEFAULT, jugador_rect=None):
    """Crea el jefe correspondiente segun la oleada y la dificultad.
    
    Rotacion de jefes:
    - Oleada 20: Dragon Final (jefe final)
    - Oleadas 1-3: BossCargador
    - Oleadas 4-6: BossInvocador
    - Oleadas 7-9: BossExplosivo
    - Oleadas 10-19: BossSupremo (combinado)
    """
    if oleada >= 20:
        jefe = DragonFinal(oleada)
    elif oleada <= 3:
        jefe = BossCargador(oleada)
    elif oleada <= 6:
        jefe = BossInvocador(oleada)
    elif oleada <= 9:
        jefe = BossExplosivo(oleada)
    else:
        jefe = BossSupremo(oleada)
    _aplicar_escalado(jefe, oleada, dificultad)
    return _preparar_boss(jefe, jugador_rect)

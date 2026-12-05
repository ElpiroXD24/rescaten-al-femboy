"""
ARCHIVO: jugador.py
Clase Jugador: gestiona el estado, stats, habilidades, movimiento,
nivelacion, y dibujado del personaje controlado por el usuario.
Cada clase jugable tiene habilidades, cooldowns y efectos unicos.
"""

import pygame
import preferencias
from configuracion import (CLASES, EXP_POR_NIVEL, cargar_img,
                           DIFICULTAD_DEFAULT, obtener_dificultad,
                           ZONA_SEGURA, MUNDO_RECT)


class Jugador:
    """Clase principal del jugador. Contiene stats, habilidades, y logica de cada clase.
    
    Cada clase tiene:
    - Stats base (vida, ataque, defensa, velocidad)
    - Habilidad primaria (Z), secundaria (X), terciaria (Y) y ultimate (C)
    - Cooldowns y timers independientes para cada habilidad
    - Sistema de nivelacion con experiencia
    - Barra de ultimate que se carga al matar enemigos
    """

    def __init__(self, clase, dificultad=DIFICULTAD_DEFAULT):
        """Inicializa al jugador con la clase y dificultad seleccionadas.
        
        Configura todos los atributos: stats, rect, habilidades,
        cooldowns, imagen del sprite, y sistema de experiencia.
        La dificultad ajusta el dano recibido y las recompensas obtenidas.
        """
        stats = CLASES[clase]
        self.clase = clase
        self.dificultad = str(dificultad).lower()
        self.dificultad_info = obtener_dificultad(self.dificultad)
        self.dificultad_nombre = self.dificultad_info["nombre"]
        # Rectangulo de colision y posicion inicial: cerca de la zona segura
        # (arriba a la derecha del mundo) para que las tiendas queden a mano.
        self.rect = pygame.Rect(0, 0, 80, 80)
        self.rect.centerx = ZONA_SEGURA.left - 240
        self.rect.centery = ZONA_SEGURA.bottom + 200
        self.rect.clamp_ip(MUNDO_RECT)

        # Stats base del personaje
        self.vida = stats["vida"]
        self.max_vida = stats["vida"]
        self.ataque = stats["ataque"]
        self.defensa = stats["defensa"]
        self.vel = stats["vel"]
        self.nivel = 1
        self.exp = 0
        self.oro = 0
        self.regeneracion = 0       # Curacion pasiva por segundo
        self.contador_regen = 0     # Contador para regeneracion
        self.cadencia = 1.0         # Multiplicador de cadencia de disparo (menor = mas rapido)
        self.exp_mult = self.dificultad_info["exp_mult"]  # Multiplicador de EXP ganada
        self.oro_mult = self.dificultad_info["oro_mult"]
        self.puntaje_mult = self.dificultad_info["puntaje_mult"]
        self.mult_dano_recibido = self.dificultad_info["dano_enemigos"]
        # La Pesadilla reduce las curaciones y perfora parte de la defensa.
        # La Vampira ademas recibe un castigo extra: su sustain no puede
        # convertir la dificultad mas alta en un paseo.
        self.mult_curacion = self.dificultad_info.get("curacion_mult", 1.0)
        self.mult_curacion_vampira = self.dificultad_info.get(
            "curacion_vampira_mult", 1.0)
        self.mult_dano_vampira = self.dificultad_info.get(
            "dano_vampira_mult", 1.0)
        self.defensa_ignorada = self.dificultad_info.get(
            "defensa_ignorada", 0.0)
        # Bonificaciones meta (se otorgan al completar Pesadilla)
        self.bonus_oro_activo = False
        self.bonus_oro_mult = 1.0
        self.vampira_temporal = False
        self.vidas_extra = self.dificultad_info["vidas_extra"]  # Revivir al morir
        self.score = 0              # Puntaje acumulado
        self.tiempo_vida = 0        # Contador de frames vividos
        self.enemigos_eliminados = 0  # Total de enemigos derrotados en la partida

        # Valores originales (para restaurar tras buffs de habilidades)
        self.vel_original = self.vel
        self.ataque_original = self.ataque
        self.defensa_original = self.defensa
        self.invulnerable = False   # Inmunidad temporal
        self.iframes = 0            # Invulnerability frames tras recibir danio

        # Sistema de ultimate
        self.ultimate_bar = 0       # Carga actual de la barra (0-100)
        self.ultimate_max = 100     # Maximo de la barra
        self.ultimate_activa = False  # Si el ultimate esta en uso
        self.ultimate_timer = 0     # Tiempo restante del ultimate activo
        self.ulti_contador = 0      # Contador para efectos periodicos del ultimate

        # Inicializar habilidad secundaria (tecla X)
        self._init_habilidad()

        # Sistema de niveles
        self.niveles_pendientes = 0  # Niveles acumulados sin asignar
        self.racha_asesinatos = 0    # Racha de kills (Vampira)
        self.max_racha = 0           # Racha maxima alcanzada

        # --- Habilidades especificas de Asesina ---
        self.paso_cooldown = 0       # Z: Paso Sombrio
        self.paso_activo = False
        self.paso_timer = 0
        self.daga_cooldown = 0       # X: Dagas
        self.marcas = []             # Enemigos marcados para ultimate Danza Mortal
        self.danza_timer = 0
        self.danza_indice = 0
        self.danza_contador = 0
        self.humo_cooldown = 0       # Y: Humo
        self.humo_activo = False
        self.humo_timer = 0

        # --- Habilidades especificas de Guerrera ---
        self.corte_cooldown = 0      # Z: Corte
        self.corte_activo = False
        self.corte_timer = 0
        self.embestida_cooldown = 0  # X: Embestida
        self.embestida_activo = False
        self.embestida_timer = 0
        self.embestida_dx = 0
        self.embestida_dy = 0
        self.acometida_cooldown = 0     # Y: Acometida

        # --- Habilidades especificas de Vampira ---
        self.drenaje_cooldown = 0    # X: Drenaje Vital
        self._manto_prev = False     # Estado anterior del manto (detectar cambio)
        self.manto_cooldown = 0      # Z: Manto
        self.manto_activo = False
        self.manto_timer = 0
        self.murcielago_cooldown = 0  # Y: Murcielagos
        self.murcielago_activo = False
        self.murcielago_timer = 0

        # --- Habilidades especificas de Maga ---
        self.descarga_cooldown = 0        # Y: Descarga
        self.teletransporte_cooldown = 0  # Z: Teletransporte

        # --- Habilidades especificas de Arquera ---
        self.flecha_cooldown = 0     # Z: Flecha Penetrante
        self.salto_cooldown = 0      # Y: Salto Evasivo

        # --- Habilidades especificas de Tanque ---
        self.grito_cooldown = 0      # Z: Grito
        self.grito_activo = False
        self.grito_timer = 0
        self.aplastar_cooldown = 0   # Y: Aplastar

        self.ultimo_tick = pygame.time.get_ticks()

        # Cargar sprite de la clase (si existe)
        archivos = {
            "Guerrera": "guerrera.png", "Maga": "maga.png",
            "Arquera": "arquera.png", "Asesina": "asesina.png",
            "Tanque": "thank.png", "Vampira": "vampira.png",
        }
        self.img = cargar_img(archivos.get(clase), (80, 80))

    def _init_habilidad(self):
        """Inicializa la habilidad secundaria (tecla X) de cada clase.
        
        Define nombre, cooldown maximo y duracion para la habilidad generica.
        Las clases Maga, Arquera y Tanque usan este sistema generico.
        Guerrera, Asesina y Vampira manejan su X por separado.
        """
        nombres = {
            "Guerrera": "Escudo", "Maga": "Explosion",
            "Arquera": "Lluvia", "Asesina": "Sombras",
            "Tanque": "Intimidacion", "Vampira": "Drenaje Vital",
        }
        cooldowns = {
            "Guerrera": 480, "Maga": 360, "Arquera": 300,
            "Asesina": 360, "Tanque": 480, "Vampira": 480,
        }
        duraciones = {
            "Guerrera": 120, "Maga": 0, "Arquera": 0,
            "Asesina": 120, "Tanque": 120, "Vampira": 0,
        }
        self.habilidad_nombre = nombres.get(self.clase, "")
        self.habilidad_cooldown_max = cooldowns.get(self.clase, 300)
        self.habilidad_duracion_max = duraciones.get(self.clase, 0)
        self.habilidad_cooldown = 0
        self.habilidad_activa = False
        self.habilidad_duracion = 0

    def usar_habilidad(self):
        """Intenta activar la habilidad secundaria (tecla X).
        
        Retorna True si se activo exitosamente.
        Las clases que usan este sistema: Maga, Arquera, Tanque.
        """
        if self.habilidad_cooldown > 0 or self.habilidad_activa or not self.esta_vivo():
            return False
        self.habilidad_activa = True
        self.habilidad_cooldown = self.habilidad_cooldown_max
        self.habilidad_duracion = self.habilidad_duracion_max
        return True

    def _desactivar_habilidad(self):
        """Desactiva la habilidad secundaria (cuando expira su duracion)."""
        self.habilidad_activa = False

    def mover(self, teclas):
        """Mueve al jugador segun las teclas WASD o flechas direccionales.
        
        La velocidad diagonal se normaliza (multiplicando por 1/raiz(2))
        para que no sea mas rapida que el movimiento en eje unico.
        El jugador no puede salir de los limites de la pantalla.
        """
        dx = dy = 0
        if preferencias.presionada(teclas, "arriba") or preferencias.presionada(teclas, "arriba_alt"):
            dy -= self.vel
        if preferencias.presionada(teclas, "abajo") or preferencias.presionada(teclas, "abajo_alt"):
            dy += self.vel
        if preferencias.presionada(teclas, "izquierda") or preferencias.presionada(teclas, "izquierda_alt"):
            dx -= self.vel
        if preferencias.presionada(teclas, "derecha") or preferencias.presionada(teclas, "derecha_alt"):
            dx += self.vel
        # Normalizar velocidad diagonal (1/raiz(2) ≈ 0.7071)
        if dx and dy:
            dx *= 0.7071
            dy *= 0.7071
        self.rect.x += dx
        self.rect.y += dy
        # Limitar al mundo (no a la pantalla)
        self.rect.clamp_ip(MUNDO_RECT)

    def dt(self):
        """Calcula el delta time en milisegundos desde el ultimo frame.
        
        Limitado a 50ms maximo para evitar saltos si el juego se congela.
        """
        ahora = pygame.time.get_ticks()
        dt = ahora - self.ultimo_tick
        self.ultimo_tick = ahora
        return min(dt, 50)

    def update(self):
        """Actualizacion por frame: cooldowns, estados activos y regeneracion.
        
        Procesa:
        - Regeneracion de vida pasiva
        - Cooldown de habilidad secundaria
        - Estados activos de cada clase (corte, embestida, paso, etc.)
        - Temporizadores de ultimates activos
        """
        dt = self.dt()
        self.tiempo_vida += 1

        # Invulnerability frames (proteccion tras recibir danio)
        if self.iframes > 0:
            self.iframes -= 1
            if self.iframes <= 0:
                self.iframes = 0

        # Regeneracion pasiva de vida (se cura 1 punto cada 60 frames ≈ 1 segundo)
        if self.regeneracion > 0:
            self.contador_regen += 1
            if self.contador_regen >= 60:
                self.contador_regen = 0
                self.curar(self.regeneracion)

        # Cooldown de habilidad secundaria generica
        if self.habilidad_cooldown > 0:
            self.habilidad_cooldown -= 1
        if self.habilidad_activa:
            if self.habilidad_duracion_max > 0:
                self.habilidad_duracion -= 1
                if self.habilidad_duracion <= 0:
                    self._desactivar_habilidad()
            else:
                self._desactivar_habilidad()

        # --- Actualizaciones por clase ---
        if self.clase == "Guerrera":
            if self.corte_cooldown > 0:
                self.corte_cooldown = max(0, self.corte_cooldown - dt)
            if self.corte_activo:
                self.corte_timer -= dt
                if self.corte_timer <= 0:
                    self.corte_activo = False
            if self.embestida_cooldown > 0:
                self.embestida_cooldown = max(0, self.embestida_cooldown - dt)
            if self.embestida_activo:
                self.embestida_timer -= dt
                self.rect.x += self.embestida_dx * 12
                self.rect.y += self.embestida_dy * 12
                self.rect.clamp_ip(MUNDO_RECT)
                if self.embestida_timer <= 0:
                    self.embestida_activo = False
                    self.vel = self.vel_original
            if self.acometida_cooldown > 0:
                self.acometida_cooldown = max(0, self.acometida_cooldown - dt)
            if self.ultimate_activa:
                self.ultimate_timer -= dt
                if self.ultimate_timer <= 0:
                    self.ultimate_activa = False
                    self.vel = self.vel_original
                    self.ataque = self.ataque_original

        if self.clase == "Asesina":
            if self.paso_cooldown > 0:
                self.paso_cooldown = max(0, self.paso_cooldown - dt)
            if self.paso_activo:
                self.paso_timer -= dt
                if self.paso_timer <= 0:
                    self.paso_activo = False
                    self.invulnerable = False
            if self.daga_cooldown > 0:
                self.daga_cooldown = max(0, self.daga_cooldown - dt)
            if self.humo_cooldown > 0:
                self.humo_cooldown = max(0, self.humo_cooldown - dt)
            if self.humo_activo:
                self.humo_timer -= dt
                if self.humo_timer <= 0:
                    self.humo_activo = False
                    self.invulnerable = False
            if self.ultimate_activa:
                self.ultimate_timer -= dt

        if self.clase == "Vampira":
            if self.drenaje_cooldown > 0:
                self.drenaje_cooldown = max(0, self.drenaje_cooldown - dt)
            if self.manto_cooldown > 0:
                self.manto_cooldown = max(0, self.manto_cooldown - dt)
            if self.manto_activo:
                self.manto_timer -= dt
                if self.manto_timer <= 0:
                    self.manto_activo = False
                    self.invulnerable = False
            if self.murcielago_cooldown > 0:
                self.murcielago_cooldown = max(0, self.murcielago_cooldown - dt)
            if self.murcielago_activo:
                self.murcielago_timer -= dt
                if self.murcielago_timer <= 0:
                    self.murcielago_activo = False
            if self.ultimate_activa:
                self.ultimate_timer -= dt
                if self.ultimate_timer <= 0:
                    self.ultimate_activa = False
                    self.invulnerable = False
                    self.vel = self.vel_original
                    self.ataque = self.ataque_original

        if self.clase == "Maga":
            if self.descarga_cooldown > 0:
                self.descarga_cooldown = max(0, self.descarga_cooldown - dt)
            if self.teletransporte_cooldown > 0:
                self.teletransporte_cooldown = max(0, self.teletransporte_cooldown - dt)
            if self.ultimate_activa:
                self.ultimate_timer -= dt
                if self.ultimate_timer <= 0:
                    self.ultimate_activa = False
                    self.vel = self.vel_original

        if self.clase == "Arquera":
            if self.flecha_cooldown > 0:
                self.flecha_cooldown = max(0, self.flecha_cooldown - dt)
            if self.salto_cooldown > 0:
                self.salto_cooldown = max(0, self.salto_cooldown - dt)
            if self.ultimate_activa:
                self.ultimate_timer -= dt
                if self.ultimate_timer <= 0:
                    self.ultimate_activa = False

        if self.clase == "Tanque":
            if self.grito_cooldown > 0:
                self.grito_cooldown = max(0, self.grito_cooldown - dt)
            if self.grito_activo:
                self.grito_timer -= dt
                if self.grito_timer <= 0:
                    self.grito_activo = False
                    self.defensa = self.defensa_original
            if self.aplastar_cooldown > 0:
                self.aplastar_cooldown = max(0, self.aplastar_cooldown - dt)
            if self.ultimate_activa:
                self.ultimate_timer -= dt
                if self.ultimate_timer <= 0:
                    self.ultimate_activa = False
                    self.invulnerable = False

    def curar(self, cantidad):
        """Cura vida aplicando el multiplicador de curacion de la dificultad.

        En Pesadilla las curaciones son mucho menores y la Vampira sufre una
        penalizacion adicional. Sirve para centralizar TODO el sustain del
        juego (pasiva, habilidades, tienda, zona segura y subidas de nivel).
        Retorna la vida realmente recuperada.
        """
        if cantidad <= 0 or self.vida <= 0:
            return 0
        mult = getattr(self, "mult_curacion", 1.0)
        if self.clase == "Vampira":
            mult *= getattr(self, "mult_curacion_vampira", 1.0)
        real = max(1, int(round(cantidad * mult)))
        antes = self.vida
        self.vida = min(self.max_vida, self.vida + real)
        return max(0, self.vida - antes)

    def recibir_danio(self, cantidad):
        """Aplica danio al jugador considerando defensa e invulnerabilidad.
        
        Si el jugador es invulnerable, no recibe danio.
        Si tiene iframes activos, no recibe danio.
        La defensa reduce el danio recibido (minimo 1).
        En Pesadilla parte de la defensa se ignora y la Vampira recibe un
        porcentaje extra de dano.
        Vampira pierde su racha de asesinatos al recibir danio.
        Retorna el danio real recibido.
        """
        if self.invulnerable or self.iframes > 0:
            return 0
        cantidad = cantidad * getattr(self, "mult_dano_recibido", 1.0)
        if self.clase == "Vampira":
            cantidad *= getattr(self, "mult_dano_vampira", 1.0)
        defensa = self.defensa * (1.0 - getattr(self, "defensa_ignorada", 0.0))
        danio = max(1, int(round(cantidad)) - int(round(defensa)))
        self.vida -= danio
        self.iframes = 15  # 15 frames de invulnerabilidad (~0.25s a 60fps)
        # Vampira pierde la racha al recibir danio
        if self.clase == "Vampira":
            self.racha_asesinatos = 0
        return danio

    def sed_de_sangre(self):
        """Pasiva de Vampira: se cura al matar enemigos.
        
        La curacion escala con la racha de asesinatos (min 2, max 20).
        Tambien carga la barra de ultimate en +5.
        Retorna la cantidad curada.
        """
        if self.clase != "Vampira":
            return 0
        self.racha_asesinatos += 1
        if self.racha_asesinatos > self.max_racha:
            self.max_racha = self.racha_asesinatos
        cura_base = 2 + self.racha_asesinatos * 0.5
        cura = min(cura_base, 20)
        curada = self.curar(int(cura))
        self.ultimate_bar = min(self.ultimate_max, self.ultimate_bar + 5)
        return curada

    def esta_vivo(self):
        """Retorna True si el jugador tiene vida mayor a 0."""
        return self.vida > 0

    def exp_requerida(self):
        """Calcula la experiencia necesaria para el siguiente nivel.
        
        Formula: EXP_POR_NIVEL * (1 + (nivel - 1) * 0.5)
        Cada nivel requiere 50% mas que el anterior.
        """
        return int(EXP_POR_NIVEL * (1 + (self.nivel - 1) * 0.5))

    def ganar_exp(self, cantidad):
        """Agrega experiencia al jugador.
        
        Si acumula suficiente para subir de nivel, incrementa
        niveles_pendientes (se asignan durante el descanso).
        Retorna True si al menos subio un nivel.
        """
        self.exp += int(cantidad * self.exp_mult)
        subio = False
        while True:
            nvl = self.nivel + self.niveles_pendientes
            req = int(EXP_POR_NIVEL * (1 + (nvl - 1) * 0.5))
            if self.exp >= req:
                self.exp -= req
                self.niveles_pendientes += 1
                subio = True
            else:
                break
        return subio

    def subir_nivel(self, opcion):
        """Aplica la mejora seleccionada al subir de nivel."""
        if opcion == "ataque":
            self.ataque += 5
        elif opcion == "vida":
            self.max_vida += 25
            self.curar(25)
        elif opcion == "defensa":
            self.defensa += 2
            self.defensa_original = self.defensa
        elif opcion == "velocidad":
            self.vel += 1
        elif opcion == "regen":
            self.regeneracion += 1
        elif opcion == "vida_extra":
            self.vidas_extra += 1
        elif opcion == "cadencia":
            self.cadencia = max(0.3, self.cadencia * 0.85)  # -15% cooldown, minimo 30%
        self.nivel += 1

    def dibujar(self, pantalla, camara=None):
        """Dibuja al jugador en pantalla aplicando el offset de la camara.

        Usa el sprite cargado (80x80) o un rectangulo azul de fallback.
        """
        ox = camara.ix if camara is not None else 0
        oy = camara.iy if camara is not None else 0
        r = self.rect.move(-ox, -oy)
        if self.img:
            pantalla.blit(self.img, r)
        else:
            pygame.draw.rect(pantalla, (0, 0, 255), r)

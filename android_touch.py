"""
ARCHIVO: android_touch.py
Controles tactiles para la version Android del juego.

El juego de escritorio se controla con teclado y raton. En Android no hay
teclado, asi que este modulo dibuja y gestiona:

- Un joystick fijo abajo a la izquierda para mover al personaje.
- Un boton grande de disparo con apuntado automatico al enemigo mas cercano.
- Cuatro botones de habilidad (Z, X, Y, C) y un boton de pausa.

El movimiento se inyecta en ``pygame.key.get_pressed()`` mediante un wrapper,
de modo que ``jugador.mover()`` y ``direccion_teclas()`` siguen funcionando sin
cambios. Las habilidades y la pausa se inyectan como eventos KEYDOWN.

Solo se activa en Android; en escritorio todas las funciones son inocuas.
"""

import math

import pygame

import configuracion
import preferencias

ES_ANDROID = configuracion.ES_ANDROID
ANCHO = configuracion.ANCHO
ALTO = configuracion.ALTO

_FINGER_DOWN = getattr(pygame, "FINGERDOWN", -1)
_FINGER_UP = getattr(pygame, "FINGERUP", -2)
_FINGER_MOTION = getattr(pygame, "FINGERMOTION", -3)

# ============================================================
# DISPOSICION DE LOS CONTROLES (coordenadas logicas 1280x720)
# ============================================================
_JOY_CENTRO = (150, 630)
_JOY_RADIO = 78
_JOY_KNOB = 34

_DISPARO_CENTRO = (1165, 542)
_DISPARO_RADIO = 62

# Fila de habilidades. Los botones se dibujan justo encima del borde inferior.
_HABILIDADES = [
    ("Z", "hab_primaria", (900, 665), 40, (120, 210, 255)),
    ("X", "hab_secundaria", (992, 665), 40, (255, 150, 90)),
    ("Y", "hab_terciaria", (1084, 665), 40, (180, 140, 255)),
    ("C", "ultimate", (1176, 665), 40, (255, 216, 90)),
]

_PAUSA_CENTRO = (1238, 38)
_PAUSA_RADIO = 26


def _dentro(punto, centro, radio):
    return math.hypot(punto[0] - centro[0], punto[1] - centro[1]) <= radio


class _TeclasTactiles:
    """Secuencia compatible con pygame.key.get_pressed() con teclas extra."""

    def __init__(self, base):
        self.base = base
        self.real = None
        self.extra = set()
        try:
            self.largo = len(base())
        except Exception:
            self.largo = 512

    def __len__(self):
        return self.largo

    def __getitem__(self, indice):
        if indice in self.extra:
            return True
        real = self.real
        if real is None:
            return False
        try:
            return bool(real[indice])
        except (IndexError, KeyError, TypeError):
            return False


class ControlesTactiles:
    """Estado y dibujado de los controles en pantalla."""

    def __init__(self):
        self.activo = False
        self.iniciado = False
        self.en_juego = False
        self.disparando = False

        self._joy_id = None
        self._joy_vec = (0.0, 0.0)
        self._joy_knob = (0.0, 0.0)
        self._boton_por_dedo = {}
        self._pulsos = {}
        self._objetivo = None
        self._toque_inicial = (0.0, 0.0)
        self._toque_actual = (0.0, 0.0)

        self._wrapper = None
        self._fuente = None
        self._fuente_g = None

    # ------------------------------------------------------------------
    # INICIALIZACION
    # ------------------------------------------------------------------
    def iniciar(self):
        """Activa los controles. Solo hace algo en Android."""
        if self.iniciado or not ES_ANDROID:
            return
        self.iniciado = True
        self.activo = True
        try:
            pygame.mouse.set_visible(False)
        except pygame.error:
            pass
        original = pygame.key.get_pressed
        self._wrapper = _TeclasTactiles(original)
        pygame.key.get_pressed = lambda: self._wrapper

    def reiniciar(self):
        """Suelta todos los controles (al abrir un menu o empezar partida)."""
        self._joy_id = None
        self._joy_vec = (0.0, 0.0)
        self._joy_knob = (0.0, 0.0)
        self._boton_por_dedo.clear()
        self._pulsos.clear()
        self.disparando = False
        if self._wrapper is not None:
            self._wrapper.extra.clear()

    # ------------------------------------------------------------------
    # ENTRADA
    # ------------------------------------------------------------------
    def _a_logico(self, fx, fy):
        """Convierte coordenadas normalizadas del dedo a 1280x720 logicos.

        Mapeo directo proporcional. Es robusto en Android/SDL2 y evita
        desplazamientos por letterbox/cutout en el calculo de ventana.
        """
        try:
            x = float(fx) * ANCHO
            y = float(fy) * ALTO
        except Exception:
            return fx * ANCHO, fy * ALTO
        # Clamp suave por si el toque cae en barras de letterbox.
        if x < -40: x = -40
        if y < -40: y = -40
        if x > ANCHO + 40: x = ANCHO + 40
        if y > ALTO + 40: y = ALTO + 40
        return x, y

    def _zona_control(self, pos):
        if _dentro(pos, _JOY_CENTRO, _JOY_RADIO + 50):
            return True
        if _dentro(pos, _DISPARO_CENTRO, _DISPARO_RADIO + 12):
            return True
        if _dentro(pos, _PAUSA_CENTRO, _PAUSA_RADIO + 12):
            return True
        for _clave, _accion, centro, radio, _color in _HABILIDADES:
            if _dentro(pos, centro, radio + 10):
                return True
        return False

    def _tecla_evento(self, accion):
        codigo = preferencias.tecla(accion)
        if codigo is None:
            return None
        return pygame.event.Event(pygame.KEYDOWN, key=codigo, unicode="", mod=0)

    def _procesar_finger(self, evento):
        """Procesa un evento FINGER* y devuelve eventos de teclado a inyectar."""
        generados = []
        try:
            dedo = getattr(evento, "finger", getattr(evento, "touch", 0))
        except Exception:
            dedo = 0
        pos = self._a_logico(evento.x, evento.y)
        tipo = evento.type

        if tipo == _FINGER_DOWN:
            self._toque_inicial = pos
            self._toque_actual = pos
            if _dentro(pos, _PAUSA_CENTRO, _PAUSA_RADIO + 12):
                ev = self._tecla_evento("pausa")
                if ev is not None:
                    generados.append(ev)
                self._pulsos["pausa"] = 6
                return generados
            if _dentro(pos, _DISPARO_CENTRO, _DISPARO_RADIO + 12):
                self.disparando = True
                self._boton_por_dedo[dedo] = "disparo"
                self._pulsos["disparo"] = 4
                return generados
            for clave, accion, centro, radio, _color in _HABILIDADES:
                if _dentro(pos, centro, radio + 10):
                    ev = self._tecla_evento(accion)
                    if ev is not None:
                        generados.append(ev)
                    self._boton_por_dedo[dedo] = clave
                    self._pulsos[clave] = 8
                    return generados
            if _dentro(pos, _JOY_CENTRO, _JOY_RADIO + 50):
                self._joy_id = dedo
                self._actualizar_joystick(pos)
            return generados

        if tipo == _FINGER_MOTION:
            self._toque_actual = pos
            if dedo == self._joy_id:
                self._actualizar_joystick(pos)
            return generados

        if tipo == _FINGER_UP:
            control = self._boton_por_dedo.pop(dedo, None)
            if control == "disparo" or dedo == "disparo":
                self.disparando = False
            if dedo == self._joy_id:
                self._joy_id = None
                self._joy_vec = (0.0, 0.0)
                self._joy_knob = (0.0, 0.0)
                if self._wrapper is not None:
                    self._wrapper.extra.clear()
            return generados

        return generados

    def _actualizar_joystick(self, pos):
        dx = pos[0] - _JOY_CENTRO[0]
        dy = pos[1] - _JOY_CENTRO[1]
        distancia = math.hypot(dx, dy)
        if distancia < 8:
            self._joy_vec = (0.0, 0.0)
            self._joy_knob = (0.0, 0.0)
            return
        limite = _JOY_RADIO
        if distancia > limite:
            dx = dx / distancia * limite
            dy = dy / distancia * limite
            distancia = limite
        self._joy_knob = (dx, dy)
        if distancia < _JOY_RADIO * 0.22:
            self._joy_vec = (0.0, 0.0)
            return
        self._joy_vec = (dx / limite, dy / limite)

    def filtrar_eventos(self, eventos):
        """Convierte eventos tactiles y evita que los botones simulen clics.

        En Android descartamos los MOUSE* sinteticos de SDL (pueden venir
        desfasados en algunos dispositivos) y generamos clicks de mouse con
        la posicion calculada desde FINGER* para menus/botones.
        """
        if not self.activo:
            return eventos
        salida = []
        for evento in eventos:
            if evento.type in (_FINGER_DOWN, _FINGER_UP, _FINGER_MOTION):
                try:
                    dedo = getattr(evento, "finger", getattr(evento, "touch", 0))
                except Exception:
                    dedo = 0
                pos = self._a_logico(evento.x, evento.y)
                pos_i = (int(pos[0]), int(pos[1]))
                era_control = (self._zona_control(pos) or dedo == self._joy_id
                               or dedo in self._boton_por_dedo)
                salida.extend(self._procesar_finger(evento))
                # Para toques fuera de controles, generar mouse con posicion corregida.
                if evento.type == _FINGER_DOWN:
                    if not era_control:
                        salida.append(pygame.event.Event(
                            pygame.MOUSEBUTTONDOWN,
                            {"pos": pos_i, "button": 1, "touch": True}))
                elif evento.type == _FINGER_UP:
                    if not era_control:
                        salida.append(pygame.event.Event(
                            pygame.MOUSEBUTTONUP,
                            {"pos": pos_i, "button": 1, "touch": True}))
                elif evento.type == _FINGER_MOTION:
                    if not era_control and dedo != self._joy_id:
                        salida.append(pygame.event.Event(
                            pygame.MOUSEMOTION,
                            {"pos": pos_i, "rel": (0, 0), "buttons": (1, 0, 0), "touch": True}))
                continue
            # Descartar mouse sintetico en Android (usamos los FINGER* mapeados).
            if evento.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
                continue
            salida.append(evento)
        return salida

    def actualizar(self, jugador=None, enemigos=None):
        """Refresca el estado del joystick y del apuntado automatico."""
        if not self.activo:
            return
        if self._wrapper is not None:
            try:
                self._wrapper.real = self._wrapper.base()
            except Exception:
                self._wrapper.real = None
            self._wrapper.extra.clear()
            if jugador is not None and self.esta_vivo(jugador) and self.en_juego:
                vx, vy = self._joy_vec
                if abs(vx) > 0.32:
                    self._wrapper.extra.add(
                        preferencias.tecla("derecha" if vx > 0 else "izquierda"))
                if abs(vy) > 0.32:
                    self._wrapper.extra.add(
                        preferencias.tecla("abajo" if vy > 0 else "arriba"))

        for clave in list(self._pulsos):
            self._pulsos[clave] -= 1
            if self._pulsos[clave] <= 0:
                del self._pulsos[clave]

        self._objetivo = None
        if jugador is not None and enemigos:
            mejor = None
            menor = float("inf")
            px, py = jugador.rect.centerx, jugador.rect.centery
            for enemigo in enemigos:
                if getattr(enemigo, "vida", 1) <= 0:
                    continue
                d = math.hypot(enemigo.rect.centerx - px,
                               enemigo.rect.centery - py)
                if d < menor:
                    menor = d
                    mejor = enemigo
            if mejor is not None:
                self._objetivo = (mejor.rect.centerx, mejor.rect.centery)

    @staticmethod
    def esta_vivo(jugador):
        try:
            return jugador.esta_vivo()
        except Exception:
            return True

    def direccion_apuntado(self, jugador):
        """Direccion normalizada hacia el enemigo mas cercano (auto-aim)."""
        dx = dy = 0.0
        if self._objetivo is not None:
            dx = self._objetivo[0] - jugador.rect.centerx
            dy = self._objetivo[1] - jugador.rect.centery
        if dx == 0 and dy == 0:
            dx, dy = self._joy_vec
        if dx == 0 and dy == 0:
            dx, dy = 1.0, 0.0
        distancia = math.hypot(dx, dy)
        if distancia == 0:
            return 1.0, 0.0
        return dx / distancia, dy / distancia

    # ------------------------------------------------------------------
    # DIBUJADO
    # ------------------------------------------------------------------
    def _fuentes(self):
        if self._fuente is None:
            try:
                self._fuente = pygame.font.Font(None, 30)
                self._fuente_g = pygame.font.Font(None, 44)
            except pygame.error:
                self._fuente = None
                self._fuente_g = None
        return self._fuente, self._fuente_g

    def _circulo(self, pantalla, centro, radio, relleno, borde, grosor=2):
        capa = pygame.Surface((radio * 2 + 4, radio * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(capa, relleno, (radio + 2, radio + 2), radio)
        pygame.draw.circle(capa, borde, (radio + 2, radio + 2), radio, grosor)
        pantalla.blit(capa, (centro[0] - radio - 2, centro[1] - radio - 2))

    def dibujar(self, pantalla, jugador=None):
        """Dibuja joystick, botones y ayudas visuales."""
        if not self.activo or not self.en_juego:
            return
        fuente, fuente_g = self._fuentes()

        # ---- Joystick ----
        self._circulo(pantalla, _JOY_CENTRO, _JOY_RADIO, (20, 26, 40, 120),
                      (120, 170, 220, 160))
        pygame.draw.circle(pantalla, (70, 100, 140),
                           (int(_JOY_CENTRO[0] + self._joy_knob[0]),
                            int(_JOY_CENTRO[1] + self._joy_knob[1])),
                           _JOY_KNOB)
        pygame.draw.circle(pantalla, (180, 220, 255),
                           (int(_JOY_CENTRO[0] + self._joy_knob[0]),
                            int(_JOY_CENTRO[1] + self._joy_knob[1])),
                           _JOY_KNOB, 2)

        # ---- Disparo ----
        activo = self.disparando or "disparo" in self._pulsos
        relleno = (255, 150, 60, 150) if activo else (40, 40, 50, 120)
        borde = (255, 200, 90) if activo else (200, 160, 110)
        self._circulo(pantalla, _DISPARO_CENTRO, _DISPARO_RADIO, relleno, borde, 3)
        if fuente_g is not None:
            texto = fuente_g.render("FUEGO", True, (255, 240, 210))
            pantalla.blit(texto, ( _DISPARO_CENTRO[0] - texto.get_width() // 2,
                                   _DISPARO_CENTRO[1] - texto.get_height() // 2))

        # ---- Habilidades ----
        estados = self._estados_habilidades(jugador)
        for clave, _accion, centro, radio, color in _HABILIDADES:
            listo = estados.get(clave, True)
            pulsado = clave in self._pulsos
            if pulsado:
                relleno = (*color, 190)
            elif listo:
                relleno = (30, 36, 52, 160)
            else:
                relleno = (24, 24, 30, 120)
            borde = color if (listo or pulsado) else (90, 96, 110)
            self._circulo(pantalla, centro, radio, relleno, borde, 3)
            if fuente is not None:
                txt = fuente.render(clave, True,
                                    (10, 12, 18) if pulsado else color)
                pantalla.blit(txt, (centro[0] - txt.get_width() // 2,
                                    centro[1] - txt.get_height() // 2))

        # ---- Pausa ----
        pulsado = "pausa" in self._pulsos
        self._circulo(pantalla, _PAUSA_CENTRO, _PAUSA_RADIO,
                      (40, 44, 60, 170) if not pulsado else (220, 180, 90, 200),
                      (210, 220, 240))
        for dx in (-6, 6):
            pygame.draw.rect(pantalla, (240, 245, 255),
                             (_PAUSA_CENTRO[0] + dx - 3,
                              _PAUSA_CENTRO[1] - 8, 6, 16),
                             border_radius=2)

    def _estados_habilidades(self, jugador):
        """Devuelve {tecla: listo} segun los cooldowns de la clase actual."""
        estados = {"Z": True, "X": True, "Y": True, "C": True}
        if jugador is None:
            return estados
        clase = getattr(jugador, "clase", "")
        if clase == "Vampira":
            estados["Z"] = getattr(jugador, "manto_cooldown", 0) <= 0
            estados["X"] = getattr(jugador, "drenaje_cooldown", 0) <= 0
            estados["Y"] = getattr(jugador, "murcielago_cooldown", 0) <= 0
        elif clase == "Guerrera":
            estados["Z"] = getattr(jugador, "corte_cooldown", 0) <= 0
            estados["X"] = getattr(jugador, "embestida_cooldown", 0) <= 0
            estados["Y"] = getattr(jugador, "acometida_cooldown", 0) <= 0
        elif clase == "Asesina":
            estados["Z"] = getattr(jugador, "paso_cooldown", 0) <= 0
            estados["X"] = getattr(jugador, "daga_cooldown", 0) <= 0
            estados["Y"] = getattr(jugador, "humo_cooldown", 0) <= 0
        elif clase == "Maga":
            estados["Z"] = getattr(jugador, "teletransporte_cooldown", 0) <= 0
            estados["X"] = getattr(jugador, "habilidad_cooldown", 0) <= 0
            estados["Y"] = getattr(jugador, "descarga_cooldown", 0) <= 0
        elif clase == "Arquera":
            estados["Z"] = getattr(jugador, "flecha_cooldown", 0) <= 0
            estados["X"] = getattr(jugador, "habilidad_cooldown", 0) <= 0
            estados["Y"] = getattr(jugador, "salto_cooldown", 0) <= 0
        elif clase == "Tanque":
            estados["Z"] = getattr(jugador, "grito_cooldown", 0) <= 0
            estados["X"] = getattr(jugador, "habilidad_cooldown", 0) <= 0
            estados["Y"] = getattr(jugador, "aplastar_cooldown", 0) <= 0
        listo_ulti = (getattr(jugador, "ultimate_bar", 0)
                      >= getattr(jugador, "ultimate_max", 1)
                      and not getattr(jugador, "ultimate_activa", False))
        estados["C"] = listo_ulti
        return estados


TOUCH = ControlesTactiles()


def iniciar():
    TOUCH.iniciar()


def direccion_apuntado(jugador):
    """Atajo para que balas.py y principal.py apunten solo en Android."""
    if TOUCH.activo:
        return TOUCH.direccion_apuntado(jugador)
    return None

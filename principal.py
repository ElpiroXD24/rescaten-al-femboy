"""
ARCHIVO: principal.py
Archivo principal del juego "OPERACION: RESCATEN AL FEMBOY".
Contiene la funcion juego() con el loop principal: eventos, logica, colisiones y dibujado.
Las funciones compartidas de efectos visuales, muerte de enemigos y utilidades
se encuentran en ayudantes.py para evitar duplicacion.
"""

import pygame, sys, math, random, traceback, os
import rutas
rutas.preparar_entorno()
import preferencias
import estilo
import actualizador
import android_touch

# Hook de errores: captura excepciones no controladas y las escribe en error.log
def _excepthook(tp, val, tb):
    try:
        ruta_log = rutas.ruta_datos("error.log")
        os.makedirs(os.path.dirname(ruta_log), exist_ok=True)
        with open(ruta_log, "w", encoding="utf-8") as f:
            traceback.print_exception(tp, val, tb, file=f)
    except Exception:
        pass
    sys.__excepthook__(tp, val, tb)
sys.excepthook = _excepthook

from configuracion import (ANCHO, ALTO, FPS, ZONA_SEGURA, TOTAL_DUNGEONS,
                           RETRASO_MENU_NIVEL, RESPIRO_POST_MENU,
                           DIFICULTAD_DEFAULT, MUNDO_ANCHO, MUNDO_ALTO,
                           MUNDO_RECT, COMPROBAR_ACTUALIZACIONES_AL_INICIAR)
from camara import Camara
from jugador import Jugador
from enemigos import (EnemigoExplosivo, EnemigoDivisor, EnemigoInvocador, BossCargador, BossInvocador, BossExplosivo, BossSupremo, DragonFinal, mantener_fuera_de_zona)
from balas import SistemaDisparo, Bala, DrenajeVitalBala
from oleadas import SistemaOleadas
from fondos import FondoOleada
from tienda import crear_tiendas
from interfaz import UI
from menu import (menu_principal, seleccionar_clase, seleccionar_dificultad,
                  seleccionar_slot, menu_pausa, game_over, nivel_subida,
                  esperar_tecla, pantalla_victoria, rescate_cutscene,
                  intro_story, pantalla_recompensa_pesadilla,
                  vampira_permanente, _musica_menu_iniciada)
from guardado import guardar_partida, cargar_partida
import recompensas
import cuentas

# Funciones compartidas que reducen la duplicacion en este archivo
from ayudantes import (matar_enemigo, particulas, anillo, espada_efecto,
                       flecha_efecto, burst_ultimate, direccion_teclas,
                       enemigo_mas_cercano, enemigos_en_rango,
                       burst_guerrera, burst_vampira, burst_asesina,
                       burst_maga, burst_arquera, burst_tanque)

pygame.init()
if android_touch.ES_ANDROID:
    # Resolucion logica 1280x720 escalada a la pantalla del movil.
    pantalla = pygame.display.set_mode(
        (ANCHO, ALTO), pygame.FULLSCREEN | pygame.SCALED)
else:
    pantalla = pygame.display.set_mode((ANCHO, ALTO), pygame.FULLSCREEN)
pygame.display.set_caption("OPERACION: RESCATEN AL FEMBOY")
android_touch.iniciar()
reloj = pygame.time.Clock()
font = estilo.fuente(26)       # Fuente pequena para UI
font_g = estilo.fuente(48)     # Fuente grande para menus

# Rutas de musica
RUTA_MUSICA_MENU = "assets/audio/menu.mp3"
RUTA_MUSICA_COMBATE = "assets/audio/combate.mp3"

def _ruta_musica(ruta):
    try:
        r = rutas.ruta(ruta)
        if os.path.exists(r):
            return r
    except Exception:
        pass
    return ruta

def musica_menu():
    """Inicia o cambia a la musica del menu en loop con fundido de entrada."""
    try:
        pygame.mixer.music.load(_ruta_musica(RUTA_MUSICA_MENU))
        preferencias.aplicar_volumenes()
        pygame.mixer.music.play(-1, fade_ms=1500)
    except pygame.error:
        pass

def musica_combate():
    """Inicia la musica de combate con fundido de entrada."""
    try:
        pygame.mixer.music.stop()
        pygame.mixer.music.load(_ruta_musica(RUTA_MUSICA_COMBATE))
        preferencias.aplicar_volumenes()
        pygame.mixer.music.play(-1, fade_ms=1500)
    except pygame.error:
        pass

def dibujar_zona_segura(pantalla, camara=None):
    """Dibuja la zona de descanso cerrada de la esquina superior derecha del mundo."""
    ox = camara.ix if camara is not None else 0
    oy = camara.iy if camara is not None else 0
    z = ZONA_SEGURA.move(-ox, -oy)
    capa = pygame.Surface((z.width, z.height), pygame.SRCALPHA)
    capa.fill((12, 34, 28, 150))
    # Baldosas suaves para que se lea como un refugio
    paso = 40
    for x in range(0, z.width, paso):
        pygame.draw.line(capa, (30, 62, 52, 90), (x, 0), (x, z.height), 1)
    for y in range(0, z.height, paso):
        pygame.draw.line(capa, (30, 62, 52, 90), (0, y), (z.width, y), 1)
    pantalla.blit(capa, (z.x, z.y))
    pygame.draw.rect(pantalla, (90, 225, 175), z, 3, border_radius=18)
    pygame.draw.rect(pantalla, (30, 80, 66), z.inflate(-10, -10), 1, border_radius=14)
    # Esquinas reforzadas
    for cx, cy in ((z.left + 14, z.top + 14), (z.right - 14, z.top + 14),
                   (z.left + 14, z.bottom - 14), (z.right - 14, z.bottom - 14)):
        pygame.draw.circle(pantalla, (120, 240, 190), (cx, cy), 4)
    estilo.texto(pantalla, "ZONA SEGURA", z.x + 20, z.y + 12, tam=24,
                 color=(160, 255, 210), negrita=True)
    estilo.texto(pantalla, "Descanso · Tiendas", z.x + 20, z.y + 39, tam=16,
                 color=(150, 205, 185))
    estilo.texto(pantalla, "Sin enemigos", z.right - 20 -
                 estilo.fuente(15).size("Sin enemigos")[0], z.y + 40,
                 tam=15, color=(130, 190, 170))


def dibujar_minimapa(pantalla, jugador, enemigos, camara):
    """Dibuja un minimapa del mundo con la vista actual, el jugador y enemigos."""
    w = 180
    h = max(80, int(w * MUNDO_ALTO / MUNDO_ANCHO))
    x = 10
    if android_touch.ES_ANDROID:
        # En Android el joystick ocupa la esquina inferior izquierda.
        y = 272
    else:
        y = ALTO - h - 52
    sx = w / MUNDO_ANCHO
    sy = h / MUNDO_ALTO

    panel = pygame.Surface((w, h), pygame.SRCALPHA)
    panel.fill((10, 16, 24, 195))
    # Zona segura
    zr = pygame.Rect(int(ZONA_SEGURA.x * sx), int(ZONA_SEGURA.y * sy),
                     max(2, int(ZONA_SEGURA.width * sx)),
                     max(2, int(ZONA_SEGURA.height * sy)))
    pygame.draw.rect(panel, (60, 190, 145), zr)
    # Enemigos
    for en in enemigos:
        ex = int(en.rect.centerx * sx)
        ey = int(en.rect.centery * sy)
        if en.tipo == "boss":
            pygame.draw.circle(panel, (255, 190, 40), (ex, ey), 3)
        else:
            pygame.draw.circle(panel, (255, 80, 80), (ex, ey), 1)
    # Vista actual de la camara
    vr = pygame.Rect(int(camara.ix * sx), int(camara.iy * sy),
                     max(2, int(ANCHO * sx)), max(2, int(ALTO * sy)))
    pygame.draw.rect(panel, (235, 240, 255), vr, 1)
    # Jugador
    px = int(jugador.rect.centerx * sx)
    py = int(jugador.rect.centery * sy)
    pygame.draw.circle(panel, (110, 200, 255), (px, py), 3)
    pygame.draw.circle(panel, (255, 255, 255), (px, py), 1)

    pantalla.blit(panel, (x, y))
    pygame.draw.rect(pantalla, (95, 115, 145), (x - 2, y - 2, w + 4, h + 4),
                     1, border_radius=4)


def dibujar_intro_oleada(pantalla, numero, timer, total=130):
    """Dibuja el aviso animado de comienzo de oleada con el numero grande."""
    if timer <= 0:
        return
    t = total - timer
    p_in = min(1.0, t / 20.0)
    p_out = min(1.0, timer / 26.0)
    alpha = min(p_in, p_out)
    if alpha <= 0:
        return
    pe = estilo.suavizar(min(1.0, t / 24.0))

    alto_capa = 300
    capa = pygame.Surface((ANCHO, alto_capa), pygame.SRCALPHA)
    cy = alto_capa // 2

    # Banda luminosa horizontal
    ancho_banda = max(2, int(ANCHO * (0.30 + 0.45 * pe)))
    for i in range(alto_capa):
        a = int(150 * (1 - abs(i - cy) / (alto_capa / 2)) * alpha)
        if a > 0:
            pygame.draw.line(capa, (8, 10, 20, a),
                             (ANCHO // 2 - ancho_banda // 2, i),
                             (ANCHO // 2 + ancho_banda // 2, i))

    # Lineas decorativas que se abren
    ancho_linea = int(ANCHO * 0.55 * pe)
    if ancho_linea > 0:
        for dy in (-86, 86):
            pygame.draw.line(capa, (255, 214, 90),
                             (ANCHO // 2 - ancho_linea // 2, cy + dy),
                             (ANCHO // 2 + ancho_linea // 2, cy + dy), 2)

    estilo.texto_animado_centrado(
        capa, "NUEVA OLEADA", cy - 122, progreso=p_in, tipo="wipe",
        tam=26, color=(255, 214, 90), negrita=True)
    estilo.texto_animado_centrado(
        capa, f"MAZMORRA {numero}/{TOTAL_DUNGEONS}", cy + 92,
        progreso=p_in, tipo="fade", tam=24, color=(220, 228, 240),
        negrita=True)

    # Numero grande con pulso y halo
    f_num = estilo.fuente(150, True)
    base = f_num.render(str(numero), True, (255, 232, 150))
    pulso = 1 + 0.035 * math.sin(t * 0.22)
    esc = (0.55 + 0.45 * pe) * pulso
    nw, nh = max(1, int(base.get_width() * esc)), max(1, int(base.get_height() * esc))
    img = pygame.transform.smoothscale(base, (nw, nh))
    halo = pygame.transform.smoothscale(base, (int(nw * 1.18), int(nh * 1.18)))
    halo.fill((255, 170, 40, 0), special_flags=pygame.BLEND_RGBA_ADD)
    halo.set_alpha(int(90 * alpha))
    capa.blit(halo, (ANCHO // 2 - halo.get_width() // 2, cy - halo.get_height() // 2))
    sombra = pygame.transform.smoothscale(
        f_num.render(str(numero), True, (90, 45, 10)), (nw, nh))
    capa.blit(estilo.con_alpha(sombra, int(150 * alpha)),
              (ANCHO // 2 - nw // 2 + 5, cy - nh // 2 + 6))
    capa.blit(estilo.con_alpha(img, int(255 * alpha)),
              (ANCHO // 2 - nw // 2, cy - nh // 2))

    pantalla.blit(estilo.con_alpha(capa, int(255 * alpha)), (0, ALTO // 2 - cy))


# Carga de efectos de sonido (todos respetan el volumen de efectos configurado)
SONIDO_ULTI = preferencias.cargar_sonido("assets/audio/ulti.mp3")
SONIDO_NORMAL = preferencias.cargar_sonido("assets/audio/powerup_normal.mp3")
SONIDO_FIN = preferencias.cargar_sonido("assets/audio/powerup_acabo.mp3")
SONIDO_GAMEOVER = preferencias.cargar_sonido("assets/audio/game_over.mp3")
SONIDO_VICTORIA = preferencias.cargar_sonido("assets/audio/victoria.mp3")
SONIDO_RESCATE = preferencias.cargar_sonido("assets/audio/rescate_femboy.mp3")
preferencias.aplicar_volumenes()


def juego(load_data=None):
    """Loop principal del juego. Inicia partida nueva o carga una existente.
    
    El loop se divide en 3 fases cada frame:
    1. Eventos: teclas de habilidades, pausa, disparo
    2. Actualizacion: movimiento, colisiones, oleadas, efectos
    3. Dibujado: fondo, entidades, UI, efectos visuales
    """

    # ========= CARGA DE PARTIDA EXISTENTE =========
    if load_data:
        d = load_data
        dificultad = str(d.get("dificultad", DIFICULTAD_DEFAULT)).lower()
        jugador = Jugador(d["clase"], dificultad)
        jugador.vida = d["vida"]
        jugador.max_vida = d["max_vida"]
        jugador.ataque = d["ataque"]
        jugador.defensa = d["defensa"]
        jugador.vel = d["vel"]
        jugador.nivel = d["nivel"]
        jugador.exp = d["exp"]
        jugador.oro = d["oro"]
        jugador.regeneracion = d["regeneracion"]
        jugador.contador_regen = d.get("contador_regen", 0)
        jugador.vidas_extra = d["vidas_extra"]
        jugador.score = d["score"]
        jugador.tiempo_vida = d.get("tiempo_vida", 0)
        jugador.enemigos_eliminados = d.get("enemigos_eliminados", 0)
        # Restaurar los bonos meta que estaban activos al guardar la partida.
        jugador.bonus_oro_activo = bool(d.get("bonus_oro_activo", False))
        try:
            jugador.bonus_oro_mult = float(d.get("bonus_oro_mult", 1.0))
        except (TypeError, ValueError):
            jugador.bonus_oro_mult = 1.0
        jugador.vampira_temporal = bool(d.get("vampira_temporal", False))
        # Restaurar la posicion dentro del mundo si el guardado la incluye.
        if "x" in d and "y" in d:
            try:
                jugador.rect.x = int(d["x"])
                jugador.rect.y = int(d["y"])
                jugador.rect.clamp_ip(MUNDO_RECT)
            except (TypeError, ValueError):
                pass
        balas = SistemaDisparo(jugador)
        waves = SistemaOleadas(dificultad)
        waves.oleada = d["oleada"]
        waves.estado = d["estado"]
        waves.enemigos_restantes = d["enemigos_restantes"]
        waves.tiempo_descanso = d["tiempo_descanso"]
        waves.contador_descanso = d["contador_descanso"]
        waves.contador_spawn = d["contador_spawn"]
        waves.spawn_rate = d["spawn_rate"]
        waves.total_enemigos_oleada = d["total_enemigos_oleada"]
        waves.enemigos_muertos_oleada = d["enemigos_muertos_oleada"]
        waves.max_enemigos_pantalla = d["max_enemigos_pantalla"]
        waves.boss_activo = d["boss_activo"]
        waves.boss_spawneado = d["boss_spawneado"]
        # Si el boss ya estaba spawneado, forzar a que se vuelva a crear
        if waves.boss_spawneado and waves.boss_activo:
            waves.boss_spawneado = False
        # Restaurar estados de las tiendas
        tiendas = crear_tiendas()
        for i, t in enumerate(tiendas):
            if i < len(d.get("tiendas", [])):
                for j, m in enumerate(t.mejoras):
                    if j < len(d["tiendas"][i]):
                        m["nivel"] = d["tiendas"][i][j]["nivel"]
                        m["costo"] = d["tiendas"][i][j]["costo"]
    else:
        # ========= NUEVA PARTIDA =========
        clase = seleccionar_clase(pantalla, font)
        if clase is None:
            # El jugador pulso ESC o "Volver": regresar al menu principal
            return
        # La Vampira temporal solo existe para la dificultad Pesadilla.
        vampira_temporal = (clase == "Vampira" and not vampira_permanente())
        if vampira_temporal and not recompensas.vampira_disponible():
            esperar_tecla(pantalla, font,
                          "No te quedan usos temporales de la Vampira.")
            return
        while True:
            dificultad = seleccionar_dificultad(pantalla, font)
            if dificultad is None:
                # El jugador pulso ESC o "Volver" en la dificultad
                return
            if not vampira_temporal or dificultad == "pesadilla":
                break
            esperar_tecla(pantalla, font,
                          "La Vampira temporal solo puede jugar en Pesadilla.")
        intro_story(pantalla, font)
        if vampira_temporal and not recompensas.consumir_vampira():
            esperar_tecla(pantalla, font,
                          "No te quedan usos temporales de la Vampira.")
            return
        jugador = Jugador(clase, dificultad)
        if vampira_temporal:
            jugador.vampira_temporal = True
        # El bono de oro se consume al iniciar una partida nueva.
        bono_activo, bono_mult, _restantes = recompensas.consumir_bonus()
        if bono_activo:
            jugador.bonus_oro_activo = True
            jugador.bonus_oro_mult = bono_mult
        balas = SistemaDisparo(jugador)
        waves = SistemaOleadas(dificultad)
        tiendas = crear_tiendas()

    # Iniciar musica de combate
    global _musica_menu_iniciada
    _musica_menu_iniciada = False  # Al volver al menu, que reinicie la musica del menu
    musica_combate()

    # Variables de estado del juego
    enemigos = []           # Lista de todos los enemigos activos
    acid_pools = []         # Charcos de acido (boss explosivo)
    oleada_anterior = waves.oleada  # Para detectar cambios de oleada
    acid_damage_timer = 0   # Temporizador de danio por acido
    efectos = []            # Lista de efectos visuales activos
    ui = UI(font)
    fondo = FondoOleada()
    # Camara del mundo: se centra en el jugador al iniciar o cargar la partida.
    camara = Camara()
    camara.centrar(jugador.rect)
    pausado = False
    # niveles_vistos arranca True para que NO se muestre el menu de nivel al inicio de la partida
    # Se pone False cuando el jugador sale del descanso, permitiendo que reaparezca al siguiente descanso
    niveles_vistos = True
    tienda_visible = True
    click_raton = None          # Ultimo clic izquierdo (para las tiendas)
    zona_regen_cont = 0         # Regeneracion pasiva dentro de la zona segura
    descanso_prev = False       # Indica si el frame anterior estaba en descanso
    espera_menu = 0             # Frames transcurridos desde que empezo el descanso
    # Particulas doradas que ambientan el cartel de fin de oleada
    particulas_descanso = estilo.ParticulasAmbiente(
        cantidad=52, velocidad=1.1, tam=(1, 3), subir=True,
        colores=((255, 214, 90), (255, 240, 170), (255, 170, 80)))
    # Aviso animado al comenzar cada oleada (numero grande en pantalla)
    oleada_intro_timer = 130
    oleada_intro_num = waves.oleada
    particulas_oleada = estilo.ParticulasAmbiente(
        cantidad=38, velocidad=0.9, tam=(1, 3), subir=True,
        colores=((255, 214, 90), (255, 240, 170), (255, 160, 70)))
    # Estado previo de habilidades (para detectar fin y reproducir sonido)
    _ulti_prev = False
    _manto_prev = _paso_prev = _humo_prev = _grito_prev = False
    _murcielago_prev = _embestida_prev = False
    _corte_prev = False

    # Controles tactiles: empezar con todo suelto y activar el overlay.
    android_touch.TOUCH.reiniciar()
    android_touch.TOUCH.en_juego = True

    # ========= LOOP PRINCIPAL =========
    while True:
        reloj.tick(FPS)
        click_raton = None

        # ===== 1. MANEJO DE EVENTOS =====
        eventos = pygame.event.get()
        eventos = android_touch.TOUCH.filtrar_eventos(eventos)
        for e in eventos:
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()

            if e.type == pygame.KEYDOWN:

                # P: Rendirse y volver al menu
                if e.key == preferencias.tecla("rendirse"):
                    pygame.mixer.music.fadeout(1000)
                    if SONIDO_GAMEOVER: SONIDO_GAMEOVER.play()
                    info_final = waves.get_info()
                    cuentas.registrar_partida(jugador, info_final,
                                              victoria=False)
                    game_over(pantalla, font, jugador, info_final)
                    return

                # ESC: Pausar / abrir menu de pausa
                # En Android el boton de pausa abre el menu directamente (no
                # hay segunda tecla que pulsar).
                if e.key == preferencias.tecla("pausa"):
                    if android_touch.ES_ANDROID or pausado:
                        if not pausado:
                            pausado = True
                            pygame.mixer.music.pause()
                        android_touch.TOUCH.reiniciar()
                        r = menu_pausa(pantalla, font_g)
                        if r == "menu":
                            pygame.mixer.music.stop()
                            return
                        if isinstance(r, tuple) and r[0] == "guardar":
                            guardar_partida(jugador, waves, tiendas, r[1])
                            esperar_tecla(pantalla, font, "Partida guardada!")
                        pausado = False
                        pygame.mixer.music.unpause()
                        pygame.mixer.music.set_volume(preferencias.volumen("musica"))
                    else:
                        pausado = True
                        pygame.mixer.music.pause()

                # F5: Guardado rapido en Slot 1
                if e.key == preferencias.tecla("guardar"):
                    guardar_partida(jugador, waves, tiendas, 1)
                    esperar_tecla(pantalla, font, "Partida guardada en Slot 1!")

                # T: Mostrar/ocultar tiendas en el mapa
                if e.key == preferencias.tecla("tiendas"):
                    tienda_visible = not tienda_visible

                # F11: Alternar pantalla completa
                if e.key == preferencias.tecla("pantalla_completa"):
                    pygame.display.toggle_fullscreen()

                # Disparo con la tecla configurada (ademas del clic y la rueda)
                if (e.key == preferencias.tecla("disparo") and not pausado
                        and jugador.esta_vivo()
                        and not ZONA_SEGURA.colliderect(jugador.rect)):
                    balas.disparar(camara)

                # ================================================================
                # HABILIDADES POR CLASE
                # Cada clase usa Z / X / Y / C para diferentes habilidades.
                # Las teclas tienen cooldown propio y efectos visuales asociados.
                # ================================================================

                # ---- VAMPIRA: Z = Manto (invulnerabilidad 2s + explosion al terminar) ----
                if e.key == preferencias.tecla("hab_primaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Vampira":
                    if jugador.manto_cooldown <= 0 and not jugador.manto_activo:
                        jugador.manto_activo = True
                        jugador.manto_cooldown = 15000
                        jugador.manto_timer = 2000
                        jugador.invulnerable = True
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 20,
                                   (80, 20, 80), vmin=2, vmax=6, tmin=20, tmax=40, smin=3, smax=6)

                # ---- GUERRERA: C = Ultimate Valquiria (+30% ATQ/VEL, lluvia de espadas) ----
                if e.key == preferencias.tecla("ultimate") and not pausado and jugador.esta_vivo() and jugador.clase == "Guerrera":
                    if jugador.ultimate_bar >= jugador.ultimate_max and not jugador.ultimate_activa:
                        jugador.ultimate_activa = True
                        jugador.ultimate_timer = 10000
                        jugador.ultimate_bar = 0
                        jugador.vel = int(jugador.vel_original * 1.3)
                        jugador.ataque = int(jugador.ataque_original * 1.3)
                        if SONIDO_ULTI: SONIDO_ULTI.play()
                        burst_ultimate(efectos, jugador.rect.centerx, jugador.rect.centery,
                                       (255, 200, 50), (255, 200, 50))
                        burst_guerrera(efectos, jugador.rect.centerx, jugador.rect.centery)

                # ---- GUERRERA: Z = Corte (AoE 100px, 2x ATQ) ----
                if e.key == preferencias.tecla("hab_primaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Guerrera":
                    if jugador.corte_cooldown <= 0 and not jugador.corte_activo:
                        jugador.corte_activo = True
                        jugador.corte_timer = 300
                        jugador.corte_cooldown = 3000
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        cx, cy = jugador.rect.center
                        for enemigo in enemigos[:]:
                            if math.hypot(enemigo.rect.centerx - cx, enemigo.rect.centery - cy) < 100:
                                enemigo.vida -= jugador.ataque * 2
                                if enemigo.vida <= 0:
                                    matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                                  carga_ulti=5 if jugador.clase == "Guerrera" else 0)
                        anillo(efectos, cx, cy, 120, (255, 200, 50), timer=25, ancho=5)
                        particulas(efectos, cx, cy, 30, (255, random.randint(150, 220), random.randint(50, 100)),
                                   vmin=3, vmax=8, tmin=15, tmax=25, smin=3, smax=6)

                # ---- ASESINA: Z = Paso Sombrio (teleport 150px + AoE 2.5x ATQ) ----
                if e.key == preferencias.tecla("hab_primaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Asesina":
                    if jugador.paso_cooldown <= 0 and not jugador.paso_activo:
                        dx_p, dy_p = direccion_teclas()
                        ox, oy = jugador.rect.centerx, jugador.rect.centery
                        jugador.rect.centerx = int(jugador.rect.centerx + dx_p * 150)
                        jugador.rect.centery = int(jugador.rect.centery + dy_p * 150)
                        jugador.rect.clamp_ip(MUNDO_RECT)
                        jugador.paso_activo = True
                        jugador.paso_timer = 200
                        jugador.paso_cooldown = 4000
                        jugador.invulnerable = True
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        # Particulas en origen y destino
                        particulas(efectos, ox, oy, 15, (40, 0, 60),
                                   vmin=2, vmax=6, tmin=15, tmax=25, smin=3, smax=6)
                        particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 15,
                                   (80, 0, 100), vmin=2, vmax=6, tmin=15, tmax=25, smin=3, smax=6)
                        # Dano en area al llegar
                        cx, cy = jugador.rect.center
                        for enemigo in enemigos[:]:
                            if math.hypot(enemigo.rect.centerx - cx, enemigo.rect.centery - cy) < 120:
                                enemigo.vida -= jugador.ataque * 2.5
                                if enemigo.vida <= 0:
                                    matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                                  carga_ulti=5 if jugador.clase == "Asesina" else 0)

                # ---- MAGA: Z = Teletransporte (destello 120px) ----
                if e.key == preferencias.tecla("hab_primaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Maga":
                    if jugador.teletransporte_cooldown <= 0:
                        jugador.teletransporte_cooldown = 8000
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        dx_t, dy_t = direccion_teclas()
                        ox, oy = jugador.rect.centerx, jugador.rect.centery
                        jugador.rect.centerx = int(jugador.rect.centerx + dx_t * 120)
                        jugador.rect.centery = int(jugador.rect.centery + dy_t * 120)
                        jugador.rect.clamp_ip(MUNDO_RECT)
                        particulas(efectos, ox, oy, 15, (150, 100, 255),
                                   vmin=2, vmax=5, tmin=10, tmax=20, smin=3, smax=5)
                        particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 15,
                                   (100, 50, 200), vmin=2, vmax=5, tmin=10, tmax=20, smin=3, smax=5)

                # ---- ARQUERA: Z = Flecha Penetrante (4x ATQ, 700px) ----
                if e.key == preferencias.tecla("hab_primaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Arquera":
                    if jugador.flecha_cooldown <= 0 and jugador.esta_vivo():
                        jugador.flecha_cooldown = 8000
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        direccion = android_touch.direccion_apuntado(jugador)
                        if direccion is not None:
                            dx, dy = direccion
                        else:
                            mx, my = pygame.mouse.get_pos()
                            mx += camara.ix
                            my += camara.iy
                            dx = mx - jugador.rect.centerx
                            dy = my - jugador.rect.centery
                            dist = math.hypot(dx, dy)
                            if dist:
                                dx /= dist; dy /= dist
                        balas.balas.append(Bala(jugador.rect.centerx, jugador.rect.centery,
                            dx * 18, dy * 18, jugador.ataque * 4, 700, (200, 255, 100), 8, True))
                        particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 10,
                                   (200, 255, 100), vmin=1, vmax=3, tmin=10, tmax=20, smin=2, smax=4)

                # ---- TANQUE: Z = Grito (+50% DEF 5s) ----
                if e.key == preferencias.tecla("hab_primaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Tanque":
                    if jugador.grito_cooldown <= 0 and not jugador.grito_activo:
                        jugador.grito_activo = True
                        jugador.grito_cooldown = 12000
                        jugador.grito_timer = 5000
                        jugador.defensa = int(jugador.defensa_original * 1.5)
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 250, (255, 200, 50), timer=25, ancho=5)
                        particulas(efectos, cx, cy, 25, (255, 220, 100),
                                   vmin=2, vmax=5, tmin=15, tmax=25, smin=3, smax=6)

                # ---- VAMPIRA: Y = Murcielagos (enjambre 4s, danio 2x ATQ + cura) ----
                if e.key == preferencias.tecla("hab_terciaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Vampira":
                    if jugador.murcielago_cooldown <= 0 and not jugador.murcielago_activo:
                        jugador.murcielago_activo = True
                        jugador.murcielago_cooldown = 25000
                        jugador.murcielago_timer = 4000
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 15,
                                   (60, 20, 60), vmin=1, vmax=4, tmin=15, tmax=30, smin=2, smax=5)

                # ---- GUERRERA: Y = Acometida (carga 100px, 3x ATQ + stun enemigos en la trayectoria) ----
                if e.key == preferencias.tecla("hab_terciaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Guerrera":
                    if jugador.acometida_cooldown <= 0:
                        jugador.acometida_cooldown = 7000
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        dx_g, dy_g = direccion_teclas()
                        if dx_g == 0 and dy_g == 0:
                            dx_g, dy_g = 0, 1  # Default: abajo
                        cx, cy = jugador.rect.center
                        # Mover jugador 100px en la direccion
                        jugador.rect.x += int(dx_g * 100)
                        jugador.rect.y += int(dy_g * 100)
                        jugador.rect.clamp_ip(MUNDO_RECT)
                        # Danio y stun a enemigos en 120px alrededor del destino
                        for enemigo in enemigos[:]:
                            if math.hypot(enemigo.rect.centerx - jugador.rect.centerx,
                                          enemigo.rect.centery - jugador.rect.centery) < 120:
                                enemigo.vida -= jugador.ataque * 3
                                enemigo.stunned = 30
                                particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 6,
                                           (255, 220, 100), vmin=2, vmax=5, tmin=10, tmax=20, smin=3, smax=5)
                                if enemigo.vida <= 0:
                                    matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                                  carga_ulti=5 if jugador.clase == "Guerrera" else 0)
                        # Estela de particulas
                        for _ in range(12):
                            ang = random.uniform(-math.pi / 4, math.pi / 4)
                            v = random.uniform(3, 6)
                            a = math.atan2(dy_g, dx_g) + ang
                            efectos.append({
                                "tipo": "particula",
                                "x": cx + dx_g * 20, "y": cy + dy_g * 20,
                                "dx": math.cos(a) * v, "dy": math.sin(a) * v,
                                "timer": random.randint(10, 20),
                                "color": (255, 200, 50), "tam": random.randint(3, 5),
                            })

                # ---- ASESINA: Y = Humo (invulnerable 2s) ----
                if e.key == preferencias.tecla("hab_terciaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Asesina":
                    if jugador.humo_cooldown <= 0 and not jugador.humo_activo:
                        jugador.humo_activo = True
                        jugador.humo_cooldown = 10000
                        jugador.humo_timer = 2000
                        jugador.invulnerable = True
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 25,
                                   (80, 80, 80), vmin=1, vmax=4, tmin=20, tmax=35, smin=4, smax=8)

                # ---- MAGA: Y = Descarga (rayo 4x ATQ a enemigo mas cercano, cadena a 2 mas) ----
                if e.key == preferencias.tecla("hab_terciaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Maga":
                    if jugador.descarga_cooldown <= 0:
                        jugador.descarga_cooldown = 8000
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        cx, cy = jugador.rect.center
                        # Encontrar hasta 3 enemigos mas cercanos
                        ordenados = sorted(enemigos, key=lambda e: math.hypot(e.rect.centerx - cx, e.rect.centery - cy))
                        for i, enemigo in enumerate(ordenados[:3]):
                            danio = jugador.ataque * (4 if i == 0 else 2)
                            enemigo.vida -= danio
                            enemigo.stunned = 15 if i == 0 else 0
                            color = (100, 150, 255) if i == 0 else (150, 100, 200)
                            particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 8,
                                       color, vmin=2, vmax=5, tmin=10, tmax=20, smin=3, smax=6)
                            if enemigo.vida <= 0:
                                matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                              carga_ulti=5 if jugador.clase == "Maga" else 0)
                        anillo(efectos, cx, cy, 200, (100, 150, 255), timer=15, ancho=3)
                        particulas(efectos, cx, cy, 10, (100, 150, 255),
                                   vmin=1, vmax=4, tmin=10, tmax=20, smin=2, smax=4)

                # ---- ARQUERA: Y = Salto Evasivo (retroceso 100px) ----
                if e.key == preferencias.tecla("hab_terciaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Arquera":
                    if jugador.salto_cooldown <= 0 and jugador.esta_vivo():
                        jugador.salto_cooldown = 6000
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        teclas_s = pygame.key.get_pressed()
                        dx_s = (1 if (preferencias.presionada(teclas_s, "derecha") or
                                      preferencias.presionada(teclas_s, "derecha_alt")) else 0) - \
                               (1 if (preferencias.presionada(teclas_s, "izquierda") or
                                      preferencias.presionada(teclas_s, "izquierda_alt")) else 0)
                        dy_s = (1 if (preferencias.presionada(teclas_s, "abajo") or
                                      preferencias.presionada(teclas_s, "abajo_alt")) else 0) - \
                               (1 if (preferencias.presionada(teclas_s, "arriba") or
                                      preferencias.presionada(teclas_s, "arriba_alt")) else 0)
                        if dx_s == 0 and dy_s == 0:
                            dx_s, dy_s = 0, 1
                        d = math.hypot(dx_s, dy_s)
                        dx_s /= d; dy_s /= d
                        ox, oy = jugador.rect.centerx, jugador.rect.centery
                        jugador.rect.centerx = int(jugador.rect.centerx + dx_s * 100)
                        jugador.rect.centery = int(jugador.rect.centery + dy_s * 100)
                        jugador.rect.clamp_ip(MUNDO_RECT)
                        particulas(efectos, ox, oy, 12, (100, 255, 100),
                                   vmin=2, vmax=4, tmin=10, tmax=18, smin=2, smax=4)

                # ---- TANQUE: Y = Aplastar (3x ATQ + stun 180px) ----
                if e.key == preferencias.tecla("hab_terciaria") and not pausado and jugador.esta_vivo() and jugador.clase == "Tanque":
                    if jugador.aplastar_cooldown <= 0:
                        jugador.aplastar_cooldown = 10000
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 180, (180, 160, 100), timer=30, ancho=6)
                        for enemigo in enemigos[:]:
                            if math.hypot(enemigo.rect.centerx - cx, enemigo.rect.centery - cy) < 180:
                                enemigo.vida -= jugador.ataque * 3
                                enemigo.stunned = 60
                                if enemigo.vida <= 0:
                                    matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                                  carga_ulti=5 if jugador.clase == "Tanque" else 0)
                        particulas(efectos, cx, cy, 20, (200, 180, 120),
                                   vmin=2, vmax=6, tmin=15, tmax=25, smin=3, smax=6)

                # ---- VAMPIRA: C = Frenesi de Sangre (+40% ATQ/VEL, ondas de sangre) ----
                if e.key == preferencias.tecla("ultimate") and not pausado and jugador.esta_vivo() and jugador.clase == "Vampira":
                    if jugador.ultimate_bar >= jugador.ultimate_max and not jugador.ultimate_activa:
                        jugador.ultimate_activa = True
                        jugador.ultimate_timer = 10000
                        jugador.ultimate_bar = 0
                        jugador.invulnerable = True
                        jugador.vel = int(jugador.vel_original * 2.0)
                        jugador.ataque = int(jugador.ataque_original * 2.5)
                        jugador._ulti_pulso = 0
                        if SONIDO_ULTI: SONIDO_ULTI.play()
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 400, (200, 20, 80), timer=60, ancho=8)
                        burst_vampira(efectos, cx, cy)

                # ---- ASESINA: C = Danza Mortal (teleport entre enemigos, explosion final) ----
                if e.key == preferencias.tecla("ultimate") and not pausado and jugador.esta_vivo() and jugador.clase == "Asesina":
                    if jugador.ultimate_bar >= jugador.ultimate_max and not jugador.ultimate_activa:
                        jugador.ultimate_activa = True
                        jugador.ultimate_timer = 3300
                        jugador.ultimate_bar = 0
                        jugador.invulnerable = True
                        jugador.marcas = enemigos_en_rango(enemigos, jugador.rect.centerx,
                                                           jugador.rect.centery, 500)
                        if SONIDO_ULTI: SONIDO_ULTI.play()
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 400, (100, 0, 120), timer=30, ancho=6)
                        burst_asesina(efectos, cx, cy)

                # ---- MAGA: C = Tormenta Arcana (+50% VEL, meteoros 4x ATQ) ----
                if e.key == preferencias.tecla("ultimate") and not pausado and jugador.esta_vivo() and jugador.clase == "Maga":
                    if jugador.ultimate_bar >= jugador.ultimate_max and not jugador.ultimate_activa:
                        jugador.ultimate_activa = True
                        jugador.ultimate_timer = 8000
                        jugador.ultimate_bar = 0
                        jugador.ulti_contador = 0
                        jugador.vel = int(jugador.vel_original * 1.5)
                        if SONIDO_ULTI: SONIDO_ULTI.play()
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 400, (100, 50, 255), timer=60, ancho=8)
                        burst_maga(efectos, cx, cy)

                # ---- ARQUERA: C = Lluvia Celestial (+50% VEL, flechas homing 2x ATQ) ----
                if e.key == preferencias.tecla("ultimate") and not pausado and jugador.esta_vivo() and jugador.clase == "Arquera":
                    if jugador.ultimate_bar >= jugador.ultimate_max and not jugador.ultimate_activa:
                        jugador.ultimate_activa = True
                        jugador.ultimate_timer = 8000
                        jugador.ultimate_bar = 0
                        jugador.ulti_contador = 0
                        jugador.vel = int(jugador.vel_original * 1.5)
                        if SONIDO_ULTI: SONIDO_ULTI.play()
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 400, (100, 255, 100), timer=60, ancho=8)
                        burst_arquera(efectos, cx, cy)

                # ---- TANQUE: C = Muro Inquebrantable (inmune 8s, pulsos aturdidores) ----
                if e.key == preferencias.tecla("ultimate") and not pausado and jugador.esta_vivo() and jugador.clase == "Tanque":
                    if jugador.ultimate_bar >= jugador.ultimate_max and not jugador.ultimate_activa:
                        jugador.ultimate_activa = True
                        jugador.ultimate_timer = 8000
                        jugador.ultimate_bar = 0
                        jugador.ulti_contador = 0
                        jugador.invulnerable = True
                        if SONIDO_ULTI: SONIDO_ULTI.play()
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 400, (255, 200, 50), timer=60, ancho=8)
                        burst_tanque(efectos, cx, cy)

                # ---- Tecla X: Habilidad terciaria (diferente por clase) ----
                if e.key == preferencias.tecla("hab_secundaria") and not pausado:

                    # ASESINA: X = Dagas (8 dagas en abanico)
                    if jugador.clase == "Asesina":
                        if jugador.daga_cooldown <= 0 and jugador.esta_vivo():
                            jugador.daga_cooldown = 6000
                            if SONIDO_NORMAL: SONIDO_NORMAL.play()
                            dx_d, dy_d = direccion_teclas()
                            for i in range(8):
                                spread = math.radians((i - 3.5) * 6)
                                a = math.atan2(dy_d, dx_d) + spread
                                dmg = jugador.ataque * (2 if random.random() < 0.3 else 1)
                                balas.balas.append(Bala(jugador.rect.centerx, jugador.rect.centery,
                                    math.cos(a) * 14, math.sin(a) * 14, dmg, 500, (200, 200, 255), 3, True))
                            particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 12,
                                       (200, 200, 255), vmin=2, vmax=5, tmin=8, tmax=16, smin=2, smax=4)

                    # GUERRERA: X = Embestida (carga 3x vel, danio 3x ATQ)
                    elif jugador.clase == "Guerrera":
                        if jugador.embestida_cooldown <= 0 and not jugador.embestida_activo and jugador.esta_vivo():
                            dx_emb, dy_emb = direccion_teclas()
                            jugador.embestida_activo = True
                            jugador.embestida_timer = 300
                            jugador.embestida_cooldown = 5000
                            if SONIDO_NORMAL: SONIDO_NORMAL.play()
                            jugador.embestida_dx = dx_emb
                            jugador.embestida_dy = dy_emb
                            jugador.vel = jugador.vel_original * 3
                            for _ in range(15):
                                ang = random.uniform(-math.pi / 4, math.pi / 4)
                                v = random.uniform(2, 6)
                                a = math.atan2(dy_emb, dx_emb) + ang
                                efectos.append({
                                    "tipo": "particula",
                                    "x": jugador.rect.centerx - dx_emb * 20,
                                    "y": jugador.rect.centery - dy_emb * 20,
                                    "dx": math.cos(a) * v, "dy": math.sin(a) * v,
                                    "timer": random.randint(10, 20),
                                    "color": (255, random.randint(100, 200), random.randint(0, 50)),
                                    "tam": random.randint(3, 5),
                                })

                    # VAMPIRA: X = Drenaje Vital (proyectil homing, cura 50% danio)
                    elif jugador.clase == "Vampira":
                        if jugador.drenaje_cooldown <= 0 and jugador.esta_vivo():
                            jugador.drenaje_cooldown = 8000
                            if SONIDO_NORMAL: SONIDO_NORMAL.play()
                            objetivo = enemigo_mas_cercano(enemigos, jugador.rect.centerx, jugador.rect.centery)
                            if objetivo:
                                dx = objetivo.rect.centerx - jugador.rect.centerx
                                dy = objetivo.rect.centery - jugador.rect.centery
                            else:
                                mx, my = pygame.mouse.get_pos()
                                mx += camara.ix
                                my += camara.iy
                                dx = mx - jugador.rect.centerx
                                dy = my - jugador.rect.centery
                            dist = math.hypot(dx, dy)
                            if dist:
                                dx /= dist; dy /= dist
                            balas.balas.append(DrenajeVitalBala(jugador.rect.centerx, jugador.rect.centery,
                                dx * 12, dy * 12, jugador.ataque * 2, 400))
                            particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 12,
                                       (120, 0, 80), vmin=1, vmax=4, tmin=10, tmax=20, smin=2, smax=5)

                    # MAGA: X = Explosion (3x ATQ a todos en 200px)
                    elif jugador.usar_habilidad():
                        if jugador.clase == "Maga":
                            if SONIDO_NORMAL: SONIDO_NORMAL.play()
                            for enemigo in enemigos[:]:
                                if math.hypot(enemigo.rect.centerx - jugador.rect.centerx,
                                              enemigo.rect.centery - jugador.rect.centery) < 200:
                                    enemigo.vida -= jugador.ataque * 3
                                    if enemigo.vida <= 0:
                                        matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                                      carga_ulti=5 if jugador.clase == "Maga" else 0)
                            cx, cy = jugador.rect.center
                            anillo(efectos, cx, cy, 200, (180, 50, 255), timer=25, ancho=4)
                            particulas(efectos, cx, cy, 30, (150, 100, 255),
                                       vmin=2, vmax=7, tmin=15, tmax=30, smin=2, smax=5)

                    # ARQUERA: X = Lluvia de Flechas (16 flechas en circulo)
                    elif jugador.clase == "Arquera":
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        for i in range(16):
                            a = math.radians(i * 22.5)
                            balas.balas.append(Bala(jugador.rect.centerx, jugador.rect.centery,
                                math.cos(a) * 12, math.sin(a) * 12, jugador.ataque, 400, (100, 255, 100), 4))
                            flecha_efecto(efectos, jugador.rect.centerx, jugador.rect.centery,
                                          math.cos(a) * 10, math.sin(a) * 10, 12, (100, 255, 100))
                        particulas(efectos, jugador.rect.centerx, jugador.rect.centery, 10,
                                   (200, 255, 200), vmin=1, vmax=3, tmin=8, tmax=16, smin=2, smax=2)

                    # TANQUE: X = Intimidacion (stun 2s a TODOS los enemigos)
                    elif jugador.clase == "Tanque":
                        if SONIDO_NORMAL: SONIDO_NORMAL.play()
                        for enemigo in enemigos:
                            enemigo.stunned = 120
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 250, (255, 255, 100), timer=30, ancho=5)
                        particulas(efectos, cx, cy, 20, (255, 255, random.randint(100, 200)),
                                   vmin=1, vmax=4, tmin=10, tmax=25, smin=2, smax=4)

            # Click izquierdo: disparar, salvo que estemos junto a una tienda
            # o dentro de la zona segura (donde no se puede atacar).
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and not pausado:
                if jugador.esta_vivo():
                    if any(jugador.rect.colliderect(t.rect) for t in tiendas):
                        click_raton = e.pos  # Se usara para comprar en la tienda
                    elif not ZONA_SEGURA.colliderect(jugador.rect):
                        balas.disparar(camara)

            # Rueda del mouse: tambien dispara por defecto (salvo en zona segura)
            if e.type == pygame.MOUSEWHEEL and not pausado and jugador.esta_vivo():
                if (e.y or e.x) and not ZONA_SEGURA.colliderect(jugador.rect):
                    balas.disparar(camara)
            # Compatibilidad: algunos sistemas reportan la rueda como botones 4 y 5
            if (e.type == pygame.MOUSEBUTTONDOWN and e.button in (4, 5)
                    and not pausado and jugador.esta_vivo()
                    and not ZONA_SEGURA.colliderect(jugador.rect)):
                balas.disparar(camara)

        # Controles tactiles: movimiento y disparo automatico al mantener FUEGO.
        android_touch.TOUCH.actualizar(jugador, enemigos)
        if (android_touch.TOUCH.activo and android_touch.TOUCH.disparando
                and not pausado and jugador.esta_vivo()
                and not ZONA_SEGURA.colliderect(jugador.rect)):
            balas.disparar(camara)

        # Teclas actuales para movimiento continuo
        teclas = pygame.key.get_pressed()

        # ===== 2. ACTUALIZACION (solo si no esta en pausa) =====
        if not pausado:
            # El aviso de oleada solo avanza mientras el juego no esta pausado
            if oleada_intro_timer > 0:
                oleada_intro_timer -= 1
            if jugador.esta_vivo():

                # ---- Actualizacion basica del jugador ----
                jugador.mover(teclas)
                jugador.update()
                # La camara sigue al jugador por el mundo grande.
                camara.seguir(jugador.rect)
                # Zona segura: pequena regeneracion mientras el jugador descansa
                if ZONA_SEGURA.contains(jugador.rect):
                    zona_regen_cont += 1
                    if zona_regen_cont >= 60:
                        zona_regen_cont = 0
                        jugador.curar(1)
                else:
                    zona_regen_cont = 0
                # Detectar fin de ultimate y habilidades normales para sonido
                if _ulti_prev and not jugador.ultimate_activa:
                    if SONIDO_FIN: SONIDO_FIN.play()
                _ulti_prev = jugador.ultimate_activa
                if _manto_prev and not jugador.manto_activo:
                    if SONIDO_FIN: SONIDO_FIN.play()
                _manto_prev = jugador.manto_activo
                if _paso_prev and not jugador.paso_activo:
                    if SONIDO_FIN: SONIDO_FIN.play()
                _paso_prev = jugador.paso_activo
                if _humo_prev and not jugador.humo_activo:
                    if SONIDO_FIN: SONIDO_FIN.play()
                _humo_prev = jugador.humo_activo
                if _grito_prev and not jugador.grito_activo:
                    if SONIDO_FIN: SONIDO_FIN.play()
                _grito_prev = jugador.grito_activo
                if _murcielago_prev and not jugador.murcielago_activo:
                    if SONIDO_FIN: SONIDO_FIN.play()
                _murcielago_prev = jugador.murcielago_activo
                if _embestida_prev and not jugador.embestida_activo:
                    if SONIDO_FIN: SONIDO_FIN.play()
                _embestida_prev = jugador.embestida_activo
                if _corte_prev and not jugador.corte_activo:
                    if SONIDO_FIN: SONIDO_FIN.play()
                _corte_prev = jugador.corte_activo
                balas.update()

                # ---- Barra de vida del boss / sistema de oleadas ----
                waves.update(jugador.rect, enemigos)

                # ---- Fin de oleada: espera, menu de nivel y respiro antes de la siguiente ----
                # Deja pasar un momento tras acabar la oleada antes de mostrar el
                # menu de "subiste de nivel" y garantiza un respiro antes de que
                # comience la nueva oleada.
                if waves.en_descanso():
                    if not descanso_prev:
                        espera_menu = 0
                        niveles_vistos = False
                    espera_menu += 1
                    if not niveles_vistos and espera_menu >= RETRASO_MENU_NIVEL:
                        if jugador.niveles_pendientes > 0:
                            for _ in range(jugador.niveles_pendientes):
                                nivel_subida(pantalla, font_g, jugador)
                            jugador.niveles_pendientes = 0
                            # Deja al menos RESPIRO_POST_MENU frames de descanso
                            waves.contador_descanso = min(
                                waves.contador_descanso,
                                max(0, waves.tiempo_descanso - RESPIRO_POST_MENU))
                        niveles_vistos = True
                else:
                    # Al salir del descanso, el menu podra reaparecer en el proximo
                    niveles_vistos = True
                    espera_menu = 0
                descanso_prev = waves.en_descanso()

                # ---- Victoria al completar las 20 mazmorras ----
                if waves.is_game_complete():
                    pygame.mixer.music.fadeout(2000)
                    if SONIDO_RESCATE: SONIDO_RESCATE.play()
                    rescate_cutscene(pantalla, font, jugador)
                    if SONIDO_VICTORIA: SONIDO_VICTORIA.play()
                    info_final = waves.get_info()
                    cuentas.registrar_partida(jugador, info_final,
                                              victoria=True)
                    es_pesadilla = (getattr(jugador, "dificultad", dificultad)
                                    == "pesadilla")
                    if es_pesadilla:
                        # Guardar la recompensa antes de la pantalla de victoria
                        # para que no se pierda si el jugador cierra el juego.
                        recompensas.otorgar_pesadilla()
                    pantalla_victoria(pantalla, font, jugador, info_final)
                    if es_pesadilla:
                        pantalla_recompensa_pesadilla(pantalla, font)
                    return

                # ================================================================
                # ACTUALIZACION DE ULTIMATES ACTIVOS (clase por clase)
                # ================================================================

                # ASESINA: Danza Mortal - teletransporte entre enemigos marcados
                if jugador.clase == "Asesina" and jugador.ultimate_activa:
                    jugador.danza_contador += 1
                    jugador.marcas = [e for e in jugador.marcas if e in enemigos]
                    if jugador.marcas and jugador.danza_contador % 15 == 0:
                        idx = (jugador.danza_indice + 1) % len(jugador.marcas)
                        jugador.danza_indice = idx
                        e = jugador.marcas[idx]
                        ox, oy = jugador.rect.centerx, jugador.rect.centery
                        jugador.rect.center = e.rect.center
                        particulas(efectos, ox, oy, 10, (80, 0, 100),
                                   vmin=2, vmax=5, tmin=10, tmax=20, smin=3, smax=5)
                        particulas(efectos, e.rect.centerx, e.rect.centery, 10,
                                   (150, 0, 200), vmin=2, vmax=5, tmin=10, tmax=20, smin=3, smax=5)
                        e.vida -= jugador.ataque * 3
                        if e.vida <= 0:
                            matar_enemigo(e, enemigos, jugador, waves, efectos,
                                          carga_ulti=5 if jugador.clase == "Asesina" else 0)
                            jugador.marcas.remove(e)
                    # Fin de Danza Mortal: explosion final
                    if not jugador.marcas or jugador.ultimate_timer <= 0:
                        if jugador.ultimate_timer <= 0 or not jugador.marcas:
                            if SONIDO_FIN: SONIDO_FIN.play()
                            cx, cy = jugador.rect.center
                            anillo(efectos, cx, cy, 500, (120, 0, 160), timer=40, ancho=8)
                            particulas(efectos, cx, cy, 60, (150, 0, 120),
                                       vmin=5, vmax=12, tmin=20, tmax=35, smin=4, smax=8)
                            for enemigo in enemigos[:]:
                                if math.hypot(enemigo.rect.centerx - cx, enemigo.rect.centery - cy) < 300:
                                    enemigo.vida -= jugador.ataque * 5
                                    if enemigo.vida <= 0:
                                        matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                                      carga_ulti=5 if jugador.clase == "Asesina" else 0)
                            jugador.ultimate_activa = False
                            jugador.invulnerable = False
                            jugador.marcas.clear()

                # GUERRERA: Valquiria - lluvia de espadas continua sobre la vista
                if jugador.clase == "Guerrera" and jugador.ultimate_activa:
                    if random.random() < 0.15:
                        sx = jugador.rect.centerx + random.randint(
                            -ANCHO // 2 + 50, ANCHO // 2 - 50)
                        sy = jugador.rect.centery - ALTO // 2 - random.randint(0, 120)
                        sx = max(20, min(MUNDO_ANCHO - 20, sx))
                        sy = max(20, min(MUNDO_ALTO - 20, sy))
                        espada_efecto(efectos, sx, sy, 0, random.uniform(6, 12),
                                      50 + random.randint(0, 20),
                                      (255, random.randint(180, 255), random.randint(50, 100)),
                                      jugador.ataque * 2, random.randint(4, 7))

                # VAMPIRA: Frenesi - explosion al terminar manto
                if jugador.clase == "Vampira":
                    if hasattr(jugador, '_manto_prev') and jugador._manto_prev and not jugador.manto_activo:
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 180, (120, 20, 80), timer=30, ancho=5)
                        particulas(efectos, cx, cy, 20, (180, 50, 100),
                                   vmin=2, vmax=6, tmin=15, tmax=30, smin=3, smax=6)
                        for enemigo in enemigos[:]:
                            if math.hypot(enemigo.rect.centerx - cx, enemigo.rect.centery - cy) < 180:
                                enemigo.vida -= jugador.ataque * 3
                                if enemigo.vida <= 0:
                                    matar_enemigo(enemigo, enemigos, jugador, waves, efectos)

                # VAMPIRA: Frenesi - pulsos de sangre periodicos
                if jugador.clase == "Vampira" and jugador.ultimate_activa:
                    jugador._ulti_pulso = getattr(jugador, '_ulti_pulso', 0) + 1
                    if jugador._ulti_pulso >= 30:
                        jugador._ulti_pulso = 0
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 250, (200, 10, 60), timer=15, ancho=6)
                        for enemigo in enemigos[:]:
                            if math.hypot(enemigo.rect.centerx - cx, enemigo.rect.centery - cy) < 250:
                                danio_pulso = jugador.ataque * 3
                                enemigo.vida -= danio_pulso
                                cura_pulso = int(danio_pulso * 0.5)
                                jugador.curar(cura_pulso)
                                particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 8,
                                           (255, random.randint(0, 50), random.randint(50, 150)),
                                           vmin=2, vmax=5, tmin=10, tmax=20, smin=2, smax=5)
                                if enemigo.vida <= 0:
                                    matar_enemigo(enemigo, enemigos, jugador, waves, efectos)

                # MAGA: Tormenta Arcana - meteoros arcanos
                if jugador.clase == "Maga" and jugador.ultimate_activa:
                    jugador.ulti_contador += 1
                    if jugador.ulti_contador >= 15:
                        jugador.ulti_contador = 0
                        objetivos = enemigos_en_rango(enemigos, jugador.rect.centerx,
                                                      jugador.rect.centery, 600)
                        if objetivos:
                            objetivo = random.choice(objetivos)
                            objetivo.vida -= jugador.ataque * 4
                            cx, cy = objetivo.rect.center
                            anillo(efectos, cx, cy, 50, (150, 100, 255), timer=12, ancho=4)
                            particulas(efectos, cx, cy, 10, (150, 100, 255),
                                       vmin=3, vmax=7, tmin=12, tmax=20, smin=3, smax=5)
                            if objetivo.vida <= 0:
                                matar_enemigo(objetivo, enemigos, jugador, waves, efectos)

                # ARQUERA: Lluvia Celestial - flechas homing
                if jugador.clase == "Arquera" and jugador.ultimate_activa:
                    jugador.ulti_contador += 1
                    if jugador.ulti_contador >= 10:
                        jugador.ulti_contador = 0
                        objetivos = enemigos_en_rango(enemigos, jugador.rect.centerx,
                                                      jugador.rect.centery, 600)
                        if objetivos:
                            objetivo = enemigo_mas_cercano(objetivos, jugador.rect.centerx,
                                                          jugador.rect.centery)
                            for _ in range(3):
                                ang = random.uniform(-0.3, 0.3)
                                dx = objetivo.rect.centerx - jugador.rect.centerx
                                dy = objetivo.rect.centery - jugador.rect.centery
                                dist = math.hypot(dx, dy)
                                if dist > 0:
                                    dx /= dist; dy /= dist
                                a = math.atan2(dy, dx) + ang
                                balas.balas.append(Bala(jugador.rect.centerx, jugador.rect.centery,
                                    math.cos(a) * 18, math.sin(a) * 18,
                                    jugador.ataque * 2, 600, (100, 255, 100), 4, True))

                # TANQUE: Muro Inquebrantable - pulsos aturdidores
                if jugador.clase == "Tanque" and jugador.ultimate_activa:
                    jugador.ulti_contador += 1
                    if jugador.ulti_contador >= 30:
                        jugador.ulti_contador = 0
                        cx, cy = jugador.rect.center
                        anillo(efectos, cx, cy, 300, (255, 200, 50), timer=15, ancho=6)
                        for enemigo in enemigos[:]:
                            if math.hypot(enemigo.rect.centerx - cx, enemigo.rect.centery - cy) < 300:
                                enemigo.vida -= jugador.ataque * 2
                                enemigo.stunned = 30
                                particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 5,
                                           (255, 200, 50), vmin=2, vmax=4, tmin=10, tmax=20, smin=2, smax=4)
                                if enemigo.vida <= 0:
                                    matar_enemigo(enemigo, enemigos, jugador, waves, efectos)

                # ---- Seguimiento del estado del manto de Vampira ----
                if jugador.clase == "Vampira":
                    jugador._manto_prev = jugador.manto_activo

                # ---- Homing de Drenaje Vital de Vampira ----
                for bala_obj in balas.balas:
                    if isinstance(bala_obj, DrenajeVitalBala):
                        objetivo = enemigo_mas_cercano(enemigos, bala_obj.x, bala_obj.y)
                        if objetivo:
                            dx = objetivo.rect.centerx - bala_obj.x
                            dy = objetivo.rect.centery - bala_obj.y
                            d = math.hypot(dx, dy)
                            if d > 0:
                                dx /= d; dy /= d
                                bala_obj.dx += (dx - bala_obj.dx) * 0.05
                                bala_obj.dy += (dy - bala_obj.dy) * 0.05
                                s = math.hypot(bala_obj.dx, bala_obj.dy)
                                if s > 0:
                                    bala_obj.dx *= 12 / s
                                    bala_obj.dy *= 12 / s

                # ================================================================
                # HABILIDADES DE JEFES (invocacion, golpe de tierra, nova)
                # ================================================================
                for enemigo in enemigos:
                    if isinstance(enemigo, (BossInvocador, BossSupremo)):
                        if enemigo.invocar(enemigos):
                            particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 15,
                                       (150, 50, 200), vmin=2, vmax=5, tmin=10, tmax=20, smin=3, smax=5)
                    if isinstance(enemigo, (BossExplosivo, BossSupremo)):
                        if enemigo.hacer_golpe(acid_pools):
                            anillo(efectos, enemigo.rect.centerx, enemigo.rect.centery,
                                   100, (255, 100, 0), timer=20, ancho=4)
                    if isinstance(enemigo, (BossSupremo, DragonFinal)):
                        if enemigo.nova(jugador, enemigos):
                            cx, cy = enemigo.rect.center
                            if isinstance(enemigo, DragonFinal):
                                danio_nova = 20
                                if math.hypot(jugador.rect.centerx - cx, jugador.rect.centery - cy) < 400:
                                    jugador.recibir_danio(danio_nova)
                                anillo(efectos, cx, cy, 400, (255, 50, 0), timer=50, ancho=8)
                                particulas(efectos, cx, cy, 50, (255, random.randint(50, 150), 0),
                                           vmin=4, vmax=12, tmin=25, tmax=45, smin=4, smax=8)
                            else:
                                anillo(efectos, cx, cy, 300, (200, 50, 200), timer=40, ancho=6)
                                particulas(efectos, cx, cy, 30, (200, 100, 255),
                                           vmin=3, vmax=8, tmin=20, tmax=35, smin=3, smax=6)

                # ---- Balas de jefes (movimiento + colision con jugador) ----
                for enemigo in enemigos:
                    if hasattr(enemigo, 'balas_boss'):
                        for bala in enemigo.balas_boss[:]:
                            bala["x"] += bala["dx"]
                            bala["y"] += bala["dy"]
                            bala["dist"] += math.hypot(bala["dx"], bala["dy"])
                            if bala["dist"] >= bala["max_dist"]:
                                enemigo.balas_boss.remove(bala)
                                continue
                            if math.hypot(jugador.rect.centerx - bala["x"],
                                          jugador.rect.centery - bala["y"]) < bala["tam"] + 10:
                                jugador.recibir_danio(bala["dmg"])
                                enemigo.balas_boss.remove(bala)
                                particulas(efectos, bala["x"], bala["y"], 5, bala["color"],
                                           vmin=1, vmax=3, tmin=8, tmax=14, smin=2, smax=4)

                # ================================================================
                # ACTUALIZACION DE ENEMIGOS Y COLISIONES
                # ================================================================
                for enemigo in enemigos[:]:
                    enemigo.update(jugador.rect, enemigos)
                    # La zona segura es infranqueable: si un enemigo intenta
                    # entrar (o aparece dentro), se le empuja hacia afuera.
                    mantener_fuera_de_zona(enemigo)

                    # Colision directa jugador-enemigo
                    if jugador.rect.colliderect(enemigo.rect):
                        if jugador.clase == "Guerrera" and jugador.embestida_activo:
                            # Embestida: dania al enemigo en vez de recibir danio
                            enemigo.vida -= jugador.ataque * 3
                            particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 8,
                                       (255, random.randint(100, 200), random.randint(0, 50)),
                                       vmin=2, vmax=5, tmin=8, tmax=16, smin=2, smax=5)
                            if enemigo.vida <= 0:
                                matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                              carga_ulti=5 if jugador.clase == "Guerrera" else 0)
                                continue
                        elif jugador.clase == "Vampira" and jugador.murcielago_activo:
                            # Murcielagos: dania al enemigo y cura al jugador
                            enemigo.vida -= jugador.ataque * 2
                            cura = jugador.ataque
                            if jugador.ultimate_activa:
                                cura = int(cura * 1.3)
                            jugador.curar(cura)
                            particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 5,
                                       (150, 30, 80), vmin=1, vmax=3, tmin=10, tmax=20, smin=2, smax=4)
                            if enemigo.vida <= 0:
                                matar_enemigo(enemigo, enemigos, jugador, waves, efectos)
                                continue
                        else:
                            dmg = enemigo.dmg
                            jugador.recibir_danio(dmg)

                    # EnemigoExplosivo: explosion al acercarse
                    if isinstance(enemigo, EnemigoExplosivo):
                        if enemigo.debe_explotar():
                            if enemigo.explotar(jugador.rect, enemigos):
                                jugador.recibir_danio(enemigo.dmg * 2)
                            enemigos.remove(enemigo)
                            continue

                    # EnemigoInvocador: invoca mini-enemigos
                    if isinstance(enemigo, EnemigoInvocador):
                        if enemigo.puede_invocar():
                            enemigo.invocar_minion(enemigos)

                # ---- Detectar cambio de oleada para limpiar acid pools ----
                if waves.oleada != oleada_anterior:
                    acid_pools.clear()
                    oleada_anterior = waves.oleada
                    # Mostrar el numero de la nueva oleada
                    oleada_intro_timer = 130
                    oleada_intro_num = waves.oleada

                # ---- Pilares de fuego del Dragon Final ----
                for dragon in [e for e in enemigos if isinstance(e, DragonFinal)]:
                    for p in dragon.pilares[:]:
                        if math.hypot(jugador.rect.centerx - p["x"],
                                      jugador.rect.centery - p["y"]) < p["radio"]:
                            jugador.recibir_danio(p.get("danio", 15))

                # ---- Acid pools: temporizador y limpieza ----
                for p in acid_pools[:]:
                    p["timer"] -= 1
                    if p["timer"] <= 0:
                        acid_pools.remove(p)

                acid_damage_timer -= 1
                if acid_damage_timer <= 0:
                    for p in acid_pools:
                        if math.hypot(jugador.rect.centerx - p["x"],
                                      jugador.rect.centery - p["y"]) < p["radio"]:
                            jugador.recibir_danio(p.get("danio", 2))
                            break
                    acid_damage_timer = 30

                # ================================================================
                # COLISIONES BALAS DEL JUGADOR vs ENEMIGOS
                # ================================================================
                for bala_obj in balas.balas[:]:
                    r = bala_obj.get_rect()
                    for enemigo in enemigos[:]:
                        if r.colliderect(enemigo.rect):
                            if enemigo not in bala_obj.hit_enemies:
                                enemigo.vida -= bala_obj.dmg
                                bala_obj.hit_enemies.append(enemigo)

                                # Vampira: curacion por impacto de bala
                                if jugador.clase == "Vampira":
                                    cura = 0
                                    if isinstance(bala_obj, DrenajeVitalBala):
                                        cura = int(bala_obj.dmg * 0.5)
                                    elif jugador.ultimate_activa:
                                        cura = int(bala_obj.dmg * 0.3)
                                    if jugador.ultimate_activa:
                                        cura = int(cura * 1.3)
                                    if cura > 0:
                                        jugador.curar(cura)
                                        particulas(efectos, enemigo.rect.centerx, enemigo.rect.centery, 5,
                                                   (255, 50, 100), vmin=1, vmax=3, tmin=10, tmax=20, smin=2, smax=4)

                                # Remover bala si no es penetrante
                                if not bala_obj.penetrante and bala_obj in balas.balas:
                                    balas.balas.remove(bala_obj)

                            # Muerte del enemigo por bala
                            if enemigo.vida <= 0:
                                # Vampira: sed de sangre (cura por racha)
                                if jugador.clase == "Vampira":
                                    jugador.racha_asesinatos += 1
                                    if jugador.racha_asesinatos > jugador.max_racha:
                                        jugador.max_racha = jugador.racha_asesinatos
                                    cura = min(2 + jugador.racha_asesinatos * 0.5, 20)
                                    if jugador.ultimate_activa:
                                        cura = int(cura * 1.3)
                                    jugador.curar(int(cura))
                                    jugador.ultimate_bar = min(jugador.ultimate_max, jugador.ultimate_bar + 5)

                                # Ganancia de ultimate por clase
                                carga = 3
                                if jugador.clase == "Asesina":
                                    carga = 4
                                elif jugador.clase in ("Guerrera", "Maga", "Arquera", "Tanque"):
                                    carga = 3

                                matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                              carga_ulti=carga)
                            break

                # ================================================================
                # ACTUALIZACION DE EFECTOS VISUALES
                # ================================================================
                for ef in efectos[:]:
                    # Particulas: movimiento lineal
                    if ef["tipo"] == "particula":
                        ef["x"] += ef["dx"]
                        ef["y"] += ef["dy"]
                    # Espadas: movimiento + colision con enemigos
                    elif ef["tipo"] == "espada":
                        ef["x"] += ef["dx"]
                        ef["y"] += ef["dy"]
                        dmg = ef.get("danio", 10)
                        for enemigo in enemigos[:]:
                            if abs(enemigo.rect.centerx - ef["x"]) < 30 and abs(enemigo.rect.centery - ef["y"]) < 30:
                                enemigo.vida -= dmg
                                if enemigo.vida <= 0:
                                    matar_enemigo(enemigo, enemigos, jugador, waves, efectos,
                                                  carga_ulti=5 if jugador.clase == "Guerrera" else 0)
                                ef["timer"] = 0  # Desaparece al impactar
                                break
                        particulas(efectos, ef["x"], ef["y"], 2, ef["color"],
                                   vmin=1, vmax=3, tmin=8, tmax=16, smin=1, smax=3)
                    # Reducir temporizador y eliminar si expiro
                    ef["timer"] -= 1
                    if ef["timer"] <= 0:
                        efectos.remove(ef)

            # ===== MUERTE DEL JUGADOR =====
            if not jugador.esta_vivo():
                if jugador.vidas_extra > 0:
                    jugador.vidas_extra -= 1
                    jugador.vida = jugador.max_vida // 2
                else:
                    jugador.vida = jugador.max_vida // 2
                    slot = seleccionar_slot(pantalla, font, "guardar")
                    if slot is not None:
                        guardar_partida(jugador, waves, tiendas, slot)
                    pygame.mixer.music.fadeout(1000)
                    if SONIDO_GAMEOVER: SONIDO_GAMEOVER.play()
                    info_final = waves.get_info()
                    cuentas.registrar_partida(jugador, info_final,
                                              victoria=False)
                    game_over(pantalla, font, jugador, info_final)
                    return

        # ===== 3. DIBUJADO =====
        # Fondo segun oleada (con parallax mientras la camara sigue al jugador)
        fondo.dibujar(pantalla, camara, waves.oleada)
        # Zona segura de descanso con las tiendas (esquina superior derecha del mundo)
        dibujar_zona_segura(pantalla, camara)

        # Charcos de acido
        for p in acid_pools:
            surf = pygame.Surface((p["radio"] * 2, p["radio"] * 2), pygame.SRCALPHA)
            color = (200, 100, 50, 100) if p.get("danio", 2) > 2 else (50, 200, 50, 100)
            pygame.draw.circle(surf, color, (p["radio"], p["radio"]), p["radio"])
            pantalla.blit(surf, (p["x"] - p["radio"] - camara.ix,
                                 p["y"] - p["radio"] - camara.iy))

        # Enemigos y sus balas de boss
        for enemigo in enemigos:
            enemigo.dibujar(pantalla, camara)
        for enemigo in enemigos:
            if hasattr(enemigo, 'balas_boss'):
                for bala in enemigo.balas_boss:
                    pygame.draw.circle(pantalla, bala["color"],
                                       (int(bala["x"]) - camara.ix,
                                        int(bala["y"]) - camara.iy),
                                       bala["tam"] // 2)

        # Balas del jugador
        balas.dibujar(pantalla, camara)

        # Jugador
        jugador.dibujar(pantalla, camara)

        # ================================================================
        # EFECTOS VISUALES POR CLASE (alrededor del jugador)
        # ================================================================
        # Centro del jugador en el mundo (para generar efectos) y en pantalla
        # (para dibujos directos que no pasan por la lista de efectos).
        wx, wy = jugador.rect.center
        cx, cy = wx - camara.ix, wy - camara.iy

        if jugador.clase == "Guerrera":
            # Corte: arcos de energia
            if jugador.corte_activo:
                prog = min(jugador.corte_timer / 20, 1.0)
                r = max(80 + 20 * (1 - prog), 10)
                for i in range(4):
                    ang = jugador.tiempo_vida * 0.3 + i * math.pi / 2
                    surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
                    alpha = int(120 * prog)
                    pygame.draw.arc(surf, (255, 220, 100, alpha), (0, 0, r*2, r*2),
                                    ang - 0.5 * prog, ang + 0.5 * prog, 4)
                    pantalla.blit(surf, (cx - r, cy - r))
            # Embestida: aura de velocidad
            if jugador.embestida_activo:
                for _ in range(3):
                    ang = random.uniform(-math.pi/4, math.pi/4)
                    v = random.uniform(2, 6)
                    ang_emb = math.atan2(jugador.embestida_dy, jugador.embestida_dx)
                    px = wx + math.cos(ang_emb) * random.randint(-20, 20)
                    py = wy + math.sin(ang_emb) * random.randint(-20, 20)
                    efectos.append({"tipo": "particula", "x": px, "y": py,
                        "dx": math.cos(ang_emb+ang)*v, "dy": math.sin(ang_emb+ang)*v,
                        "timer": random.randint(10, 20), "color": (255, 150, 50), "tam": random.randint(2, 4)})
                surf = pygame.Surface((50, 50), pygame.SRCALPHA)
                pygame.draw.circle(surf, (255, 100, 20, 40), (25, 25), 25)
                pygame.draw.circle(surf, (255, 200, 50, 80), (25, 25), 25, 3)
                pantalla.blit(surf, (cx-25, cy-25))
            # Ultimate: circulo de particulas doradas
            if jugador.ultimate_activa:
                for i in range(8):
                    ang = jugador.tiempo_vida * 0.15 + i * math.pi / 4
                    r = 55 + 8 * math.sin(jugador.tiempo_vida * 0.2 + i)
                    px = cx + math.cos(ang) * r
                    py = cy + math.sin(ang) * r
                    pygame.draw.circle(pantalla, (255, 255, 200, 160), (int(px), int(py)), 3)
                    pygame.draw.circle(pantalla, (255, 200, 50, 80), (int(px), int(py)), 6, 1)
                surf = pygame.Surface((100, 100), pygame.SRCALPHA)
                r2 = 50 + 5 * math.sin(jugador.tiempo_vida * 0.1)
                pygame.draw.circle(surf, (180, 130, 50, 30), (50, 50), r2)
                pygame.draw.circle(surf, (255, 220, 80, 100), (50, 50), r2, 3)
                pantalla.blit(surf, (cx-50, cy-50))

        if jugador.clase == "Asesina" and jugador.ultimate_activa:
            pulso = 8 * math.sin(jugador.tiempo_vida * 0.2)
            for i in range(4):
                ang = jugador.tiempo_vida * 0.15 + i * math.pi / 2
                r = 40 + pulso + 5 * math.sin(jugador.tiempo_vida * 0.1 + i)
                px = cx + math.cos(ang) * (r + 10)
                py = cy + math.sin(ang) * (r + 10)
                pygame.draw.circle(pantalla, (120, 0, 80, 120), (int(px), int(py)), 4)
                pygame.draw.circle(pantalla, (200, 0, 100, 60), (int(px), int(py)), 8, 1)
            surf = pygame.Surface((100, 100), pygame.SRCALPHA)
            r2 = 50 + pulso
            pygame.draw.circle(surf, (80, 0, 60, 25), (50, 50), r2)
            pygame.draw.circle(surf, (150, 0, 100, 80), (50, 50), r2, 2)
            pantalla.blit(surf, (cx-50, cy-50))

        if jugador.clase == "Vampira":
            if jugador.manto_activo:
                pulso = 8 * math.sin(jugador.tiempo_vida * 0.2)
                r = 40 + pulso
                surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
                pygame.draw.circle(surf, (100, 20, 80, 40), (r, r), r)
                pygame.draw.circle(surf, (200, 50, 100, 120), (r, r), r, 3)
                pantalla.blit(surf, (cx-r, cy-r))
            if jugador.murcielago_activo:
                for i in range(4):
                    ang = jugador.tiempo_vida * 0.15 + i * math.pi / 2
                    r = 20 + 5 * math.sin(jugador.tiempo_vida * 0.3 + i)
                    px = cx + math.cos(ang) * 25
                    py = cy + math.sin(ang) * 25
                    surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
                    alpha = 80 + 40 * math.sin(jugador.tiempo_vida * 0.2 + i)
                    pygame.draw.circle(surf, (80, 20, 60, alpha), (r, r), r)
                    pantalla.blit(surf, (px-r, py-r))
            if jugador.ultimate_activa:
                pulso = 10 * math.sin(jugador.tiempo_vida * 0.25)
                r = 50 + pulso
                surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
                pygame.draw.circle(surf, (150, 30, 80, 30), (r, r), r)
                pygame.draw.circle(surf, (255, 80, 120, 100), (r, r), r, 2)
                pantalla.blit(surf, (cx-r, cy-r))
                for i in range(6):
                    ang = jugador.tiempo_vida * 0.2 + i * math.pi / 3
                    px = cx + math.cos(ang) * (r + 5)
                    py = cy + math.sin(ang) * (r + 5)
                    pygame.draw.circle(pantalla, (255, 50, 100), (int(px), int(py)), 3)

        if jugador.clase == "Maga" and jugador.ultimate_activa:
            pulso = 8 * math.sin(jugador.tiempo_vida * 0.25)
            r = 50 + pulso
            surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (80, 50, 200, 30), (r, r), r)
            pygame.draw.circle(surf, (150, 100, 255, 100), (r, r), r, 2)
            pantalla.blit(surf, (cx-r, cy-r))
            for i in range(6):
                ang = jugador.tiempo_vida * 0.2 + i * math.pi / 3
                px = cx + math.cos(ang) * (r + 5)
                py = cy + math.sin(ang) * (r + 5)
                pygame.draw.circle(pantalla, (150, 100, 255), (int(px), int(py)), 3)

        if jugador.clase == "Arquera" and jugador.ultimate_activa:
            for i in range(8):
                ang = jugador.tiempo_vida * 0.15 + i * math.pi / 4
                r = 55 + 5 * math.sin(jugador.tiempo_vida * 0.2 + i)
                px = cx + math.cos(ang) * r
                py = cy + math.sin(ang) * r
                pygame.draw.circle(pantalla, (100, 255, 100, 160), (int(px), int(py)), 3)
            surf = pygame.Surface((100, 100), pygame.SRCALPHA)
            r2 = 50 + 4 * math.sin(jugador.tiempo_vida * 0.1)
            pygame.draw.circle(surf, (50, 180, 50, 25), (50, 50), r2)
            pygame.draw.circle(surf, (100, 255, 100, 80), (50, 50), r2, 2)
            pantalla.blit(surf, (cx-50, cy-50))

        if jugador.clase == "Tanque" and jugador.ultimate_activa:
            pulso = 6 * math.sin(jugador.tiempo_vida * 0.2)
            r = 55 + pulso
            surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (180, 130, 50, 30), (r, r), r)
            pygame.draw.circle(surf, (255, 200, 50, 100), (r, r), r, 3)
            pantalla.blit(surf, (cx-r, cy-r))
            for i in range(4):
                ang = jugador.tiempo_vida * 0.15 + i * math.pi / 2
                px = cx + math.cos(ang) * (r + 8)
                py = cy + math.sin(ang) * (r + 8)
                pygame.draw.circle(pantalla, (255, 200, 50), (int(px), int(py)), 4, 1)

        # ================================================================
        # RENDERIZADO DE EFECTOS (anillos, particulas, espadas, flechas)
        # ================================================================
        ox, oy = camara.ix, camara.iy
        for ef in efectos[:]:
            if ef["tipo"] == "anillo":
                prog = 1 - ef["timer"] / 25
                r = max(1, int(ef.get("max_r", 200) * prog))
                c = ef["color"]
                surf = pygame.Surface((r*2, r*2), pygame.SRCALPHA)
                alpha = max(0, min(255, int(255 * (1 - prog))))
                pygame.draw.circle(surf, (*c, alpha), (r, r), r, ef.get("ancho", 3))
                pantalla.blit(surf, (ef["x"] - ox - r, ef["y"] - oy - r))
            elif ef["tipo"] == "particula":
                c = ef["color"]
                alpha = max(0, min(255, int(255 * ef["timer"] / 30)))
                surf = pygame.Surface((ef["tam"]*2, ef["tam"]*2), pygame.SRCALPHA)
                pygame.draw.circle(surf, (*c, alpha), (ef["tam"], ef["tam"]), ef["tam"])
                pantalla.blit(surf, (ef["x"] - ox - ef["tam"],
                                     ef["y"] - oy - ef["tam"]))
            elif ef["tipo"] == "espada":
                t = ef["tam"]
                alpha = min(255, int(255 * ef["timer"] / 60))
                if alpha > 0:
                    s = pygame.Surface((t*3, t*3), pygame.SRCALPHA)
                    pygame.draw.polygon(s, (*ef["color"], alpha),
                                        [(t*1.5, 0), (0, t*3), (t*3, t*3)])
                    pygame.draw.polygon(s, (255, 255, 200, alpha//2),
                                        [(t*1.5, 0), (t*1.5-2, t*3), (t*1.5+2, t*3)])
                    pantalla.blit(s, (ef["x"] - ox - t*1.5,
                                      ef["y"] - oy - t*1.5))
            elif ef["tipo"] == "flecha":
                prog = ef["timer"] / 12
                ex, ey = ef["x"] - ox, ef["y"] - oy
                x1 = ex + ef["dx"] * (1 - prog)
                y1 = ey + ef["dy"] * (1 - prog)
                x2 = ex + ef["dx"]
                y2 = ey + ef["dy"]
                alpha = max(0, int(255 * prog))
                pygame.draw.line(pantalla, (*ef["color"], alpha), (x1, y1), (x2, y2), 2)

        # ---- Minimapa del mundo ----
        dibujar_minimapa(pantalla, jugador, enemigos, camara)

        # ---- UI del jugador (HUD fijo, no se mueve con la camara) ----
        info = waves.get_info(len(enemigos))
        ui.dibujar_info(pantalla, jugador, info)

        # ---- Tiendas en el mapa (mostrar/ocultar con T) ----
        if not pausado and tienda_visible:
            for tienda in tiendas:
                tienda.dibujar(pantalla, font, camara)
            tc = None
            for tienda in tiendas:
                if jugador.rect.colliderect(tienda.rect):
                    tc = tienda
                    break
            if tc:
                nums = {preferencias.tecla("tienda_1"): 0,
                        preferencias.tecla("tienda_2"): 1,
                        preferencias.tecla("tienda_3"): 2}
                filas = tc.dibujar_menu(pantalla, font, jugador, teclas)
                for k, idx in nums.items():
                    if teclas[k]:
                        tc.indice_seleccionado = idx
                if preferencias.presionada(teclas, "comprar"):
                    tc.comprar(jugador, tc.indice_seleccionado, font)
                    pygame.time.delay(150)
                # Compra con mouse: clic sobre una fila del menu
                if click_raton:
                    for idx, fila in enumerate(filas):
                        if fila.collidepoint(click_raton):
                            tc.indice_seleccionado = idx
                            tc.comprar(jugador, idx, font)
                            pygame.time.delay(120)
                            break
                    click_raton = None

        # ---- Aviso de descanso / fin de oleada ----
        if info["estado"] == "descanso":
            if espera_menu < RETRASO_MENU_NIVEL:
                # Cartel animado con particulas doradas y textos escalonados
                particulas_descanso.actualizar()
                particulas_descanso.dibujar(pantalla)

                p = min(1.0, espera_menu / 28.0)
                pe = estilo.suavizar(p)
                # Banda luminosa detras del titulo
                cy = ALTO // 2 - 30
                ancho_banda = int((ANCHO * 0.72) * pe)
                if ancho_banda > 0:
                    banda = pygame.Surface((ancho_banda, 118), pygame.SRCALPHA)
                    for i in range(118):
                        a = int(70 * (1 - abs(i - 59) / 59.0) * pe)
                        pygame.draw.line(banda, (255, 200, 80, max(0, a)),
                                         (0, i), (ancho_banda, i))
                    pantalla.blit(banda, (ANCHO // 2 - ancho_banda // 2,
                                          cy - 18))

                estilo.texto_animado_centrado(
                    pantalla, "¡OLEADA COMPLETADA!", ALTO // 2 - 62,
                    progreso=p, tipo="glow", tam=52,
                    color=(255, 214, 90), negrita=True)
                estilo.texto_animado_centrado(
                    pantalla, "Preparando recompensas...", ALTO // 2 + 16,
                    progreso=min(1.0, max(0.0, (espera_menu - 22) / 30.0)),
                    tipo="wipe", tam=24, color=(224, 232, 246))
                # Adorno lateral que se abre con la animacion
                if pe > 0.3:
                    ancho_linea = int(240 * pe)
                    for lado in (-1, 1):
                        x0 = ANCHO // 2 + lado * 220
                        pygame.draw.line(pantalla, (255, 214, 90),
                                         (x0, ALTO // 2 + 54),
                                         (x0 + lado * ancho_linea, ALTO // 2 + 54), 2)
            else:
                ui.dibujar_aviso_descanso(pantalla)

        # ---- Aviso animado de inicio de oleada (numero grande) ----
        if oleada_intro_timer > 0:
            particulas_oleada.actualizar()
            particulas_oleada.dibujar(pantalla)
            dibujar_intro_oleada(pantalla, oleada_intro_num, oleada_intro_timer)

        # ---- Controles tactiles (joystick, disparo, habilidades) ----
        if not pausado:
            android_touch.TOUCH.dibujar(pantalla, jugador)

        pygame.display.flip()


def main():
    """Punto de entrada: muestra el menu y arranca juego nuevo o carga partida."""
    # Comprobar actualizaciones en segundo plano para no retrasar el arranque.
    if COMPROBAR_ACTUALIZACIONES_AL_INICIAR:
        actualizador.iniciar_comprobacion()
    while True:
        accion = menu_principal(pantalla, font_g)
        if accion == "jugar":
            juego()
        elif isinstance(accion, tuple) and accion[0] == "cargar":
            data = cargar_partida(accion[1])
            if data:
                juego(data)


if __name__ == "__main__":
    main()
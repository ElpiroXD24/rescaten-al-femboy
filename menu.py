"""
ARCHIVO: menu.py
Contiene todos los menues y pantallas del juego: menu principal, seleccion de clase,
pausa, game over, records, creditos, habilidades, slots de guardado,
cinematica de rescate y pantalla de victoria.
"""

import pygame, sys, os, random, math, threading, time
from configuracion import (ANCHO, ALTO, BLANCO, NEGRO, ROJO, VERDE, AZUL,
                           AMARILLO, CLASES, FPS, TOTAL_DUNGEONS, cargar_img,
                           DIFICULTADES, ORDEN_DIFICULTADES, DIFICULTAD_DEFAULT,
                           obtener_dificultad, ES_ANDROID)
from guardado import cargar_records
import preferencias
import estilo
import actualizador
import version
import android_touch
import rutas
import os

# Cargar sonido de seleccion de opciones (respeta el volumen de efectos guardado)
# Cargar sonido de seleccion de opciones (respeta el volumen de efectos guardado)
def _ruta_sonido_opcion():
    candidatos = [
        rutas.ruta("assets/audio/elegir_opci?n.mp3"),
        rutas.ruta("assets/audio/elegir_opcion.mp3"),
        rutas.ruta("assets/audio", "elegir_opci?n.mp3"),
    ]
    for c in candidatos:
        try:
            if os.path.exists(c):
                return c
        except Exception:
            pass
    # fallback: buscar por prefijo
    try:
        base = rutas.ruta("assets/audio")
        for n in os.listdir(base):
            if n.lower().startswith("elegir_opci"):
                return os.path.join(base, n)
    except Exception:
        pass
    return rutas.ruta("assets/audio/elegir_opci?n.mp3")

SONIDO_OPCION = preferencias.cargar_sonido(_ruta_sonido_opcion())

# Codigo secreto para desbloquear a la Vampira
# En Android no hay teclado fisico, asi que la clase queda disponible.
_vampira_unlocked = ES_ANDROID
_codigo_vampira = "24/12/2010"
_progreso_codigo = 0

# Variable para evitar reiniciar la musica del menu al navegar entre submenus
_musica_menu_iniciada = False

def _cargar_fondo():
    """Intenta cargar una imagen de fondo para los menus.
    Prueba multiples rutas en orden de preferencia; retorna None si ninguna existe.
    """
    # Lista de rutas posibles de imagen de fondo, en orden de preferencia
    for ruta in ["assets/images/fondo_menu.png", "assets/images/fondo_castillo.jpg", "assets/images/fondo1.jpg", "assets/images/fondo2.jpg", "assets/images/fondo3.jpg", "assets/images/fondo4.jpg"]:
        try:
            # Intenta cargar y escalar la imagen al tamano de la pantalla
            ruta_abs = rutas.ruta(ruta)
            img = pygame.image.load(ruta_abs)
            return pygame.transform.scale(img, (ANCHO, ALTO))
        except Exception:
            continue  # Si falla, prueba la siguiente ruta
    return None

# Variable global: fondo cargado una sola vez al importar el modulo
FONDO = _cargar_fondo()

# Fondo para pantallas de game over / victoria
FONDO_MULTI = None
try:
    ruta_pm = rutas.ruta("assets/images/pantalla_multi.png")
    img = pygame.image.load(ruta_pm)
    FONDO_MULTI = pygame.transform.scale(img, (ANCHO, ALTO))
except Exception:
    pass

def _dibujar_fondo(pantalla):
    """Dibuja el fondo (imagen o color negro) en la pantalla."""
    if FONDO:
        pantalla.blit(FONDO, (0, 0))
    else:
        pantalla.fill(NEGRO)


def _fondo_menu(pantalla, alpha=180):
    """Fondo de menu con capa oscura para que resalten los textos."""
    _dibujar_fondo(pantalla)
    estilo.overlay(pantalla, alpha)


def _click_opcion():
    """Reproduce el sonido de seleccion con el volumen configurado."""
    preferencias.reproducir(SONIDO_OPCION)


def _envolver_texto(cadena, fuente, ancho_max):
    """Divide un texto en lineas que caben en ancho_max pixeles."""
    palabras = str(cadena).split()
    lineas = []
    actual = ""
    for palabra in palabras:
        prueba = (actual + " " + palabra).strip()
        if fuente.size(prueba)[0] <= ancho_max or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


_CACHE_IMAGENES = {}


def _imagen_escalada(ruta, ancho_max, alto_max):
    """Carga una imagen y la escala proporcionalmente dentro de un limite.

    El resultado se cachea para no recargar la imagen en cada frame.
    """
    clave = (ruta, int(ancho_max), int(alto_max))
    if clave in _CACHE_IMAGENES:
        return _CACHE_IMAGENES[clave]
    try:
        ruta_abs = rutas.ruta(ruta)
        img = pygame.image.load(ruta_abs).convert_alpha()
    except Exception:
        try:
            img = pygame.image.load(ruta).convert_alpha()
        except Exception:
            _CACHE_IMAGENES[clave] = None
            return None
    escala = min(ancho_max / img.get_width(), alto_max / img.get_height())
    salida = pygame.transform.smoothscale(
        img, (max(1, int(img.get_width() * escala)),
              max(1, int(img.get_height() * escala))))
    _CACHE_IMAGENES[clave] = salida
    return salida


def _entrada(i, ahora, inicio_ms, base_ms=240, paso_ms=70, dur_ms=460):
    """Progreso de entrada animada para el elemento ``i`` del menu."""
    return estilo.progreso_entrada(inicio_ms, base_ms + i * paso_ms, dur_ms,
                                   tiempo_ms=ahora)


def _panel_selector(pantalla, font, titulo, items, y_ini=250, espaciado=65):
    """Panel generico navegable con mouse, flechas y ENTER.
    
    Cada opcion entra con una animacion distinta, las particulas recorren el
    fondo y la opcion activa recibe un barrido de luz.
    Tambien detecta el codigo secreto para desbloquear a la Vampira.
    Retorna el indice elegido.
    """
    global _vampira_unlocked, _progreso_codigo
    sel = 0
    mensaje_codigo = 0
    reloj = pygame.time.Clock()
    arriba = preferencias.tecla("arriba")
    abajo = preferencias.tecla("abajo")
    inicio_ms = pygame.time.get_ticks()
    particulas = estilo.ParticulasAmbiente(
        cantidad=46, velocidad=0.8, tam=(1, 3),
        colores=((255, 190, 110), (255, 120, 90), (255, 232, 160)))
    f_titulo = estilo.fuente(52, True)
    y_titulo = max(40, y_ini - 150)
    ancho_item = min(ANCHO - 120,
                     max(520, max(font.size(i)[0] for i in items) + 120))
    tipo_anim = estilo.anim_pantalla("principal")

    while True:
        ahora = pygame.time.get_ticks()
        _dibujar_fondo(pantalla)
        estilo.overlay(pantalla, 120)
        particulas.actualizar()
        particulas.dibujar(pantalla)

        # Titulo con entrada glow y linea decorativa que se abre
        estilo.titulo(pantalla, titulo, y=y_titulo, tam=52,
                      progreso=estilo.progreso_entrada(inicio_ms, 60, 520,
                                                       tiempo_ms=ahora),
                      tipo="glow", fuente_propia=f_titulo)

        rects = []
        for i, etiqueta in enumerate(items):
            y = y_ini + i * espaciado
            r = pygame.Rect(ANCHO // 2 - ancho_item // 2, y, ancho_item, espaciado - 12)
            rects.append(r)
            hovered = r.collidepoint(pygame.mouse.get_pos())
            p = _entrada(i, ahora, inicio_ms)
            estilo.boton_animado(pantalla, r, etiqueta, activo=(i == sel),
                                 hover=hovered and i != sel,
                                 tam=max(24, font.get_height()),
                                 progreso=p, tipo=tipo_anim,
                                 direccion=-1)

        # Barrido de luz sobre la opcion activa
        if 0 <= sel < len(rects) and _entrada(sel, ahora, inicio_ms) > 0.9:
            estilo.barrido_seleccion(pantalla, rects[sel], ahora)

        # Mensaje del codigo secreto / desbloqueo
        p_msg = estilo.progreso_entrada(inicio_ms, 620, 420, tiempo_ms=ahora)
        if _vampira_unlocked and not ES_ANDROID:
            estilo.texto_animado_centrado(pantalla, "VAMPIRA DESBLOQUEADA", ALTO - 56,
                                          progreso=p_msg, tipo="glow",
                                          tam=26, color=(255, 110, 190), negrita=True)
        elif mensaje_codigo > 0:
            progreso = "*" * _progreso_codigo + "_" * (len(_codigo_vampira) - _progreso_codigo)
            estilo.texto_animado_centrado(pantalla, f"CODIGO: {progreso}", ALTO - 56,
                                          progreso=p_msg, tipo="typewriter",
                                          tam=22, color=(150, 160, 175))
            mensaje_codigo -= 1

        estilo.texto_animado_centrado(
            pantalla, "↑↓ o MOUSE para elegir   ENTER o CLIC para entrar",
            ALTO - 26, progreso=estilo.progreso_entrada(inicio_ms, 700, 400,
                                                        tiempo_ms=ahora),
            tipo="fade", tam=18, color=(150, 160, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos):
                        sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos):
                        sel = i
                        _click_opcion()
                        return sel
            if e.type == pygame.KEYDOWN:
                if e.key == arriba:
                    sel = (sel - 1) % len(items)
                    _click_opcion()
                elif e.key == abajo:
                    sel = (sel + 1) % len(items)
                    _click_opcion()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    _click_opcion()
                    return sel
                # Codigo secreto caracter por caracter
                if not _vampira_unlocked and e.unicode:
                    if e.unicode == _codigo_vampira[_progreso_codigo]:
                        _progreso_codigo += 1
                        mensaje_codigo = 45
                        if _progreso_codigo >= len(_codigo_vampira):
                            _vampira_unlocked = True
                            _progreso_codigo = 0
                            mensaje_codigo = 90
                    else:
                        _progreso_codigo = 0
        reloj.tick(FPS)

def menu_principal(pantalla, font):
    """Menu principal con opciones de juego, cuenta, ajustes y actualizaciones."""
    global _musica_menu_iniciada
    android_touch.TOUCH.en_juego = False
    android_touch.TOUCH.reiniciar()
    # Iniciar musica del menu SOLO si no se ha iniciado antes (evita reinicios al volver de submenus)
    if not _musica_menu_iniciada:
        pygame.mixer.stop()
        pygame.mixer.music.stop()
        try:
            pygame.mixer.music.load(rutas.ruta("assets/audio/menu.mp3"))
            preferencias.aplicar_volumenes()
            pygame.mixer.music.play(-1, fade_ms=1500)
        except pygame.error:
            pass
        _musica_menu_iniciada = True
    # En Android no se muestran Cuenta ni Actualizaciones: no hay servidor
    # local ni autoactualizacion dentro del APK.
    if ES_ANDROID:
        opciones = [
            ("Jugar", "jugar"),
            ("Cargar partida", "cargar"),
            ("Records", "records"),
            ("Habilidades", "habilidades"),
            ("Ajustes", "ajustes"),
            ("Creditos", "creditos"),
            ("Salir", "salir"),
        ]
    else:
        etiqueta_act = "Actualizaciones"
        cache = actualizador.estado_cache()
        if cache and cache.get("ok") and cache.get("hay"):
            etiqueta_act = f"Actualizaciones  (nueva v{cache.get('disponible')})"
        opciones = [
            ("Jugar", "jugar"),
            ("Cargar partida", "cargar"),
            ("Records", "records"),
            ("Cuenta", "cuenta"),
            ("Habilidades", "habilidades"),
            ("Ajustes", "ajustes"),
            (etiqueta_act, "actualizaciones"),
            ("Creditos", "creditos"),
            ("Salir", "salir"),
        ]
    etiquetas = [texto for texto, _accion in opciones]
    espaciado = min(65, max(52, (ALTO - 330) // len(etiquetas)))
    y_ini = max(170, ALTO // 2 - (len(etiquetas) * espaciado) // 2 + 40)
    r = _panel_selector(pantalla, font, "OPERACIÓN: RESCATEN AL FEMBOY",
                        etiquetas, y_ini=y_ini, espaciado=espaciado)
    accion = opciones[r][1]
    if accion == "jugar":
        return "jugar"
    if accion == "cargar":
        slot = seleccionar_slot(pantalla, font, "cargar")
        if slot is not None: return ("cargar", slot)
        return None
    if accion == "records": mostrar_records(pantalla, font)
    if accion == "cuenta": pantalla_cuenta(pantalla, font)
    if accion == "habilidades": mostrar_habilidades(pantalla, font)
    if accion == "ajustes": mostrar_ajustes(pantalla, font)
    if accion == "actualizaciones": pantalla_actualizaciones(pantalla, font)
    if accion == "creditos": creditos(pantalla, font)
    if accion == "salir": pygame.quit(); sys.exit()
    return None

def _recortar(texto, fuente, ancho_max):
    """Recorta un texto con puntos suspensivos si no cabe en ``ancho_max``."""
    texto = str(texto)
    if fuente.size(texto)[0] <= ancho_max:
        return texto
    while texto and fuente.size(texto + "…")[0] > ancho_max:
        texto = texto[:-1]
    return (texto + "…") if texto else "…"


def mostrar_records(pantalla, font):
    """Tabla de records legible, sin solapamientos y adaptable al ancho."""
    records = cargar_records()
    f_titulo = estilo.fuente(56, True)
    f_fila = estilo.fuente(25, True)
    f_puntos = estilo.fuente(25, True)
    f_num = estilo.fuente(24)
    f_peq = estilo.fuente(20)
    colores_clase = {"Guerrera": (255, 200, 50), "Maga": (100, 170, 255),
                     "Arquera": (110, 245, 130), "Tanque": (200, 170, 100),
                     "Asesina": (205, 130, 255), "Vampira": (255, 110, 170)}

    table_w = min(ANCHO - 80, 1320)
    f_cab = estilo.fuente(18 if table_w < 1100 else 20, True)
    table_x = ANCHO // 2 - table_w // 2
    top = 148
    header_h = 50
    row_h = max(48, min(64, (ALTO - top - header_h - 120) // 6))
    visible = max(3, (ALTO - top - header_h - 120) // row_h)
    max_scroll = max(0, len(records) - visible)
    scroll = 0

    # (titulo, proporcion del ancho, alineacion). Los anchos suman 1.0 y cada
    # columna dibuja su contenido dentro de su propio rectangulo, sin invadir
    # a la siguiente.
    columnas = [
        ("#", 0.060, "center"),
        ("NOMBRE", 0.200, "left"),
        ("CLASE", 0.120, "left"),
        ("DIFICULTAD", 0.150, "left"),
        ("PUNTOS", 0.150, "right"),
        ("NIVEL", 0.075, "center"),
        ("MAZMORRA", 0.110, "center"),
        ("FECHA", 0.135, "right"),
    ]
    col_rects = []
    cx = table_x
    for i, (titulo_col, frac, align) in enumerate(columnas):
        cw = (table_w - (cx - table_x)) if i == len(columnas) - 1 \
            else int(table_w * frac)
        col_rects.append((titulo_col, cx, cw, align))
        cx += cw

    reloj = pygame.time.Clock()
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("records")

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 205)
        estilo.titulo(pantalla, "RECORDS", y=26, tam=56,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim, fuente_propia=f_titulo)

        cab = pygame.Rect(table_x, top, table_w, header_h)
        estilo.panel(pantalla, cab, fondo=(28, 32, 46), radio=12)
        for idx_col, (nombre_col, col_x, col_w, align) in enumerate(col_rects):
            p_col = estilo.progreso_entrada(inicio, 120 + idx_col * 40, 360,
                                             tiempo_ms=ahora)
            fh = f_cab
            titulo_aj = _recortar(nombre_col, fh, col_w - 14)
            estilo.linea_animada(
                pantalla, titulo_aj, col_x + (col_w - fh.size(titulo_aj)[0]) // 2,
                top + (header_h - fh.get_height()) // 2, progreso=p_col,
                tipo=tipo_anim, tam=fh.get_height(),
                color=preferencias.color_acento(), negrita=True,
                fuente_propia=fh)

        if not records:
            p_vacio = estilo.progreso_entrada(inicio, 180, 420, tiempo_ms=ahora)
            pv = estilo.suavizar(p_vacio)
            dx_vacio = int(-120 * (1 - pv)) if tipo_anim == "slide" else 0
            dy_vacio = int(40 * (1 - pv)) if tipo_anim == "rise" else 0
            vacio = pygame.Rect(table_x + dx_vacio, top + header_h + 30 + dy_vacio,
                                table_w, 180)
            estilo.panel(pantalla, vacio, fondo=(22, 26, 38), radio=18)
            estilo.texto_animado_centrado(pantalla, "Todavia no hay records.",
                                          vacio.y + 45, progreso=p_vacio,
                                          tipo=tipo_anim, tam=34, negrita=True)
            estilo.texto_animado_centrado(
                pantalla, "¡Juega y se el primero en aparecer aqui!",
                vacio.y + 105, progreso=estilo.progreso_entrada(
                    inicio, 280, 420, tiempo_ms=ahora),
                tipo=tipo_anim, tam=24, color=(170, 180, 200))
        else:
            for i in range(visible):
                idx = scroll + i
                if idx >= len(records):
                    break
                r = records[idx]
                y = top + header_h + 8 + i * row_h
                p_fila = estilo.progreso_entrada(inicio, 150 + i * 45, 360,
                                                 tiempo_ms=ahora)
                pf = estilo.suavizar(p_fila)
                dx = int(-130 * (1 - pf)) if tipo_anim == "slide" else 0
                fila = pygame.Rect(table_x + dx, y, table_w, row_h - 6)

                if idx == 0:
                    fondo, borde = (62, 52, 26), (255, 215, 0)
                elif idx == 1:
                    fondo, borde = (48, 52, 60), (195, 205, 215)
                elif idx == 2:
                    fondo, borde = (58, 40, 28), (205, 145, 85)
                else:
                    fondo = (26, 30, 42) if i % 2 == 0 else (20, 24, 34)
                    borde = (55, 62, 82)
                estilo.panel(pantalla, fila, borde=borde, fondo=fondo,
                             radio=10, sombra=False, ancho=1)
                if idx < 3:
                    pygame.draw.rect(pantalla, borde,
                                     (fila.x + 2, fila.y + 8, 6, fila.height - 16),
                                     border_radius=3)

                nivel = int(r.get("nivel", 0))
                color_nvl = (110, 245, 140) if nivel >= 20 else \
                    (130, 200, 255) if nivel >= 10 else (180, 190, 255)
                oleada = int(r.get("oleada", 0))
                color_maz = (255, 210, 80) if oleada >= 20 else \
                    (170, 245, 120) if oleada >= 15 else (150, 210, 170)
                dif = obtener_dificultad(r.get("dificultad", DIFICULTAD_DEFAULT))
                color_num = (255, 220, 120) if idx == 0 else \
                    (210, 215, 225) if idx < 3 else (130, 145, 165)

                valores = [
                    (f"#{idx + 1}", f_num, color_num, "center"),
                    (str(r.get("nombre", "?")), f_fila, BLANCO, "left"),
                    (str(r.get("clase", "?")), f_num,
                     colores_clase.get(r.get("clase"), (200, 200, 200)), "left"),
                    (dif.get("nombre", DIFICULTAD_DEFAULT), f_num,
                     dif.get("color", (200, 200, 200)), "left"),
                    (f"{int(r.get('puntaje', 0)):,}", f_puntos,
                     (255, 235, 110), "right"),
                    (str(nivel), f_num, color_nvl, "center"),
                    (f"{oleada}/{TOTAL_DUNGEONS}", f_num, color_maz, "center"),
                    (str(r.get("fecha", ""))[:10], f_peq,
                     (145, 155, 175), "right"),
                ]

                cy = fila.centery
                for (nombre_col, col_x, col_w, align), \
                        (txt, f_txt, color_txt, align_txt) in zip(col_rects, valores):
                    if align_txt == "left":
                        txt = _recortar(txt, f_txt, col_w - 14)
                    ancho_t = f_txt.size(txt)[0]
                    if align_txt == "left":
                        px = col_x + 8
                    elif align_txt == "right":
                        px = col_x + col_w - 8 - ancho_t
                    else:
                        px = col_x + col_w // 2 - ancho_t // 2
                    estilo.texto(pantalla, txt, px + dx,
                                 cy - f_txt.get_height() // 2,
                                 color=color_txt, fuente_propia=f_txt)

            if max_scroll > 0:
                bar_y = top + header_h + 8
                track = pygame.Rect(table_x + table_w - 8, bar_y, 6,
                                    visible * row_h - 8)
                pygame.draw.rect(pantalla, (40, 44, 60), track, border_radius=3)
                alto_pulgar = max(30, int(track.height * visible /
                                          max(1, len(records))))
                pos = track.y + int((track.height - alto_pulgar) *
                                    scroll / max_scroll)
                pygame.draw.rect(pantalla, preferencias.color_acento(),
                                 (track.x, pos, track.width, alto_pulgar),
                                 border_radius=3)

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 62, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 360, 420, tiempo_ms=ahora))
        instr = estilo.fuente(19).render(
            "RUEDA / ↑↓: desplazar    CLIC o ESC: volver", True, (150, 160, 180))
        pantalla.blit(instr, (ANCHO - 28 - instr.get_width(), ALTO - 50))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN:
                if e.button == 1 and volver.collidepoint(e.pos):
                    _click_opcion()
                    return
                if e.button == 4: scroll = max(0, scroll - 1)
                if e.button == 5: scroll = min(max_scroll, scroll + 1)
            if e.type == pygame.KEYDOWN:
                if e.key in (preferencias.tecla("pausa"), pygame.K_ESCAPE): return
                if e.key == preferencias.tecla("arriba"): scroll = max(0, scroll - 1)
                if e.key == preferencias.tecla("abajo"): scroll = min(max_scroll, scroll + 1)
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER): return

def mostrar_teclas(pantalla, font):
    """Referencia de controles, siempre Actualizada con las teclas configuradas."""
    def k(accion):
        return preferencias.nombre_tecla(preferencias.tecla(accion))

    entradas = [
        ("MOVIMIENTO", None),
        (f"{k('arriba')} / {k('arriba_alt')}", "Mover arriba"),
        (f"{k('abajo')} / {k('abajo_alt')}", "Mover abajo"),
        (f"{k('izquierda')} / {k('izquierda_alt')}", "Mover izquierda"),
        (f"{k('derecha')} / {k('derecha_alt')}", "Mover derecha"),
        ("", ""),
        ("COMBATE", None),
        (f"CLIC IZQ / RUEDA / {k('disparo')}", "Disparar"),
        (k("hab_primaria"), "Habilidad 1 (según clase)"),
        (k("hab_secundaria"), "Habilidad 2 (según clase)"),
        (k("hab_terciaria"), "Habilidad 3 (según clase)"),
        (k("ultimate"), "Ultimate (barra llena)"),
        ("", ""),
        ("JUEGO", None),
        (k("rendirse"), "Rendirse / volver al menú"),
        (k("pausa"), "Pausa / volver"),
        (k("guardar"), "Guardar partida (Slot 1)"),
        (k("pantalla_completa"), "Alternar pantalla completa"),
        (k("tiendas"), "Mostrar / ocultar tiendas"),
        (k("comprar"), "Comprar mejora"),
        (f"{k('tienda_1')} - {k('tienda_3')}", "Seleccionar mejora en tienda"),
    ]

    f_cab = estilo.fuente(26, True)
    f_tecla = estilo.fuente(27, True)
    f_desc = estilo.fuente(23)
    paso = 46
    alto_contenido = len(entradas) * paso + 150
    max_scroll = max(0, alto_contenido - ALTO + 130)
    scroll = 0
    reloj = pygame.time.Clock()
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("teclas")

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 200)
        estilo.titulo(pantalla, "TECLAS DE CONTROL", y=28, tam=52,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)

        ancho_panel = min(900, ANCHO - 180)
        px = ANCHO // 2 - ancho_panel // 2
        area = pygame.Rect(px, 118, ancho_panel, ALTO - 190)
        estilo.panel(pantalla, area, fondo=(18, 22, 34), radio=18, sombra=False)

        y = 138 - scroll
        recorte = pygame.Rect(area.x + 4, area.y + 4, area.width - 8, area.height - 8)
        idx_fila = 0
        for tecla, desc in entradas:
            p_fila = estilo.progreso_entrada(inicio, 120 + idx_fila * 28, 340,
                                             tiempo_ms=ahora)
            idx_fila += 1
            if y > area.bottom or y + paso < area.y:
                y += paso
                continue
            if tecla == "":
                y += 14
                continue
            if desc is None:
                pygame.draw.line(pantalla, preferencias.color_resaltado(),
                                 (px + 24, y + 26), (px + ancho_panel - 24, y + 26), 2)
                estilo.linea_animada(pantalla, tecla, px + 34, y, progreso=p_fila,
                                     tipo=tipo_anim, tam=26,
                                     color=preferencias.color_acento(),
                                     negrita=True, fuente_propia=f_cab)
            else:
                if recorte.collidepoint((px + 150, y + 20)):
                    estilo.linea_animada(pantalla, tecla, px + 44, y + 4,
                                         progreso=p_fila, tipo=tipo_anim, tam=27,
                                         color=preferencias.color_acento(),
                                         negrita=True, fuente_propia=f_tecla)
                    estilo.linea_animada(pantalla, desc, px + ancho_panel // 2,
                                         y + 8, progreso=p_fila, tipo=tipo_anim,
                                         tam=23, color=(195, 205, 220),
                                         fuente_propia=f_desc)
            y += paso

        if max_scroll > 0:
            track = pygame.Rect(ANCHO - 34, 140, 8, ALTO - 260)
            pygame.draw.rect(pantalla, (40, 44, 60), track, border_radius=4)
            alto_pulgar = max(50, int(track.height * (ALTO - 190) / max(1, alto_contenido)))
            py = track.y + int((track.height - alto_pulgar) * scroll / max_scroll)
            pygame.draw.rect(pantalla, preferencias.color_acento(),
                             (track.x, py, track.width, alto_pulgar), border_radius=4)

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 56, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 320, 420, tiempo_ms=ahora))
        estilo.texto(pantalla, "RUEDA / ↑↓: desplazar", ANCHO - 28, ALTO - 46,
                     tam=19, color=(150, 160, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN:
                if e.button == 1 and volver.collidepoint(e.pos): return
                if e.button == 4: scroll = max(0, scroll - 30)
                if e.button == 5: scroll = min(max_scroll, scroll + 30)
            if e.type == pygame.KEYDOWN:
                if e.key == preferencias.tecla("pausa") or e.key == pygame.K_ESCAPE: return
                if e.key == preferencias.tecla("abajo"): scroll = min(max_scroll, scroll + 30)
                if e.key == preferencias.tecla("arriba"): scroll = max(0, scroll - 30)
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER): return


def mostrar_ajustes(pantalla, font):
    """Menu de ajustes: controles, colores y volumenes."""
    opciones = [
        ("Ver controles", "Consulta todas las teclas actuales"),
        ("Cambiar teclas", "Personaliza cada accion del juego"),
        ("Colores del menu", "Temas y colores personalizados"),
        ("Volumen de efectos", "Ajusta los sonidos del juego"),
        ("Volumen de musica", "Ajusta la musica del juego"),
        ("Restablecer ajustes", "Volver a la configuracion original"),
    ]
    sel = 0
    mensaje = ""
    mensaje_timer = 0
    reloj = pygame.time.Clock()

    def restablecer():
        nonlocal mensaje, mensaje_timer
        preferencias.cargar()["teclas"] = dict(preferencias.TECLAS_DEFAULT)
        preferencias.cargar()["colores"] = dict(preferencias.COLORES_DEFAULT)
        preferencias.cargar()["volumenes"] = dict(preferencias.DEFAULT["volumenes"])
        preferencias.guardar()
        preferencias.aplicar_volumenes()
        mensaje = "Ajustes restablecidos"
        mensaje_timer = 90

    ancho_boton = min(760, ANCHO - 160)
    espaciado = min(82, max(64, (ALTO - 290) // len(opciones)))
    y_ini = max(190, ALTO // 2 - (len(opciones) * espaciado) // 2 + 20)
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("ajustes")

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 200)
        estilo.titulo(pantalla, "AJUSTES", y=40, tam=62,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)
        rects = []
        for i, (nombre, desc) in enumerate(opciones):
            r = pygame.Rect(ANCHO // 2 - ancho_boton // 2, y_ini + i * espaciado,
                            ancho_boton, espaciado - 16)
            rects.append(r)
            p = estilo.progreso_entrada(inicio, 150 + i * 70, 420, tiempo_ms=ahora)
            estilo.boton_animado(pantalla, r, nombre, activo=(i == sel),
                                 hover=estilo.hover(r) and i != sel, tam=30,
                                 progreso=p, tipo=tipo_anim)
            estilo.texto_animado_centrado(pantalla, desc, r.bottom - 26,
                                          progreso=p, tipo=tipo_anim, tam=18,
                                          color=(155, 168, 190))

        if mensaje_timer > 0:
            estilo.texto_centrado(pantalla, mensaje, ALTO - 100, tam=24,
                                  color=(130, 240, 170), negrita=True)
            mensaje_timer -= 1

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 60, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 620, 420, tiempo_ms=ahora))
        estilo.texto(pantalla, "↑↓ / MOUSE: elegir   ENTER / CLIC: entrar",
                     ANCHO - 28, ALTO - 50, tam=19, color=(150, 160, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos): sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos): return
                elegido = next((i for i, r in enumerate(rects) if r.collidepoint(e.pos)), None)
                if elegido is not None:
                    sel = elegido
                    _click_opcion()
                    if sel == 5: restablecer()
                    else: accion(sel, pantalla, font)
            if e.type == pygame.KEYDOWN:
                if e.key == preferencias.tecla("arriba"):
                    sel = (sel - 1) % len(opciones); _click_opcion()
                elif e.key == preferencias.tecla("abajo"):
                    sel = (sel + 1) % len(opciones); _click_opcion()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    _click_opcion()
                    if sel == 5: restablecer()
                    else: accion(sel, pantalla, font)
                elif e.key == preferencias.tecla("pausa") or e.key == pygame.K_ESCAPE:
                    return


def accion(indice, pantalla, font):
    """Abre la pantalla de ajustes correspondiente."""
    if indice == 0: mostrar_teclas(pantalla, font)
    elif indice == 1:
        if ES_ANDROID:
            esperar_tecla(pantalla, font,
                          "En Android usa los botones tactiles de la partida.")
            return
        ajustar_teclas(pantalla, font)
    elif indice == 2: ajustar_colores(pantalla, font)
    elif indice == 3: ajustar_volumen(pantalla, font, "efectos")
    elif indice == 4: ajustar_volumen(pantalla, font, "musica")


def ajustar_teclas(pantalla, font):
    """Pantalla para reasignar teclas con mouse, flechas y ENTER."""
    pares = preferencias.ETIQUETAS_TECLAS
    f_nom = estilo.fuente(25)
    f_tec = estilo.fuente(26, True)
    fila_h = 52
    visible = max(4, (ALTO - 250) // fila_h)
    max_scroll = max(0, len(pares) - visible)
    sel = 0
    scroll = 0
    capturando = False
    mensaje = ""
    reloj = pygame.time.Clock()
    ancho_panel = min(900, ANCHO - 180)
    px = ANCHO // 2 - ancho_panel // 2
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("cambiar_teclas")

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 210)
        estilo.titulo(pantalla, "CAMBIAR TECLAS", y=25, tam=52,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)
        area = pygame.Rect(px, 116, ancho_panel, ALTO - 190)
        estilo.panel(pantalla, area, fondo=(18, 22, 34), radio=16, sombra=False)

        rects = []
        for i in range(scroll, min(len(pares), scroll + visible)):
            accion_id, etiqueta = pares[i]
            y = area.y + 14 + (i - scroll) * fila_h
            r = pygame.Rect(px + 14, y, ancho_panel - 28, fila_h - 6)
            rects.append((i, r))
            p = estilo.progreso_entrada(inicio, 130 + (i - scroll) * 45, 360,
                                        tiempo_ms=ahora)
            pe = estilo.suavizar(p)
            dy = int(30 * (1 - pe)) if tipo_anim == "rise" else 0
            rd = r.move(0, dy)
            activo = i == sel
            color = preferencias.color_acento() if activo else (180, 190, 210)
            pygame.draw.rect(pantalla, preferencias.color_resaltado() if activo else (26, 30, 44),
                             rd, border_radius=10)
            pygame.draw.rect(pantalla, color, rd, 1 if activo else 0, border_radius=10)
            estilo.texto(pantalla, etiqueta, rd.x + 18, rd.y + 11, tam=25,
                         color=color, negrita=activo, fuente_propia=f_nom)
            valor = "PRESIONA UNA TECLA..." if capturando and activo else \
                    preferencias.nombre_tecla(preferencias.tecla(accion_id))
            caja = pygame.Rect(rd.right - 210, rd.y + 6, 196, rd.height - 12)
            pygame.draw.rect(pantalla, (10, 14, 24), caja, border_radius=8)
            pygame.draw.rect(pantalla, color, caja, 1, border_radius=8)
            estilo.texto(pantalla, valor, caja.centerx, caja.y + 8, tam=26,
                         color=(255, 240, 160) if capturando and activo else color,
                         centrado=True, negrita=True, fuente_propia=f_tec)

        if max_scroll > 0:
            track = pygame.Rect(ANCHO - 30, 140, 8, ALTO - 270)
            pygame.draw.rect(pantalla, (40, 44, 60), track, border_radius=4)
            pulgar = max(40, int(track.height * visible / len(pares)))
            py = track.y + int((track.height - pulgar) * scroll / max_scroll)
            pygame.draw.rect(pantalla, preferencias.color_acento(),
                             (track.x, py, track.width, pulgar), border_radius=4)

        if mensaje:
            estilo.texto_centrado(pantalla, mensaje, ALTO - 108, tam=22,
                                  color=(255, 190, 120))
        elif capturando:
            estilo.texto_centrado(pantalla, "Esc para cancelar", ALTO - 108, tam=22,
                                  color=(160, 170, 190))

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 58, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 360, 420, tiempo_ms=ahora))
        estilo.texto(pantalla, "CLIC / ENTER: cambiar   ↑↓: elegir",
                     ANCHO - 28, ALTO - 48, tam=19, color=(150, 160, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()

            if capturando:
                if e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_ESCAPE:
                        capturando = False
                        mensaje = "Cambio cancelado"
                    else:
                        destino = pares[sel][0]
                        duplicado = next((et for fid, et in pares
                                          if fid != destino and preferencias.tecla(fid) == e.key), None)
                        if duplicado:
                            mensaje = f"Esa tecla ya la usa: {duplicado}"
                        else:
                            preferencias.asignar_tecla(destino, e.key)
                            mensaje = f"Asignada {preferencias.nombre_tecla(e.key)} a {pares[sel][1]}"
                            _click_opcion()
                        capturando = False
                continue

            if e.type == pygame.MOUSEMOTION:
                for i, r in rects:
                    if r.collidepoint(e.pos): sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos): return
                if e.button == 4: scroll = max(0, scroll - 1)
                if e.button == 5: scroll = min(max_scroll, scroll + 1)
                for i, r in rects:
                    if r.collidepoint(e.pos):
                        sel = i
                        capturando = True
                        mensaje = ""
            if e.type == pygame.KEYDOWN:
                if e.key == preferencias.tecla("arriba"):
                    sel = (sel - 1) % len(pares); _click_opcion()
                    if sel < scroll: scroll = sel
                elif e.key == preferencias.tecla("abajo"):
                    sel = (sel + 1) % len(pares); _click_opcion()
                    if sel >= scroll + visible: scroll = sel - visible + 1
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    capturando = True
                    mensaje = ""
                elif e.key == pygame.K_ESCAPE or e.key == preferencias.tecla("pausa"):
                    return


def ajustar_colores(pantalla, font):
    """Cambia el tema y los colores del menu con flechas, ENTER o mouse."""
    filas = [
        ("tema", "Tema del menu", None),
        ("acento", "Color principal", "acento"),
        ("texto", "Color del texto", "texto"),
        ("resaltado", "Color de seleccion", "resaltado"),
        ("panel", "Fondo de paneles", "panel"),
        ("boton", "Color de botones", "boton"),
    ]
    f_nom = estilo.fuente(28)
    sel = 0
    reloj = pygame.time.Clock()
    ancho_panel = min(860, ANCHO - 170)
    px = ANCHO // 2 - ancho_panel // 2
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("colores")

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 210)
        estilo.titulo(pantalla, "COLORES DEL MENU", y=32, tam=56,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)
        area = pygame.Rect(px, 130, ancho_panel, 6 * 76 + 30)
        estilo.panel(pantalla, area, fondo=(20, 24, 36), radio=18, sombra=False)
        rects = []
        for i, (clave, etiqueta, color_key) in enumerate(filas):
            y = area.y + 14 + i * 76
            r = pygame.Rect(px + 16, y, ancho_panel - 32, 68)
            rects.append(r)
            p = estilo.progreso_entrada(inicio, 130 + i * 60, 380, tiempo_ms=ahora)
            pe = estilo.suavizar(p)
            dx = int(-110 * (1 - pe)) if tipo_anim == "slide" else 0
            rd = r.move(dx, 0)
            activo = i == sel
            pygame.draw.rect(pantalla, preferencias.color_resaltado() if activo else (28, 32, 46),
                             rd, border_radius=12)
            pygame.draw.rect(pantalla, preferencias.color_acento() if activo else (55, 62, 80),
                             rd, 2 if activo else 1, border_radius=12)
            estilo.texto(pantalla, etiqueta, rd.x + 22, rd.y + 19, tam=28,
                         color=preferencias.color_texto() if activo else (185, 195, 215),
                         negrita=activo, fuente_propia=f_nom)

            if color_key:
                muestra = pygame.Rect(rd.right - 290, rd.y + 14, 54, 40)
                pygame.draw.rect(pantalla, preferencias.color(color_key), muestra, border_radius=10)
                pygame.draw.rect(pantalla, (230, 230, 230), muestra, 1, border_radius=10)
                valor = str(preferencias.color(color_key))
            else:
                valor = preferencias.cargar()["colores"].get("tema", "Personalizado")
            estilo.texto(pantalla, valor, rd.centerx + 20, rd.y + 20, tam=22,
                         color=(180, 195, 215), centrado=True)
            izq = pygame.Rect(rd.right - 216, rd.y + 14, 40, 40)
            der = pygame.Rect(rd.right - 60, rd.y + 14, 40, 40)
            estilo.flecha(pantalla, izq, "izq", estilo.hover(izq),
                          progreso=p, tipo=tipo_anim)
            estilo.flecha(pantalla, der, "der", estilo.hover(der),
                          progreso=p, tipo=tipo_anim)

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 60, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 560, 420, tiempo_ms=ahora))
        estilo.texto(pantalla, "← → / CLIC en las flechas: cambiar",
                     ANCHO - 28, ALTO - 50, tam=19, color=(150, 160, 180))
        pygame.display.flip()

        def ciclar(delta):
            clave = filas[sel][0]
            if clave == "tema":
                temas = list(preferencias.TEMAS.keys())
                actual = preferencias.cargar()["colores"].get("tema", "Aurora")
                idx = temas.index(actual) if actual in temas else 0
                preferencias.aplicar_tema(temas[(idx + delta) % len(temas)])
            else:
                preferencias.cambiar_color(clave, delta)
            _click_opcion()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos): sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos): return
                for i, r in enumerate(rects):
                    if not r.collidepoint(e.pos): continue
                    sel = i
                    izq = pygame.Rect(r.right - 216, r.y + 14, 40, 40)
                    der = pygame.Rect(r.right - 60, r.y + 14, 40, 40)
                    if izq.collidepoint(e.pos): ciclar(-1)
                    elif der.collidepoint(e.pos): ciclar(1)
                    else: ciclar(1)
            if e.type == pygame.KEYDOWN:
                if e.key == preferencias.tecla("arriba"):
                    sel = (sel - 1) % len(filas); _click_opcion()
                elif e.key == preferencias.tecla("abajo"):
                    sel = (sel + 1) % len(filas); _click_opcion()
                elif e.key == preferencias.tecla("izquierda"): ciclar(-1)
                elif e.key in (preferencias.tecla("derecha"), pygame.K_RETURN, pygame.K_KP_ENTER): ciclar(1)
                elif e.key == pygame.K_ESCAPE or e.key == preferencias.tecla("pausa"): return


def ajustar_volumen(pantalla, font, canal):
    """Ajusta el volumen de efectos o musica con barra interactiva."""
    titulo = "VOLUMEN DE EFECTOS" if canal == "efectos" else "VOLUMEN DE MUSICA"
    reloj = pygame.time.Clock()
    ancho_panel = min(760, ANCHO - 160)
    px = ANCHO // 2 - ancho_panel // 2
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("volumen")

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 215)
        estilo.titulo(pantalla, titulo, y=55, tam=58,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)
        area = pygame.Rect(px, 200, ancho_panel, 250)
        estilo.panel(pantalla, area, fondo=(20, 24, 36), radio=20)
        valor = preferencias.volumen(canal)
        p_barra = estilo.progreso_entrada(inicio, 180, 420, tiempo_ms=ahora)
        barra = pygame.Rect(px + 50, 320, ancho_panel - 100, 46)
        estilo.barra(pantalla, barra, valor, etiqueta=f"{int(valor * 100)}%")
        estilo.texto_animado_centrado(
            pantalla, "← → para ajustar   CLIC en la barra para elegir el nivel",
            area.bottom - 45, progreso=p_barra, tipo=tipo_anim, tam=22,
            color=(165, 178, 200))
        mute = pygame.Rect(px + ancho_panel // 2 - 90, area.bottom + 30, 180, 50)
        estilo.boton_animado(pantalla, mute, "SILENCIAR",
                             hover=estilo.hover(mute), tam=24,
                             progreso=estilo.progreso_entrada(inicio, 320, 420,
                                                              tiempo_ms=ahora),
                             tipo=tipo_anim)
        volver = estilo.boton_volver(
            pantalla, y=ALTO - 64, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 420, 420, tiempo_ms=ahora))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos): return
                if mute.collidepoint(e.pos):
                    preferencias.cambiar_volumen(canal, 0.0)
                    _click_opcion()
                elif barra.collidepoint(e.pos):
                    preferencias.cambiar_volumen(canal, (e.pos[0] - barra.x) / barra.width)
                    _click_opcion()
            if e.type == pygame.KEYDOWN:
                if e.key == preferencias.tecla("izquierda"):
                    preferencias.cambiar_volumen(canal, valor - 0.05); _click_opcion()
                elif e.key == preferencias.tecla("derecha"):
                    preferencias.cambiar_volumen(canal, valor + 0.05); _click_opcion()
                elif e.key == preferencias.tecla("arriba") or e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    preferencias.cambiar_volumen(canal, valor + 0.1); _click_opcion()
                elif e.key == preferencias.tecla("abajo"):
                    preferencias.cambiar_volumen(canal, valor - 0.1); _click_opcion()
                elif e.key == pygame.K_ESCAPE or e.key == preferencias.tecla("pausa"): return


def creditos(pantalla, font):
    """Pantalla de creditos con la Vampira en grande y el agradecimiento."""
    f_titulo = estilo.fuente(48, True)
    f_linea = estilo.fuente(32, True)
    f_gracias = estilo.fuente(28)
    vampira = _imagen_escalada("assets/images/vampira.png",
                               int(ANCHO * 0.34), int(ALTO * 0.56))
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("creditos")
    particulas = estilo.ParticulasAmbiente(
        cantidad=30, velocidad=0.6, tam=(1, 2), subir=True,
        colores=((255, 140, 195), (255, 190, 120), (255, 230, 170)))

    while True:
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 205)
        particulas.actualizar(0.7)
        particulas.dibujar(pantalla)
        estilo.titulo(pantalla, "CRÉDITOS", y=34, tam=56,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)

        panel_r = pygame.Rect(60, 130, ANCHO - 120, ALTO - 230)
        estilo.panel(pantalla, panel_r, fondo=(18, 22, 36), radio=24)

        # Mitad derecha reservada para la imagen de la Vampira
        ancho_texto = int(panel_r.width * 0.56) if vampira else panel_r.width - 80
        x_texto = panel_r.x + 40
        separador_x = panel_r.x + ancho_texto + 20
        if vampira:
            pygame.draw.line(pantalla, (55, 64, 88),
                             (separador_x, panel_r.y + 30),
                             (separador_x, panel_r.bottom - 30), 2)

        lineas = [
            ("SOLO OBED Y UZIEL TRABAJARON,", preferencias.color_acento()),
            ("LEONARDO NO HIZO NADA", preferencias.color_acento()),
            ("AUNQUE DIGA QUE ES DEL EQUIPO", (255, 120, 120)),
        ]
        y = panel_r.y + 44
        for idx, (texto_linea, color) in enumerate(lineas):
            p = estilo.progreso_entrada(inicio, 220 + idx * 110, 440,
                                        tiempo_ms=ahora)
            estilo.linea_animada(pantalla, texto_linea, x_texto, y, progreso=p,
                                 tipo=tipo_anim, tam=32,
                                 color=estilo.tono_animado(p, color),
                                 negrita=True, fuente_propia=f_linea)
            y += 58

        # Agradecimiento especial, con ajuste de linea automatico
        y += 10
        pygame.draw.line(pantalla, (70, 82, 110), (x_texto, y - 10),
                         (x_texto + ancho_texto - 40, y - 10), 1)
        y += 16
        gracias = ("Gracias a papi Vicente existe el juego, "
                   "un grande el vro")
        for idx, linea in enumerate(_envolver_texto(gracias, f_gracias,
                                                     ancho_texto - 40)):
            p = estilo.progreso_entrada(inicio, 620 + idx * 120, 460,
                                        tiempo_ms=ahora)
            estilo.linea_animada(pantalla, linea, x_texto, y, progreso=p,
                                 tipo="typewriter", tam=28,
                                 color=estilo.tono_animado(p, (255, 208, 120)),
                                 negrita=True, fuente_propia=f_gracias)
            y += 38

        # Imagen grande de la Vampira a un lado de los creditos
        if vampira:
            area_x = separador_x + 24
            area_w = panel_r.right - area_x - 28
            img_x = area_x + (area_w - vampira.get_width()) // 2
            img_y = panel_r.centery - vampira.get_height() // 2
            p_img = estilo.suavizar(estilo.progreso_entrada(inicio, 700, 650,
                                                            tiempo_ms=ahora))
            halo = pygame.Surface((vampira.get_width() + 60,
                                   vampira.get_height() + 60), pygame.SRCALPHA)
            pygame.draw.ellipse(halo, (255, 80, 150, int(40 * p_img)),
                                halo.get_rect())
            pantalla.blit(estilo.con_alpha(halo, 255), (img_x - 30, img_y - 30))
            img_v = vampira if p_img >= 1 else estilo.con_alpha(vampira,
                                                               int(255 * p_img))
            pantalla.blit(img_v, (img_x, img_y))
            estilo.texto_animado_centrado(
                pantalla, "VAMPIRA", img_y + vampira.get_height() + 12,
                progreso=estilo.progreso_entrada(inicio, 1050, 420,
                                                 tiempo_ms=ahora),
                tipo="glow", tam=22, color=(255, 120, 185), negrita=True)

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 64, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 1150, 420, tiempo_ms=ahora))
        pygame.display.flip()
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and volver.collidepoint(e.pos):
                return
            if e.type == pygame.KEYDOWN and (e.key == pygame.K_ESCAPE or
                                             e.key == preferencias.tecla("pausa") or
                                             e.key in (pygame.K_RETURN, pygame.K_KP_ENTER)):
                return


def mostrar_habilidades(pantalla, font):
    """Muestra la pantalla de habilidades de todas las clases, navegable con flechas."""
    font_grande = estilo.fuente(48, True)
    font_med = estilo.fuente(34, True)
    font_peq = estilo.fuente(26)

    # Diccionario anidado con todas las habilidades de cada clase
    # Estructura: {clase: {tecla+nombre: descripcion}}
    HABILIDADES = {
        "Guerrera": {
            "Z Corte": "Golpe giratorio. Daña 2x ATQ en area 100px. +5 ult por kill. CD: 3s",
            "X Embestida": "Carga hacia adelante a 3x vel. Colision hace 3x ATQ. CD: 5s",
            "Y Acometida": "Carga 100px. 3x ATQ + stun 0.5s a enemigos en 120px. CD: 7s",
            "C Espadas Celestiales": "ULTIMATE: +30% ATQ/VEL 10s, lluvia de espadas 2-3x ATQ",
        },
        "Maga": {
            "Z Teletransporte": "Destello magico. Teletransporte 120px en la direccion. CD: 8s",
            "X Explosion": "Explosion arcana. 3x ATQ a todos en 200px. CD: 6s",
            "Y Descarga": "Rayo 4x ATQ al enemigo mas cercano, cadena a 2 mas (2x ATQ). CD: 8s",
            "C Tormenta Arcana": "ULTIMATE: +50% VEL 8s, meteoros arcanos 4x ATQ cada 0.25s",
        },
        "Arquera": {
            "Z Flecha Penetrante": "Flecha imbuida. 4x ATQ, 700px, atraviesa enemigos. CD: 8s",
            "X Lluvia de Flechas": "Dispara 16 flechas en circulo, 1x ATQ c/u. CD: 5s",
            "Y Salto Evasivo": "Salto atras. Retroceso 100px para esquivar. CD: 6s",
            "C Lluvia Celestial": "ULTIMATE: +50% VEL 8s, flechas homing 2x ATQ cada 0.17s",
        },
        "Tanque": {
            "Z Grito de Guerra": "Grito motivador. +50% DEF por 5s. CD: 12s",
            "X Intimidacion": "rugido aterrador. Stun 2s a TODOS los enemigos. CD: 8s",
            "Y Aplastar": "Golpe tectonic. 3x ATQ y stun 1s en 180px. CD: 10s",
            "C Muro Inquebrantable": "ULTIMATE: inmune 8s, pulso aturdidor 2x ATQ cada 0.5s",
        },
        "Asesina": {
            "Z Paso Sombrío": "Salto sombrio. Teleport 150px + AoE 2.5x ATQ. Invulnerable 200ms. CD: 4s",
            "X Dagas": "Lanza 8 dagas en abanico, 1x ATQ (30% crit 2x). CD: 6s",
            "Y Humo": "Bomba de humo. Invulnerable 2s. CD: 10s",
            "C Danza Mortal": "ULTIMATE: invulnerable, golpea 3x ATQ, explosion final 5x ATQ",
        },
        "Vampira": {
            "Z Manto Sombrío": "Manto vampirico. Invulnerable 2s, explosion 3x ATQ al terminar. CD: 15s",
            "X Drenaje Vital": "Proyectil drenante. 2x ATQ homing, cura 50% del danio. CD: 8s",
            "Y Murciélagos": "Enjambre de murcielagos. 4s, danio 2x ATQ en contacto, cura ATQ. CD: 25s",
            "C Frenesí de Sangre": "ULTIMATE: +40% ATQ/VEL 8s, curaciones 1.3x, ondas de sangre",
        },
    }

    # Filtrar clases disponibles (Vampira solo si esta desbloqueada)
    clases = [c for c in list(HABILIDADES.keys()) if c != "Vampira" or _vampira_unlocked]
    sel = 0
    reloj = pygame.time.Clock()
    inicio = pygame.time.get_ticks()
    inicio_clase = inicio
    tipo_anim = estilo.anim_pantalla("habilidades")
    # Cache de sprites cargados para no recargar imagenes cada frame
    _sprites_cache = {}
    # Mapeo de nombre de clase a archivo de imagen
    _archivos_clase = {"Guerrera":"guerrera.png","Maga":"maga.png","Arquera":"arquera.png","Asesina":"asesina.png","Tanque":"thank.png","Vampira":"vampira.png"}

    def cambiar_clase(delta):
        nonlocal sel, inicio_clase
        sel = (sel + delta) % len(clases)
        inicio_clase = pygame.time.get_ticks()
        _click_opcion()

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 205)
        estilo.titulo(pantalla, "HABILIDADES POR CLASE", y=24, tam=50,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)

        nom = clases[sel]
        estilo.texto_animado_centrado(
            pantalla, nom, 106,
            progreso=estilo.progreso_entrada(inicio_clase, 20, 420,
                                             tiempo_ms=ahora),
            tipo=tipo_anim, tam=46, color=preferencias.color_acento(),
            negrita=True, fuente_propia=font_grande)

        panel_r = pygame.Rect(70, 165, min(880, ANCHO - 320), ALTO - 270)
        estilo.panel(pantalla, panel_r, fondo=(20, 24, 38), radio=20)

        archivo = _archivos_clase.get(nom)
        if archivo:
            if archivo not in _sprites_cache:
                _sprites_cache[archivo] = cargar_img(archivo, (160, 160))
            sprite = _sprites_cache[archivo]
            if sprite:
                sx, sy = ANCHO - 230, 170
                pantalla.blit(sprite, (sx, sy))
                pygame.draw.rect(pantalla, preferencias.color_acento(), (sx, sy, 160, 160), 2,
                                 border_radius=12)

        habs = HABILIDADES[nom]
        y = panel_r.y + 26
        for idx_hab, (key, desc) in enumerate(habs.items()):
            p = estilo.progreso_entrada(inicio_clase, 90 + idx_hab * 80, 380,
                                        tiempo_ms=ahora)
            estilo.linea_animada(pantalla, key, panel_r.x + 28, y, progreso=p,
                                 tipo=tipo_anim, tam=34,
                                 color=preferencias.color_acento(), negrita=True,
                                 fuente_propia=font_med)
            estilo.linea_animada(pantalla, desc, panel_r.x + 28, y + 38,
                                 progreso=p, tipo=tipo_anim, tam=25,
                                 color=(200, 210, 225), fuente_propia=font_peq)
            y += 88

        stats = CLASES[nom]
        estilo.linea_animada(
            pantalla,
            f"HP {stats['vida']}   ATQ {stats['ataque']}   DEF {stats['defensa']}   VEL {stats['vel']}",
            panel_r.x + 28, panel_r.bottom - 42,
            progreso=estilo.progreso_entrada(inicio_clase, 420, 380,
                                             tiempo_ms=ahora),
            tipo=tipo_anim, tam=25, color=(130, 200, 255),
            fuente_propia=font_peq)

        ancho_nav = 220
        izq = pygame.Rect(ANCHO // 2 - ancho_nav - 12, ALTO - 70, ancho_nav, 50)
        der = pygame.Rect(ANCHO // 2 + 12, ALTO - 70, ancho_nav, 50)
        p_nav = estilo.progreso_entrada(inicio, 260, 420, tiempo_ms=ahora)
        estilo.boton_animado(pantalla, izq, "ATRÁS", hover=estilo.hover(izq),
                             tam=24, progreso=p_nav, tipo=tipo_anim)
        estilo.boton_animado(pantalla, der, "SIGUIENTE", hover=estilo.hover(der),
                             tam=24, progreso=p_nav, tipo=tipo_anim)
        estilo.texto_animado_centrado(
            pantalla, "← → / CLIC para cambiar de clase   ESC: volver",
            ALTO - 110, progreso=p_nav, tipo=tipo_anim, tam=19,
            color=(150, 160, 180))
        volver = estilo.boton_volver(pantalla, y=ALTO - 70, tipo=tipo_anim,
                                     progreso=p_nav)

        pygame.display.flip()
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos): return
                if estilo.es_clic(e, izq): cambiar_clase(-1)
                elif estilo.es_clic(e, der): cambiar_clase(1)
            if e.type == pygame.KEYDOWN:
                if e.key == preferencias.tecla("izquierda"): cambiar_clase(-1)
                elif e.key == preferencias.tecla("derecha"): cambiar_clase(1)
                elif e.key == pygame.K_ESCAPE or e.key == preferencias.tecla("pausa"): return

def vampira_permanente():
    """True si la Vampira fue desbloqueada con el codigo secreto."""
    return _vampira_unlocked


def seleccionar_clase(pantalla, font):
    """Seleccion de clase con tarjetas grandes y opcion de volver al menu."""
    import recompensas
    todas = list(CLASES.keys())
    descs = [f"HP:{s['vida']}   ATQ:{s['ataque']}   DEF:{s['defensa']}   VEL:{s['vel']}"
             for s in CLASES.values()]
    vampira_temp = (not _vampira_unlocked) and recompensas.vampira_disponible()
    items = [c for c in todas
             if c != "Vampira" or _vampira_unlocked or vampira_temp]
    idx_original = [todas.index(c) for c in items]
    colores = {"Guerrera": (255, 200, 50), "Maga": (100, 170, 255),
               "Arquera": (110, 245, 130), "Tanque": (200, 170, 100),
               "Asesina": (205, 130, 255), "Vampira": (255, 110, 170)}
    sel = 0
    reloj = pygame.time.Clock()
    inicio_ms = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("clases")
    particulas = estilo.ParticulasAmbiente(
        cantidad=32, velocidad=0.6, tam=(1, 2), subir=False,
        colores=((120, 200, 255), (170, 130, 255), (255, 170, 220)))
    f_clase = estilo.fuente(30, True)

    while True:
        ahora = pygame.time.get_ticks()
        reloj.tick(FPS)
        _fondo_menu(pantalla, 195)
        particulas.actualizar(0.8)
        particulas.dibujar(pantalla)
        estilo.titulo(pantalla, "SELECCIONA TU CLASE", y=26, tam=54,
                      progreso=estilo.progreso_entrada(inicio_ms, 50, 480,
                                                       tiempo_ms=ahora),
                      tipo="glow")

        rects = []
        ancho = min(760, ANCHO - 160)
        paso = min(94, max(66, (ALTO - 210) // max(1, len(items))))
        alto = paso - 12
        total_alto = len(items) * paso
        y_ini = max(112, (ALTO - 100 - total_alto) // 2)
        for i, nom in enumerate(items):
            r = pygame.Rect(ANCHO // 2 - ancho // 2, y_ini + i * paso, ancho, alto)
            rects.append(r)
            p = _entrada(i, ahora, inicio_ms, base_ms=170, paso_ms=75, dur_ms=430)
            color_clase = colores.get(nom, preferencias.color_acento())
            estilo.boton_animado(pantalla, r, "", activo=(i == sel),
                                 hover=estilo.hover(r) and i != sel, tam=24,
                                 progreso=p, tipo=tipo_anim,
                                 direccion=-1)
            # Nombre de la clase a la izquierda y stats debajo
            estilo.linea_animada(pantalla, nom, r.x + 30, r.y + 6, progreso=p,
                                 tipo=tipo_anim, tam=30,
                                 color=estilo.tono_animado(p, color_clase),
                                 negrita=True, fuente_propia=f_clase)
            desc_clase = descs[idx_original[i]]
            color_desc = (170, 184, 206)
            if nom == "Vampira" and not _vampira_unlocked:
                desc_clase += "   ·   TEMPORAL: SOLO PESADILLA"
                color_desc = (255, 150, 190)
            estilo.linea_animada(pantalla, desc_clase, r.x + 30,
                                 r.bottom - 27, progreso=p, tipo=tipo_anim,
                                 tam=17, color=color_desc)
            # Indicador de seleccion a la derecha
            marca = "ELEGIR  >" if i == sel else ">"
            estilo.linea_animada(
                pantalla, marca,
                r.right - 28 - estilo.fuente(20, True).size(marca)[0],
                r.centery - 10, progreso=p, tipo=tipo_anim,
                tam=20,
                color=color_clase if i == sel else (120, 132, 154),
                negrita=True)

        if 0 <= sel < len(rects) and _entrada(sel, ahora, inicio_ms, 170, 75) > 0.9:
            estilo.barrido_seleccion(pantalla, rects[sel], ahora, velocidad=0.32)

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 62, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio_ms, 560, 420,
                                             tiempo_ms=ahora))
        estilo.texto(
            pantalla,
            "↑↓ / MOUSE: elegir   ENTER / CLIC: confirmar   ESC: volver",
            ANCHO - 28 - estilo.fuente(18).size(
                "↑↓ / MOUSE: elegir   ENTER / CLIC: confirmar   ESC: volver")[0],
            ALTO - 50, tam=18, color=(150, 160, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos): sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos):
                    return None
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos):
                        _click_opcion()
                        return items[i]
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE or e.key == preferencias.tecla("pausa"):
                    return None
                if e.key == preferencias.tecla("arriba"):
                    sel = (sel - 1) % len(items); _click_opcion()
                elif e.key == preferencias.tecla("abajo"):
                    sel = (sel + 1) % len(items); _click_opcion()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    _click_opcion()
                    return items[sel]


def seleccionar_dificultad(pantalla, font):
    """Seleccion de dificultad con tarjetas 2x2 y navegacion completa.

    Cada tarjeta muestra el nombre, el lema, una descripcion y los
    multiplicadores reales que aplica la dificultad. Se puede elegir con
    mouse, flechas, ENTER o clic; ESC vuelve al menu principal.
    """
    claves = [c for c in ORDEN_DIFICULTADES if c in DIFICULTADES]
    if not claves:
        return DIFICULTAD_DEFAULT
    sel = claves.index(DIFICULTAD_DEFAULT) if DIFICULTAD_DEFAULT in claves else 0
    reloj = pygame.time.Clock()
    inicio_ms = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("dificultad")
    particulas = estilo.ParticulasAmbiente(
        cantidad=34, velocidad=0.7, tam=(1, 3), subir=True,
        colores=((255, 190, 110), (150, 200, 255), (255, 120, 150)))
    columnas = 2

    while True:
        ahora = pygame.time.get_ticks()
        reloj.tick(FPS)
        _fondo_menu(pantalla, 200)
        particulas.actualizar(0.8)
        particulas.dibujar(pantalla)
        estilo.titulo(pantalla, "ELIGE TU DIFICULTAD", y=24, tam=52,
                      progreso=estilo.progreso_entrada(inicio_ms, 50, 480,
                                                       tiempo_ms=ahora),
                      tipo="glow")

        # ---- Layout responsivo: 2 columnas, tarjetas que caben en pantalla ----
        margen = 46
        gap_x = min(44, max(18, ANCHO // 55))
        gap_y = min(34, max(14, ALTO // 45))
        ancho_total = min(1200, ANCHO - margen * 2)
        card_w = (ancho_total - gap_x) // 2
        y_ini = 132
        y_fin = ALTO - 104
        card_h = max(150, min(250, (y_fin - y_ini - gap_y) // 2))
        grid_h = card_h * 2 + gap_y
        y0 = y_ini + max(0, ((y_fin - y_ini) - grid_h) // 2)
        x0 = ANCHO // 2 - (card_w * 2 + gap_x) // 2

        rects = []
        for i, clave in enumerate(claves):
            info = obtener_dificultad(clave)
            color = info.get("color", preferencias.color_acento())
            col = i % columnas
            fila = i // columnas
            r = pygame.Rect(x0 + col * (card_w + gap_x),
                            y0 + fila * (card_h + gap_y), card_w, card_h)
            rects.append(r)

            p = _entrada(i, ahora, inicio_ms, base_ms=140, paso_ms=80, dur_ms=440)
            pe = estilo.suavizar(p)
            activo = (i == sel)
            hovered = r.collidepoint(pygame.mouse.get_pos()) and not activo

            # Fondo animado de la tarjeta (respeta el hitbox original)
            estilo.boton_animado(pantalla, r, "", activo=activo, hover=hovered,
                                 tam=24, progreso=p, tipo=tipo_anim,
                                 color=color, radio=20)
            if activo and pe > 0.9:
                estilo.barrido_seleccion(pantalla, r, ahora, color=color,
                                         velocidad=0.30)

            # Contenido de la tarjeta
            pad = max(16, min(26, card_w // 22))
            f_lema = max(13, min(17, card_h // 13))
            f_nom = max(24, min(40, card_h // 6))
            f_desc = max(14, min(19, card_h // 11))
            f_pie = max(12, min(16, card_h // 14))

            estilo.linea_animada(
                pantalla, str(info.get("lema", "")).upper(), r.x + pad,
                r.y + pad - 4, progreso=p, tipo=tipo_anim, tam=f_lema,
                color=estilo.tono_animado(p, color), negrita=True)
            estilo.linea_animada(
                pantalla, info.get("nombre", clave), r.x + pad,
                r.y + pad + f_lema + 2, progreso=p, tipo=tipo_anim,
                tam=f_nom, color=estilo.tono_animado(p, BLANCO), negrita=True)

            # Descripcion envuelta al ancho real de la tarjeta
            ancho_desc = card_w - pad * 2
            lineas = _envolver_texto(info.get("descripcion", ""),
                                     estilo.fuente(f_desc), ancho_desc)[:3]
            desc_y = r.y + pad + f_lema + f_nom + 8
            for j, linea in enumerate(lineas):
                estilo.linea_animada(
                    pantalla, linea, r.x + pad, desc_y + j * (f_desc + 4),
                    progreso=p, tipo=tipo_anim, tam=f_desc,
                    color=(178, 190, 208))

            # Pie con los multiplicadores reales de la dificultad
            if lineas:
                pie_y = min(r.bottom - pad - f_pie,
                            desc_y + len(lineas) * (f_desc + 4) + 4)
            else:
                pie_y = r.bottom - pad - f_pie
            pie = (f"VIDA x{info['vida_enemigos']:.2f}   "
                   f"DANO x{info['dano_enemigos']:.2f}   "
                   f"ORO x{info['oro_mult']:.2f}")
            estilo.texto_ajustado(
                pantalla, pie,
                pygame.Rect(r.x + pad, pie_y, ancho_desc, f_pie + 6),
                tam=f_pie, color=estilo.tono_animado(p, color), negrita=True,
                centrar=False, padding_x=0, padding_y=0)

            # Marca de seleccion
            if activo:
                marca = "ELEGIDA"
                fm = estilo.fuente(max(13, f_pie), True)
                estilo.texto(pantalla, marca,
                             r.right - pad - fm.size(marca)[0],
                             r.y + pad - 2, tam=max(13, f_pie), color=color,
                             negrita=True)

        # ---- Ayuda inferior ----
        volver = estilo.boton_volver(
            pantalla, y=ALTO - 62, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio_ms, 620, 420,
                                             tiempo_ms=ahora))
        ayuda = "FLECHAS / MOUSE: elegir   ENTER / CLIC: confirmar   ESC: volver"
        estilo.texto(pantalla, ayuda,
                     ANCHO - 28 - estilo.fuente(18).size(ayuda)[0],
                     ALTO - 50, tam=18, color=(150, 160, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos):
                        sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos):
                    _click_opcion()
                    return None
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos):
                        sel = i
                        _click_opcion()
                        return claves[i]
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_ESCAPE, preferencias.tecla("pausa")):
                    return None
                if e.key == preferencias.tecla("izquierda"):
                    if sel % columnas > 0:
                        sel -= 1; _click_opcion()
                elif e.key == preferencias.tecla("derecha"):
                    if sel % columnas < columnas - 1 and sel + 1 < len(claves):
                        sel += 1; _click_opcion()
                elif e.key == preferencias.tecla("arriba"):
                    if sel - columnas >= 0:
                        sel -= columnas; _click_opcion()
                elif e.key == preferencias.tecla("abajo"):
                    if sel + columnas < len(claves):
                        sel += columnas; _click_opcion()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    _click_opcion()
                    return claves[sel]


def seleccionar_slot(pantalla, font, modo):
    """Muestra los 5 slots de guardado para guardar o cargar partida.
    
    Parametros:
        modo: "guardar" o "cargar" - determina el comportamiento
    Retorna el numero de slot (1-5) o None si se cancela.
    """
    from guardado import listar_partidas
    saves = listar_partidas()  # Cargar lista de partidas guardadas
    total_slots = 5
    sel = 0
    reloj = pygame.time.Clock()
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("slots")
    def confirmar(i):
        if modo == "guardar":
            return i + 1
        info = next((s for s in saves if s["slot"] == i + 1), None)
        if info:
            if (info["clase"] == "Vampira" and not _vampira_unlocked
                    and not info.get("vampira_temporal")):
                esperar_tecla(pantalla, font, "Primero desbloquea a la Vampira!")
                return None
            return i + 1
        return None

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 205)
        estilo.titulo(pantalla, "GUARDAR PARTIDA" if modo == "guardar" else "CARGAR PARTIDA",
                      y=40, tam=56,
                      progreso=estilo.progreso_entrada(inicio, 40, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)
        rects = []
        ancho = min(720, ANCHO - 160)
        for i in range(total_slots):
            r = pygame.Rect(ANCHO // 2 - ancho // 2, 140 + i * 92, ancho, 80)
            rects.append(r)
            p = estilo.progreso_entrada(inicio, 150 + i * 75, 420,
                                        tiempo_ms=ahora)
            pe = estilo.suavizar(p)
            dy = int(34 * (1 - pe)) if tipo_anim == "rise" else 0
            estilo.boton_animado(pantalla, r, f"", activo=(i == sel),
                                 hover=estilo.hover(r) and i != sel, tam=24,
                                 progreso=p, tipo=tipo_anim)
            save_info = next((s for s in saves if s["slot"] == i + 1), None)
            if save_info:
                txt = (f"SLOT {i+1}   {save_info['clase']}   Nvl {save_info['nivel']}   "
                       f"{save_info['score']:,} pts   Mazmorra {save_info['oleada']}/{TOTAL_DUNGEONS}")
                estilo.texto(pantalla, txt, r.x + 26, r.y + 13 + dy, tam=24,
                             color=preferencias.color_texto(), negrita=True)
                dif_info = obtener_dificultad(
                    save_info.get("dificultad", DIFICULTAD_DEFAULT))
                estilo.texto(
                    pantalla,
                    f"{dif_info['nombre'].upper()}   ·   {save_info['fecha']}",
                    r.x + 26, r.bottom - 28 + dy, tam=19,
                    color=dif_info.get("color", (155, 168, 190)), negrita=True)
            else:
                estilo.texto(pantalla, f"SLOT {i+1}   VACÍO", r.x + 26,
                             r.y + 25 + dy, tam=26, color=(120, 130, 150),
                             negrita=True)

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 62, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 620, 420, tiempo_ms=ahora))
        estilo.texto(pantalla, "↑↓ / MOUSE: elegir   ENTER / CLIC: confirmar",
                     ANCHO - 28, ALTO - 50, tam=19, color=(150, 160, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos): sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos): return None
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos):
                        sel = i
                        _click_opcion()
                        elegido = confirmar(i)
                        if elegido is not None: return elegido
            if e.type == pygame.KEYDOWN:
                if e.key == preferencias.tecla("arriba"): sel = (sel - 1) % total_slots; _click_opcion()
                elif e.key == preferencias.tecla("abajo"): sel = (sel + 1) % total_slots; _click_opcion()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    _click_opcion()
                    elegido = confirmar(sel)
                    if elegido is not None: return elegido
                elif e.key == pygame.K_ESCAPE or e.key == preferencias.tecla("pausa"): return None

def menu_pausa(pantalla, font):
    """Menu de pausa moderno con mouse, teclado y acceso a ajustes."""
    opciones = ["Reanudar", "Guardar partida", "Ajustes", "Salir al menu"]
    sel = 0
    reloj = pygame.time.Clock()
    panel_w = min(520, ANCHO - 120)
    panel_h = 480
    panel_x = ANCHO // 2 - panel_w // 2
    panel_y = ALTO // 2 - panel_h // 2
    overlay = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    overlay.fill((4, 6, 12, 205))
    inicio_ms = pygame.time.get_ticks()
    particulas = estilo.ParticulasAmbiente(
        cantidad=34, velocidad=0.55, tam=(1, 2), subir=True,
        colores=((120, 180, 255), (150, 210, 255), (215, 240, 255)))
    panel_r = pygame.Rect(panel_x, panel_y, panel_w, panel_h)
    f_pausa = estilo.fuente(54, True)
    tipo_anim = estilo.anim_pantalla("pausa")

    while True:
        ahora = pygame.time.get_ticks()
        reloj.tick(FPS)
        pantalla.blit(overlay, (0, 0))
        particulas.actualizar(0.7)
        particulas.dibujar(pantalla)

        # El panel aparece con un pequeno zoom y el titulo con barrido
        p_panel = estilo.suavizar(estilo.progreso_entrada(inicio_ms, 0, 340,
                                                          tiempo_ms=ahora))
        escala = 0.92 + 0.08 * p_panel
        pr = pygame.Rect(0, 0, int(panel_w * escala), int(panel_h * escala))
        pr.center = panel_r.center
        estilo.panel(pantalla, pr, fondo=(20, 22, 34), radio=24)
        estilo.texto_animado_centrado(
            pantalla, "PAUSA", panel_y + 26,
            progreso=estilo.progreso_entrada(inicio_ms, 90, 420, tiempo_ms=ahora),
            tipo=tipo_anim, tam=54, color=preferencias.color_acento(),
            negrita=True, fuente_propia=f_pausa)

        rects = []
        for i, o in enumerate(opciones):
            r = pygame.Rect(panel_x + 36, panel_y + 105 + i * 82, panel_w - 72, 64)
            rects.append(r)
            estilo.boton_animado(
                pantalla, r, o, activo=(i == sel),
                hover=estilo.hover(r) and i != sel, tam=30,
                progreso=_entrada(i, ahora, inicio_ms, base_ms=200, paso_ms=80,
                                  dur_ms=420),
                tipo=tipo_anim)

        if 0 <= sel < len(rects) and _entrada(sel, ahora, inicio_ms, 200, 80) > 0.9:
            estilo.barrido_seleccion(pantalla, rects[sel], ahora, velocidad=0.3)

        estilo.texto_animado_centrado(
            pantalla, "↑↓ / MOUSE: elegir   ENTER / CLIC: aceptar",
            panel_y + panel_h - 42,
            progreso=estilo.progreso_entrada(inicio_ms, 480, 380, tiempo_ms=ahora),
            tipo="fade", tam=18, color=(145, 158, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos): sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                for i, r in enumerate(rects):
                    if not r.collidepoint(e.pos): continue
                    sel = i
                    _click_opcion()
                    if i == 0: return "reanudar"
                    if i == 1:
                        slot = seleccionar_slot(pantalla, font, "guardar")
                        if slot is not None: return ("guardar", slot)
                    elif i == 2:
                        mostrar_ajustes(pantalla, font)
                    elif i == 3: return "menu"
            if e.type == pygame.KEYDOWN:
                if e.key == preferencias.tecla("arriba"):
                    sel = (sel - 1) % len(opciones); _click_opcion()
                elif e.key == preferencias.tecla("abajo"):
                    sel = (sel + 1) % len(opciones); _click_opcion()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    _click_opcion()
                    if sel == 0: return "reanudar"
                    elif sel == 1:
                        slot = seleccionar_slot(pantalla, font, "guardar")
                        if slot is not None: return ("guardar", slot)
                    elif sel == 2: mostrar_ajustes(pantalla, font)
                    elif sel == 3: return "menu"
                elif e.key == pygame.K_ESCAPE or e.key == preferencias.tecla("pausa"):
                    return "reanudar"

def _campo_cuenta(pantalla, rect, etiqueta, texto, activo, oculto=False):
    """Dibuja un campo de texto de la pantalla de cuenta."""
    if etiqueta:
        estilo.texto(pantalla, etiqueta, rect.x, rect.y - 25, tam=17,
                     color=(165, 176, 198), negrita=True)
    pygame.draw.rect(pantalla, (14, 16, 26), rect, border_radius=10)
    pygame.draw.rect(pantalla,
                     preferencias.color_acento() if activo else (58, 68, 92),
                     rect, 2 if activo else 1, border_radius=10)
    visible = ("*" * len(texto)) if oculto else texto
    cursor = "|" if activo and pygame.time.get_ticks() % 1000 < 500 else ""
    contenido = (visible + cursor)[-46:]
    estilo.texto(pantalla, contenido or " ",
                 rect.x + 14, rect.y + rect.height // 2 - 14,
                 tam=24, color=(236, 241, 250))


def pantalla_cuenta(pantalla, font):
    """Cuenta local: registro, inicio de sesion, perfil y acceso a la web.

    El registro se hace desde el juego para que la cuenta quede verificada.
    La pagina web solo permite entrar a cuentas verificadas.
    """
    import cuentas
    import recompensas
    from servidor import abrir_pagina

    vista = "login"
    email = ""
    password = ""
    nombre = ""
    foco = 0
    mensaje = ""
    mensaje_ok = False
    reloj = pygame.time.Clock()
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("cuenta")
    particulas = estilo.ParticulasAmbiente(
        cantidad=40, velocidad=0.7, tam=(1, 3), subir=True,
        colores=((150, 190, 255), (255, 160, 200), (255, 220, 150)))

    def _enviar():
        nonlocal mensaje, mensaje_ok, email, password, nombre, foco
        if vista == "login":
            ok, msg, _ = cuentas.iniciar_sesion(
                email, password, desde_juego=True)
        else:
            ok, msg, _ = cuentas.registrar(
                email, password, nombre or None, desde_juego=True)
        mensaje, mensaje_ok = msg, ok
        if ok:
            email = password = nombre = ""
            foco = 0

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        usuario = cuentas.sesion_actual()
        _fondo_menu(pantalla, 214)
        particulas.actualizar(0.8)
        particulas.dibujar(pantalla)
        estilo.titulo(pantalla, "CUENTA DE JUGADOR", y=26, tam=52,
                      progreso=estilo.progreso_entrada(inicio, 50, 480,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)

        panel_w = min(940, ANCHO - 90)
        panel_h = min(650, ALTO - 210)
        panel = pygame.Rect(ANCHO // 2 - panel_w // 2,
                            max(96, ALTO // 2 - panel_h // 2 + 22),
                            panel_w, panel_h)
        compacto = panel_h < 480
        estilo.panel(pantalla, panel, fondo=(19, 23, 36), radio=24)

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 62, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 600, 420,
                                             tiempo_ms=ahora))
        web_rect = pygame.Rect(panel.right - 300, ALTO - 62, 272, 42)
        estilo.boton(pantalla, web_rect, "ABRIR RECORDS WEB",
                     hover=estilo.hover(web_rect), tam=20, radio=12)

        if usuario is None:
            # ---- Pestanas: iniciar sesion / crear cuenta ----
            tab_w = min(240, (panel_w - 100) // 2)
            tab_login = pygame.Rect(panel.x + 50, panel.y + 32, tab_w, 46)
            tab_reg = pygame.Rect(tab_login.right + 16, panel.y + 32,
                                  tab_w, 46)
            estilo.boton(pantalla, tab_login, "INICIAR SESION",
                         activo=(vista == "login"),
                         hover=estilo.hover(tab_login) and vista != "login",
                         tam=22, radio=12)
            estilo.boton(pantalla, tab_reg, "CREAR CUENTA",
                         activo=(vista == "registro"),
                         hover=estilo.hover(tab_reg) and vista != "registro",
                         tam=22, radio=12)

            campo_w = min(560, panel_w - 100)
            campo_x = panel.centerx - campo_w // 2
            campo_h = 44 if compacto else 54
            paso_campo = 64 if compacto else 88
            y = panel.y + (100 if compacto else 120)
            rect_email = pygame.Rect(campo_x, y, campo_w, campo_h)
            rect_pass = pygame.Rect(campo_x, y + paso_campo, campo_w, campo_h)
            _campo_cuenta(pantalla, rect_email, "CORREO ELECTRONICO",
                          email, foco == 0)
            _campo_cuenta(pantalla, rect_pass, "CONTRASENA",
                          password, foco == 1, oculto=True)
            campos = [rect_email, rect_pass]
            if vista == "registro":
                rect_nombre = pygame.Rect(campo_x, y + paso_campo * 2,
                                          campo_w, campo_h)
                _campo_cuenta(pantalla, rect_nombre,
                              "NOMBRE VISIBLE (OPCIONAL)", nombre, foco == 2)
                campos.append(rect_nombre)

            enviar = pygame.Rect(panel.centerx - 180,
                                 campos[-1].bottom +
                                 (22 if compacto else 34),
                                 360, 44 if compacto else 52)
            etiqueta = "ENTRAR" if vista == "login" else "CREAR CUENTA"
            estilo.boton(pantalla, enviar, etiqueta, activo=True,
                         hover=estilo.hover(enviar), tam=26, radio=14)

            if mensaje:
                color_msg = (140, 255, 170) if mensaje_ok else (255, 130, 140)
                estilo.texto_ajustado(
                    pantalla, mensaje,
                    pygame.Rect(panel.x + 50, enviar.bottom + 20,
                                panel_w - 100, 30),
                    tam=19, color=color_msg, negrita=True, centrar=True)
            if not compacto:
                estilo.texto_ajustado(
                    pantalla,
                    "El registro se hace aqui para verificar la cuenta. "
                    "Despues podras entrar a la pagina web con el mismo correo.",
                    pygame.Rect(panel.x + 50, panel.bottom - 74,
                                panel_w - 100, 46),
                    tam=17, color=(150, 162, 186), centrar=True)
            area_eventos = campos
        else:
            # ---- Perfil del jugador logueado ----
            estilo.texto_ajustado(
                pantalla, usuario["nombre"],
                pygame.Rect(panel.x + 50, panel.y + 28, panel_w - 100, 46),
                tam=38, color=(255, 220, 120), negrita=True,
                centrar=False, padding_x=0, padding_y=2)
            estilo.texto_ajustado(
                pantalla, usuario["email"],
                pygame.Rect(panel.x + 50, panel.y + 78, panel_w - 100, 30),
                tam=20, color=(150, 200, 255), centrar=False,
                padding_x=0, padding_y=2)
            estado = "VERIFICADA" if usuario["verificado"] else "PENDIENTE"
            estilo.texto_ajustado(
                pantalla, f"Cuenta {estado}  ·  creada "
                f"{usuario.get('creado', '')}",
                pygame.Rect(panel.x + 50, panel.y + 108, panel_w - 100, 26),
                tam=18,
                color=(140, 255, 170) if usuario["verificado"]
                else (255, 190, 120),
                negrita=True, centrar=False, padding_x=0, padding_y=2)

            stats = [
                ("PARTIDAS", usuario["partidas"]),
                ("MEJOR PUNTAJE", f"{usuario['mejor_puntaje']:,}"),
                ("ORO TOTAL", f"{usuario['oro_total']:,}"),
                ("ENEMIGOS", f"{usuario['enemigos_totales']:,}"),
                ("MAZMORRA MAX", f"{usuario['mazmorra_max']}/{TOTAL_DUNGEONS}"),
                ("NIVEL MAX", usuario["nivel_max"]),
                ("VICTORIAS", usuario["victorias"]),
                ("PESADILLAS", usuario["pesadillas"]),
            ]
            salir_h = 46 if compacto else 52
            salir = pygame.Rect(panel.centerx - 180,
                                panel.bottom - (70 if compacto else 86),
                                360, salir_h)
            texto_estado = mensaje or recompensas.texto_estado() or (
                "Sin bonos pendientes. Completa Pesadilla para ganar "
                "oro extra y un uso temporal de la Vampira.")
            if mensaje:
                color_estado = ((140, 255, 170) if mensaje_ok
                                else (255, 130, 140))
            else:
                color_estado = (255, 160, 205)
            estado_h = 38 if compacto else 52
            estado_y = salir.y - estado_h - 14

            stats_top = panel.y + (142 if compacto else 158)
            stats_bottom = estado_y - 10
            paso_fila = min(86 if compacto else 92,
                            max(48, (stats_bottom - stats_top) // 2))
            tarjeta_alto = paso_fila - (8 if compacto else 14)
            f_etiqueta = 12 if compacto else 15
            f_valor = 18 if compacto else 24
            col_w = (panel_w - 120) // 4
            for i, (etiqueta, valor) in enumerate(stats):
                col = i % 4
                fila = i // 4
                rx = panel.x + 60 + col * col_w
                ry = stats_top + fila * paso_fila
                tarjeta = pygame.Rect(rx, ry, col_w - 14, tarjeta_alto)
                estilo.panel(pantalla, tarjeta, fondo=(27, 32, 49),
                             borde=(60, 72, 98), radio=12, sombra=False)
                estilo.texto(pantalla, etiqueta, tarjeta.x + 12,
                             tarjeta.y + (4 if compacto else 8),
                             tam=f_etiqueta,
                             color=(150, 160, 185), negrita=True)
                estilo.texto(pantalla, str(valor), tarjeta.x + 12,
                             tarjeta.y + (18 if compacto else 32),
                             tam=f_valor,
                             color=(255, 226, 130), negrita=True)

            estilo.texto_ajustado(
                pantalla, texto_estado,
                pygame.Rect(panel.x + 60, estado_y, panel_w - 120, estado_h),
                tam=17 if compacto else 19, color=color_estado,
                negrita=True, centrar=True)

            estilo.boton(pantalla, salir, "CERRAR SESION",
                         hover=estilo.hover(salir), tam=24, radio=14)
            area_eventos = []

        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos):
                    _click_opcion()
                    return
                if web_rect.collidepoint(e.pos):
                    _click_opcion()
                    ok, msg, _url = abrir_pagina()
                    mensaje, mensaje_ok = msg, ok
                    continue
                if usuario is None:
                    if tab_login.collidepoint(e.pos):
                        vista, foco = "login", 0
                        _click_opcion()
                    elif tab_reg.collidepoint(e.pos):
                        vista, foco = "registro", 0
                        _click_opcion()
                    elif enviar.collidepoint(e.pos):
                        _click_opcion()
                        _enviar()
                    else:
                        for i, rc in enumerate(area_eventos):
                            if rc.collidepoint(e.pos):
                                foco = i
                else:
                    if salir.collidepoint(e.pos):
                        cuentas.cerrar_sesion()
                        mensaje = "Sesion cerrada."
                        mensaje_ok = True
                        vista, foco = "login", 0
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_ESCAPE, preferencias.tecla("pausa")):
                    return
                if usuario is not None:
                    continue
                if e.key == pygame.K_1:
                    vista, foco = "login", 0
                    continue
                if e.key == pygame.K_2:
                    vista, foco = "registro", 0
                    continue
                if e.key == pygame.K_TAB:
                    foco = (foco + 1) % len(area_eventos)
                    continue
                if e.key in (preferencias.tecla("arriba"),
                             preferencias.tecla("abajo")):
                    paso = -1 if e.key == preferencias.tecla("arriba") else 1
                    foco = (foco + paso) % len(area_eventos)
                    continue
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    _click_opcion()
                    _enviar()
                    continue
                if e.key == pygame.K_BACKSPACE:
                    if foco == 0:
                        email = email[:-1]
                    elif foco == 1:
                        password = password[:-1]
                    else:
                        nombre = nombre[:-1]
                    continue
                if e.unicode and e.unicode.isprintable():
                    if foco == 0 and len(email) < 160:
                        email += e.unicode
                    elif foco == 1 and len(password) < 128:
                        password += e.unicode
                    elif foco == 2 and len(nombre) < 24:
                        nombre += e.unicode


def pantalla_actualizaciones(pantalla, font):
    """Comprueba, descarga y aplica actualizaciones desde el propio juego.

    La descarga corre en un hilo aparte para que la pantalla siga respondiendo.
    Al terminar, ``actualizador`` lanza un .bat que espera al cierre del juego,
    copia la version nueva y vuelve a abrirlo.
    """
    reloj = pygame.time.Clock()
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("cuenta")
    particulas = estilo.ParticulasAmbiente(
        cantidad=40, velocidad=0.7, tam=(1, 3), subir=True,
        colores=((150, 190, 255), (255, 160, 200), (255, 220, 150)))

    bloqueo = threading.Lock()
    estado = {
        "fase": "comprobando",     # comprobando|resultado|url|descargando|aplicando|error
        "resultado": None,
        "error": "",
        "recibido": 0,
        "total": 0,
        "aviso": "",
        "aplicando_desde": 0.0,
    }
    url_texto = actualizador.url_base()

    def _fijar(**kw):
        with bloqueo:
            estado.update(kw)

    def _comprobar(url=None):
        _fijar(fase="comprobando", error="", aviso="")
        def tarea():
            resultado = actualizador.consultar(url)
            actualizador.refrescar_cache(resultado)
            with bloqueo:
                estado["resultado"] = resultado
                estado["fase"] = "resultado" if resultado.get("ok") else "error"
                estado["error"] = resultado.get("error") or ""
        threading.Thread(target=tarea, daemon=True).start()

    def _descargar():
        with bloqueo:
            resultado = estado["resultado"]
            if not resultado or not resultado.get("ok"):
                estado["fase"] = "error"
                estado["error"] = "No hay una actualizacion disponible."
                return
            estado["fase"] = "descargando"
            estado["recibido"] = 0
            estado["total"] = int((resultado.get("paquete") or {}).get("tam") or 0)
            estado["error"] = ""
            estado["aviso"] = ""

        def progreso(recibido, total):
            with bloqueo:
                estado["recibido"] = recibido
                if total:
                    estado["total"] = total

        try:
            ruta, _nombre = actualizador.descargar(resultado, progreso)
            ok, mensaje = actualizador.aplicar_y_reiniciar(resultado, ruta)
            with bloqueo:
                estado["aviso"] = mensaje
                if ok:
                    estado["fase"] = "aplicando"
                    estado["aplicando_desde"] = time.time()
                else:
                    estado["fase"] = "error"
                    estado["error"] = mensaje
        except Exception as exc:
            with bloqueo:
                estado["fase"] = "error"
                estado["error"] = str(exc)

    _comprobar()

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        with bloqueo:
            vista = dict(estado)
        fase = vista["fase"]

        if fase == "aplicando" and vista["aplicando_desde"] and \
                time.time() - vista["aplicando_desde"] >= 1.4:
            pygame.quit()
            sys.exit()

        _fondo_menu(pantalla, 224)
        particulas.actualizar(0.8)
        particulas.dibujar(pantalla)
        estilo.titulo(pantalla, "ACTUALIZACIONES", y=26, tam=52,
                      progreso=estilo.progreso_entrada(
                          inicio, 50, 480, tiempo_ms=ahora),
                      tipo=tipo_anim)

        panel_w = min(1000, ANCHO - 80)
        panel_h = min(640, ALTO - 190)
        panel = pygame.Rect(ANCHO // 2 - panel_w // 2,
                            max(96, ALTO // 2 - panel_h // 2 + 20),
                            panel_w, panel_h)
        compacto = panel_h < 500
        estilo.panel(pantalla, panel, fondo=(19, 23, 36), radio=24)

        volver = estilo.boton_volver(
            pantalla, y=ALTO - 62, tipo=tipo_anim,
            progreso=estilo.progreso_entrada(inicio, 600, 420, tiempo_ms=ahora))

        resultado = vista["resultado"] or {}
        base = resultado.get("url_base") or actualizador.url_base()
        estilo.texto(pantalla, f"Version instalada: v{version.VERSION}",
                     panel.x + 40, panel.y + 22, tam=20,
                     color=(255, 226, 130), negrita=True)
        estilo.texto_ajustado(
            pantalla, f"Servidor: {base or 'sin configurar'}",
            pygame.Rect(panel.x + 40, panel.y + 50, panel_w - 80, 24),
            tam=16, color=(150, 162, 186), centrar=False,
            padding_x=0, padding_y=0)

        contenido = pygame.Rect(panel.x + 50, panel.y + (86 if compacto else 100),
                                panel_w - 100, panel_h - (150 if compacto else 170))
        reintentar = cambiar = web = actualizar = guardar = cancelar = None

        if fase == "comprobando":
            estilo.texto_ajustado(
                pantalla, "Buscando actualizaciones...",
                contenido, tam=28, color=(210, 220, 240),
                negrita=True, centrar=True)

        elif fase == "descargando":
            total = vista["total"]
            recibido = vista["recibido"]
            progreso = (recibido / total) if total else 0.0
            estilo.texto_ajustado(
                pantalla, "Descargando la nueva version...",
                pygame.Rect(contenido.x, contenido.y + 30, contenido.w, 40),
                tam=28, color=(255, 226, 130), negrita=True, centrar=True)
            barra = pygame.Rect(contenido.x + 20, contenido.y + 100,
                                contenido.w - 40, 34)
            estilo.barra(pantalla, barra, min(1.0, progreso),
                         color=(255, 190, 90),
                         etiqueta=f"{int(min(1.0, progreso) * 100)}%")
            estilo.texto_ajustado(
                pantalla,
                f"{actualizador.tamano_legible(recibido)} de "
                f"{actualizador.tamano_legible(total) if total else '?'}",
                pygame.Rect(contenido.x, barra.bottom + 14, contenido.w, 26),
                tam=18, color=(190, 200, 220), centrar=True)
            estilo.texto_ajustado(
                pantalla, "No cierres el juego mientras se descarga.",
                pygame.Rect(contenido.x, barra.bottom + 48, contenido.w, 26),
                tam=17, color=(150, 162, 186), centrar=True)

        elif fase == "aplicando":
            estilo.texto_ajustado(
                pantalla, vista["aviso"] or "Aplicando actualizacion...",
                contenido, tam=27, color=(140, 255, 170),
                negrita=True, centrar=True)

        elif fase == "url":
            estilo.texto_ajustado(
                pantalla,
                "Escribe la URL del servidor de actualizaciones. "
                "En LAN suele ser http://IP-DEL-EQUIPO:8000",
                pygame.Rect(contenido.x, contenido.y + 10, contenido.w, 54),
                tam=19, color=(190, 200, 220), centrar=True)
            campo_w = min(680, contenido.w - 20)
            campo = pygame.Rect(contenido.centerx - campo_w // 2,
                                contenido.y + 86, campo_w, 54)
            _campo_cuenta(pantalla, campo, "URL DEL SERVIDOR", url_texto, True)
            guardar = pygame.Rect(contenido.centerx - 330, campo.bottom + 40,
                                  320, 50)
            cancelar = pygame.Rect(contenido.centerx + 10, campo.bottom + 40,
                                   320, 50)
            estilo.boton(pantalla, guardar, "GUARDAR Y COMPROBAR",
                         activo=True, hover=estilo.hover(guardar),
                         tam=21, radio=14)
            estilo.boton(pantalla, cancelar, "CANCELAR",
                         hover=estilo.hover(cancelar), tam=21, radio=14)

        elif fase == "error":
            estilo.texto_ajustado(
                pantalla, "No se pudo completar la operacion",
                pygame.Rect(contenido.x, contenido.y + 6, contenido.w, 40),
                tam=28, color=(255, 130, 140), negrita=True, centrar=True)
            estilo.texto_ajustado(
                pantalla, vista["error"] or "Error desconocido.",
                pygame.Rect(contenido.x, contenido.y + 54, contenido.w, 90),
                tam=19, color=(220, 200, 205), centrar=True)
            reintentar = pygame.Rect(contenido.centerx - 340,
                                     contenido.bottom - 58, 320, 50)
            cambiar = pygame.Rect(contenido.centerx + 20,
                                  contenido.bottom - 58, 320, 50)
            etiqueta_reintentar = ("DESCARGAR DE NUEVO"
                                   if resultado.get("hay") and
                                   resultado.get("paquete") and
                                   actualizador.puede_autoactualizar()
                                   else "COMPROBAR DE NUEVO")
            estilo.boton(pantalla, reintentar, etiqueta_reintentar,
                         activo=True, hover=estilo.hover(reintentar),
                         tam=21, radio=14)
            estilo.boton(pantalla, cambiar, "CAMBIAR SERVIDOR",
                         hover=estilo.hover(cambiar), tam=21, radio=14)
            web = pygame.Rect(contenido.centerx - 160,
                              contenido.bottom - 114, 320, 44)
            estilo.boton(pantalla, web, "ABRIR WEB",
                         hover=estilo.hover(web), tam=19, radio=12)

        else:  # resultado
            hay = bool(resultado.get("hay"))
            manifiesto = resultado.get("manifiesto") or {}
            if hay:
                color = (140, 255, 170)
                titulo = f"Nueva version disponible: v{resultado.get('disponible')}"
            else:
                color = (140, 255, 170)
                titulo = f"Estas en la ultima version (v{version.VERSION})"
            estilo.texto_ajustado(
                pantalla, titulo,
                pygame.Rect(contenido.x, contenido.y + 4, contenido.w, 42),
                tam=29, color=color, negrita=True, centrar=True)
            notas = str(manifiesto.get("notas") or "Sin notas de cambio.")
            estilo.texto_ajustado(
                pantalla, notas,
                pygame.Rect(contenido.x, contenido.y + 58, contenido.w, 96),
                tam=19, color=(200, 208, 225), centrar=True)
            paquete = resultado.get("paquete") or {}
            if paquete:
                detalle = (f"Paquete: {paquete.get('nombre', '?')}  ·  "
                           f"{actualizador.tamano_legible(paquete.get('tam'))}")
                estilo.texto_ajustado(
                    pantalla, detalle,
                    pygame.Rect(contenido.x, contenido.y + 160,
                                contenido.w, 26),
                    tam=17, color=(150, 162, 186), centrar=True)
            fila_y = contenido.bottom - 52
            if hay and paquete:
                actualizar = pygame.Rect(contenido.centerx - 200,
                                         contenido.bottom - 118, 400, 54)
                estilo.boton(pantalla, actualizar, "ACTUALIZAR AHORA",
                             activo=True, hover=estilo.hover(actualizar),
                             tam=24, radio=14)
                reintentar = pygame.Rect(contenido.x + 10, fila_y, 300, 44)
                cambiar = pygame.Rect(contenido.right - 310, fila_y, 300, 44)
                estilo.boton(pantalla, reintentar, "COMPROBAR DE NUEVO",
                             hover=estilo.hover(reintentar), tam=19, radio=12)
                estilo.boton(pantalla, cambiar, "CAMBIAR SERVIDOR",
                             hover=estilo.hover(cambiar), tam=19, radio=12)
            elif hay:
                estilo.texto_ajustado(
                    pantalla, "La nueva version aun no tiene paquete descargable.",
                    pygame.Rect(contenido.x, contenido.bottom - 108,
                                contenido.w, 30),
                    tam=18, color=(255, 190, 120), centrar=True)
                reintentar = pygame.Rect(contenido.x + 10, fila_y, 300, 44)
                cambiar = pygame.Rect(contenido.right - 310, fila_y, 300, 44)
                estilo.boton(pantalla, reintentar, "COMPROBAR DE NUEVO",
                             hover=estilo.hover(reintentar), tam=19, radio=12)
                estilo.boton(pantalla, cambiar, "CAMBIAR SERVIDOR",
                             hover=estilo.hover(cambiar), tam=19, radio=12)
            else:
                ancho_b = max(170, min(300, (contenido.w - 72) // 3))
                hueco = 16
                total = ancho_b * 3 + hueco * 2
                x0 = contenido.centerx - total // 2
                web = pygame.Rect(x0, fila_y, ancho_b, 44)
                reintentar = pygame.Rect(x0 + ancho_b + hueco, fila_y,
                                         ancho_b, 44)
                cambiar = pygame.Rect(x0 + 2 * (ancho_b + hueco), fila_y,
                                      ancho_b, 44)
                estilo.boton(pantalla, web, "ABRIR WEB",
                             hover=estilo.hover(web), tam=18, radio=12)
                estilo.boton(pantalla, reintentar, "COMPROBAR DE NUEVO",
                             hover=estilo.hover(reintentar), tam=18, radio=12)
                estilo.boton(pantalla, cambiar, "CAMBIAR SERVIDOR",
                             hover=estilo.hover(cambiar), tam=18, radio=12)

        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN:
                if fase == "url":
                    if e.key in (pygame.K_ESCAPE, preferencias.tecla("pausa")):
                        if resultado:
                            _fijar(fase="resultado")
                        else:
                            _comprobar()
                    elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        url_texto = actualizador.guardar_url(url_texto)
                        _comprobar(url_texto)
                    elif e.key == pygame.K_BACKSPACE:
                        url_texto = url_texto[:-1]
                    elif e.unicode and e.unicode.isprintable() and \
                            len(url_texto) < 300:
                        url_texto += e.unicode
                    continue
                if e.key in (pygame.K_ESCAPE, preferencias.tecla("pausa")):
                    return

            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if volver.collidepoint(e.pos):
                    _click_opcion()
                    return
                if fase == "url":
                    if guardar is not None and guardar.collidepoint(e.pos):
                        _click_opcion()
                        url_texto = actualizador.guardar_url(url_texto)
                        _comprobar(url_texto)
                    elif cancelar is not None and cancelar.collidepoint(e.pos):
                        _click_opcion()
                        if resultado:
                            _fijar(fase="resultado")
                        else:
                            _comprobar()
                    continue
                if fase == "error":
                    if reintentar is not None and reintentar.collidepoint(e.pos):
                        _click_opcion()
                        if resultado.get("hay") and resultado.get("paquete") \
                                and actualizador.puede_autoactualizar():
                            _descargar()
                        else:
                            _comprobar()
                    elif cambiar is not None and cambiar.collidepoint(e.pos):
                        _click_opcion()
                        url_texto = actualizador.url_base()
                        _fijar(fase="url")
                    elif web is not None and web.collidepoint(e.pos):
                        _click_opcion()
                        actualizador.abrir_web(base)
                elif fase == "resultado":
                    if actualizar is not None and actualizar.collidepoint(e.pos) and \
                            resultado.get("hay") and resultado.get("paquete"):
                        _click_opcion()
                        _descargar()
                    elif reintentar is not None and reintentar.collidepoint(e.pos):
                        _click_opcion()
                        _comprobar()
                    elif cambiar is not None and cambiar.collidepoint(e.pos):
                        _click_opcion()
                        url_texto = actualizador.url_base()
                        _fijar(fase="url")
                    elif web is not None and web.collidepoint(e.pos):
                        _click_opcion()
                        actualizador.abrir_web(base)


def pantalla_recompensa_pesadilla(pantalla, font):
    """Muestra las recompensas obtenidas al completar una Pesadilla."""
    import recompensas
    datos = recompensas.cargar()
    reloj = pygame.time.Clock()
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("recompensa")
    particulas = estilo.ParticulasAmbiente(
        cantidad=64, velocidad=1.1, tam=(1, 4), subir=True,
        colores=((255, 70, 120), (190, 90, 255), (255, 210, 120)))

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 224)
        particulas.actualizar()
        particulas.dibujar(pantalla)
        estilo.titulo(pantalla, "PESADILLA COMPLETADA", y=44, tam=60,
                      color=(255, 90, 130),
                      progreso=estilo.progreso_entrada(inicio, 40, 620,
                                                       tiempo_ms=ahora),
                      tipo=tipo_anim)
        estilo.texto_animado_centrado(
            pantalla, "Sobreviviste a la maldicion de sangre", 136,
            progreso=estilo.progreso_entrada(inicio, 260, 420,
                                             tiempo_ms=ahora),
            tipo=tipo_anim, tam=28, color=(255, 190, 210), negrita=True)

        panel_w = min(980, ANCHO - 100)
        panel_h = min(460, max(300, ALTO - 208 - 54 - 26 - 30))
        panel = pygame.Rect(ANCHO // 2 - panel_w // 2, 208,
                            panel_w, panel_h)
        estilo.panel(pantalla, panel, borde=(255, 90, 130),
                     fondo=(28, 16, 30), radio=26)
        estilo.texto_animado_centrado(
            pantalla, "RECOMPENSAS DESBLOQUEADAS", panel.y + 34,
            progreso=estilo.progreso_entrada(inicio, 380, 420,
                                             tiempo_ms=ahora),
            tipo=tipo_anim, tam=30, color=(255, 220, 120), negrita=True)

        filas = [
            ("ORO BONIFICADO",
             f"{datos['bonus_partidas']} partida(s) con oro x"
             f"{datos['bonus_oro_mult']:.1f}",
             (255, 214, 90)),
            ("VAMPIRA TEMPORAL",
             f"{datos['vampira_usos']} uso(s) disponible(s) · solo Pesadilla",
             (255, 130, 190)),
            ("PESADILLAS COMPLETADAS",
             str(datos["pesadillas_completadas"]),
             (170, 150, 255)),
        ]
        paso_fila = min(78, max(44, (panel_h - 150) // 3))
        for i, (etiqueta, valor, color) in enumerate(filas):
            y = panel.y + 96 + i * paso_fila
            p = estilo.progreso_entrada(inicio, 520 + i * 90, 420,
                                        tiempo_ms=ahora)
            estilo.linea_animada(pantalla, etiqueta, panel.x + 60, y,
                                 progreso=p, tipo=tipo_anim, tam=21,
                                 color=(170, 160, 190), negrita=True)
            estilo.linea_animada(pantalla, valor, panel.x + 340, y - 4,
                                 progreso=p, tipo=tipo_anim, tam=28,
                                 color=color, negrita=True)

        nota_alto = 46
        nota_y = panel.bottom - (58 if panel_h < 380 else 74)
        estilo.texto_ajustado(
            pantalla,
            "La Vampira temporal se elige en la seleccion de clase y solo "
            "puede iniciar partidas en Pesadilla.",
            pygame.Rect(panel.x + 60, nota_y, panel_w - 120, nota_alto),
            tam=17 if panel_h < 380 else 18,
            color=(230, 200, 220), centrar=True)

        continuar = pygame.Rect(ANCHO // 2 - 180,
                                min(ALTO - 62, panel.bottom + 24),
                                360, 50 if panel_h < 380 else 54)
        estilo.boton_animado(
            pantalla, continuar, "CONTINUAR", activo=True,
            hover=estilo.hover(continuar), tam=26,
            progreso=estilo.progreso_entrada(inicio, 900, 420,
                                             tiempo_ms=ahora),
            tipo=tipo_anim, color=(255, 90, 130))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if continuar.collidepoint(e.pos):
                    _click_opcion()
                    return
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                             pygame.K_ESCAPE, preferencias.tecla("pausa")):
                    _click_opcion()
                    return


def game_over(pantalla, font, jugador, info):
    """Pantalla de derrota animada con las estadisticas de la partida."""
    from guardado import guardar_record, cargar_records
    nombre = ""
    reloj = pygame.time.Clock()
    inicio = pygame.time.get_ticks()
    f_stat_lbl = estilo.fuente(16, True)
    f_stat_val = estilo.fuente(32, True)
    f_peq = estilo.fuente(16)
    f_go = estilo.fuente(100, True)
    tipo_anim = estilo.anim_pantalla("gameover")

    records_previos = cargar_records()
    mejor_previo = max((r.get("puntaje", 0) for r in records_previos), default=0)
    nuevo_record = jugador.score > mejor_previo

    # Brasas y chispas ambientales para la pantalla de derrota
    particulas = estilo.ParticulasAmbiente(
        cantidad=58, velocidad=1.0, tam=(1, 3), subir=True,
        colores=((210, 70, 55), (255, 130, 80), (255, 190, 120)))

    while True:
        reloj.tick(FPS)
        t = pygame.time.get_ticks() - inicio

        # Fondo y capa oscura
        if FONDO_MULTI:
            pantalla.blit(FONDO_MULTI, (0, 0))
            estilo.overlay(pantalla, 190)
        else:
            pantalla.fill((10, 6, 12))

        # Brasas ascendentes
        particulas.actualizar()
        particulas.dibujar(pantalla)

        # ---- Titulo GAME OVER animado (entrada, pulso y temblor) ----
        titulo_y = max(46, int(ALTO * 0.08))
        base = f_go.render("GAME OVER", True, (255, 84, 96))
        intro = min(1.0, t / 650.0)
        ease = 1 - (1 - intro) ** 3
        pulso = 1 + 0.028 * math.sin(t * 0.006)
        escala = (0.55 + 0.45 * ease) * pulso
        temblor = int((1 - ease) * 8 * math.sin(t * 0.05))
        ancho = max(1, int(base.get_width() * escala))
        alto = max(1, int(base.get_height() * escala))
        img = pygame.transform.smoothscale(base, (ancho, alto))
        brillo = pygame.transform.smoothscale(base, (int(ancho * 1.16), int(alto * 1.16)))
        brillo.fill((255, 70, 90, 0), special_flags=pygame.BLEND_RGBA_ADD)
        brillo.set_alpha(80)
        centro = (ANCHO // 2 + temblor, titulo_y + 52)
        pantalla.blit(brillo, brillo.get_rect(center=centro))
        pantalla.blit(img, img.get_rect(center=centro))
        pygame.draw.line(pantalla, (190, 60, 70),
                         (ANCHO // 2 - 250, titulo_y + 112),
                         (ANCHO // 2 + 250, titulo_y + 112), 2)
        # Dificultad de la partida, visible junto al titulo
        dif_info = getattr(jugador, "dificultad_info", {})
        dif_nombre = getattr(jugador, "dificultad_nombre", "Normal")
        dif_color = dif_info.get("color", (230, 180, 120))
        dif_txt = f"DIFICULTAD: {str(dif_nombre).upper()}"
        estilo.texto(pantalla, dif_txt, 44, titulo_y + 120,
                     tam=20, color=dif_color, negrita=True)

        if nuevo_record:
            estilo.texto_animado_centrado(
                pantalla, "¡NUEVO RÉCORD!", titulo_y + 120,
                progreso=estilo.progreso_entrada(inicio, 420, 500,
                                                 tiempo_ms=pygame.time.get_ticks()),
                tipo="glow", tam=22, color=(255, 220, 90), negrita=True)

        # ---- Panel de estadisticas de la partida ----
        panel_w = min(1060, ANCHO - 80)
        panel_y = titulo_y + 150
        panel_h = min(470, ALTO - panel_y - 70)
        panel_r = pygame.Rect(ANCHO // 2 - panel_w // 2, panel_y, panel_w, panel_h)
        p_panel = estilo.progreso_entrada(inicio, 260, 460,
                                          tiempo_ms=pygame.time.get_ticks())
        estilo.panel(pantalla, panel_r, borde=(255, 100, 110),
                     fondo=(22, 15, 24), radio=26)
        # Reflejo tenue que recorre el panel mientras entra
        if p_panel < 1.0:
            velo = pygame.Surface(panel_r.size, pygame.SRCALPHA)
            velo.fill((255, 80, 100, int(45 * (1 - p_panel))))
            pantalla.blit(velo, panel_r.topleft)

        mazmorra = info.get("mazmorra", info.get("oleada", jugador.nivel))
        segundos = jugador.tiempo_vida // 60
        tiempo_txt = f"{segundos // 60:02d}:{segundos % 60:02d}"
        stats = [
            ("PUNTAJE", f"{jugador.score:,}"),
            ("NIVEL", str(jugador.nivel)),
            ("MAZMORRA", f"{mazmorra}/{TOTAL_DUNGEONS}"),
            ("CLASE", jugador.clase),
            ("ENEMIGOS", str(getattr(jugador, "enemigos_eliminados", 0))),
            ("ORO", f"${jugador.oro}"),
            ("TIEMPO", tiempo_txt),
            ("RACHA MAX", str(getattr(jugador, "max_racha", 0))),
        ]

        columnas = 4
        margen = 22
        gap = 14
        card_w = (panel_r.width - margen * 2 - gap * (columnas - 1)) // columnas
        card_h = 86
        for i, (etiqueta, valor) in enumerate(stats):
            col = i % columnas
            fila = i // columnas
            r = pygame.Rect(panel_r.x + margen + col * (card_w + gap),
                            panel_r.y + 22 + fila * (card_h + 12), card_w, card_h)
            # Cada tarjeta entra escalonada (sin mover su rect de referencia)
            p = estilo.progreso_entrada(inicio, 420 + i * 55, 420,
                                        tiempo_ms=pygame.time.get_ticks())
            pe = estilo.suavizar(p)
            dy = int(26 * (1 - pe)) if tipo_anim == "rise" else 0
            dx = int((-1 if i % 2 else 1) * 36 * (1 - pe)) if tipo_anim == "slide" else 0
            rd = r.move(dx, dy)
            tarjeta = pygame.Surface(rd.size, pygame.SRCALPHA)
            cel = pygame.Rect(0, 0, rd.width, rd.height)
            pygame.draw.rect(tarjeta, preferencias.color_resaltado() if i == 0
                             else (32, 24, 38), cel, border_radius=14)
            pygame.draw.rect(tarjeta,
                             preferencias.color_acento() if i == 0 else (62, 48, 70),
                             cel, 1, border_radius=14)
            pantalla.blit(estilo.con_alpha(tarjeta, int(255 * pe)), rd.topleft)
            estilo.linea_animada(pantalla, etiqueta, r.x + 14 + dx,
                                 r.y + 10 + dy, progreso=p, tipo=tipo_anim,
                                 tam=16, color=(165, 155, 178), negrita=True,
                                 fuente_propia=f_stat_lbl)
            # El valor se encoge si es muy largo para no salir de la tarjeta
            estilo.texto_ajustado(pantalla, valor,
                                  pygame.Rect(r.x + 10 + dx, r.y + 32 + dy,
                                              r.width - 20, 44),
                                  tam=32, color=estilo.tono_animado(
                                      p, preferencias.color_texto()),
                                  negrita=True, centrar=False, padding_x=4,
                                  padding_y=2)
            if i == 0 and pe > 0.95:
                estilo.barrido_seleccion(pantalla, r, pygame.time.get_ticks(),
                                         color=preferencias.color_acento())

        # ---- Campo de nombre ----
        campo = pygame.Rect(0, 0, min(540, panel_w - 140), 52)
        campo.centerx = panel_r.centerx
        campo.y = panel_r.bottom - 142
        estilo.texto_animado_centrado(
            pantalla, "TU NOMBRE", campo.y - 25,
            progreso=estilo.progreso_entrada(inicio, 980, 380,
                                             tiempo_ms=pygame.time.get_ticks()),
            tipo=tipo_anim, tam=18, color=(175, 160, 185), negrita=True)
        pygame.draw.rect(pantalla, (14, 12, 22), campo, border_radius=12)
        pygame.draw.rect(pantalla, preferencias.color_acento(), campo, 2, border_radius=12)
        cursor = "|" if pygame.time.get_ticks() % 1000 < 500 else " "
        estilo.texto(pantalla, (nombre + cursor)[:16], campo.x + 18, campo.y + 12,
                     tam=28, negrita=True)

        # ---- Boton guardar record ----
        guardar = pygame.Rect(panel_r.centerx - 180, panel_r.bottom - 74, 360, 52)
        estilo.boton_animado(
            pantalla, guardar, "GUARDAR RECORD", activo=True,
            hover=estilo.hover(guardar), tam=26,
            progreso=estilo.progreso_entrada(inicio, 1060, 420,
                                             tiempo_ms=pygame.time.get_ticks()),
            tipo=tipo_anim)
        estilo.texto_animado_centrado(
            pantalla, "ENTER: guardar   ·   ESC: guardar como Jugador",
            panel_r.bottom + 14,
            progreso=estilo.progreso_entrada(inicio, 1180, 380,
                                             tiempo_ms=pygame.time.get_ticks()),
            tipo="typewriter", tam=17, color=(175, 165, 185))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and guardar.collidepoint(e.pos):
                if not nombre.strip(): nombre = "Jugador"
                guardar_record(nombre.strip(), jugador.clase, jugador.score,
                               jugador.nivel, info["oleada"],
                               getattr(jugador, "dificultad", DIFICULTAD_DEFAULT))
                esperar_tecla(pantalla, font, "Puntaje guardado!")
                return
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_RETURN:
                    guardar_record(nombre.strip() or "Jugador", jugador.clase,
                                   jugador.score, jugador.nivel, info["oleada"],
                                   getattr(jugador, "dificultad", DIFICULTAD_DEFAULT))
                    esperar_tecla(pantalla, font, "Puntaje guardado!")
                    return
                elif e.key == pygame.K_ESCAPE:
                    guardar_record("Jugador", jugador.clase, jugador.score,
                                   jugador.nivel, info["oleada"],
                                   getattr(jugador, "dificultad", DIFICULTAD_DEFAULT))
                    esperar_tecla(pantalla, font, "Puntaje guardado!")
                    return
                elif e.key == pygame.K_BACKSPACE:
                    nombre = nombre[:-1]
                elif len(nombre) < 15 and e.unicode.isprintable():
                    nombre += e.unicode


def rescate_cutscene(pantalla, font, jugador):
    """Cinematica de rescate: la jaula del femboy baja, se abre, y el femboy escapa."""
    from configuracion import cargar_img
    reloj = pygame.time.Clock()
    # Variables de estado de la cinematica
    cage_y = -200  # Posicion Y inicial de la jaula (fuera de pantalla)
    target_y = ALTO // 2 - 80  # Posicion Y objetivo de la jaula
    door_open = False  # Si la puerta de la jaula se ha abierto
    femboy_visible = True  # Si el femboy es visible
    femboy_x_offset = 0  # Desplazamiento horizontal del femboy al escapar
    frame = 0  # Contador de frames
    fase = 0  # Fase actual de la cinematica (0-4)
    dialogo_idx = 0  # Indice de la linea de dialogo actual
    dialogo_visible = False
    # Dialogos del femboy al ser rescatado
    dialogo_lineas = [
        f"¡Gracias por rescatarme, {jugador.clase}!",
        "Estuve atrapado en esa jaula por siglos...",
        "Tu valentia es legendaria.",
        "Siempre te recordare.",
        "Ahora debo irme. ¡Cuídate!"
    ]
    # Fuentes para diferentes textos
    fuente_g = estilo.fuente(48, True)
    fuente_p = estilo.fuente(26)
    fuente_d = estilo.fuente(32)
    # Cargar fondo de la cinematica
    fondo_rescate = None
    try:
        img = pygame.image.load(rutas.ruta("assets/images/fondo_femboy.png"))
        fondo_rescate = pygame.transform.scale(img, (ANCHO, ALTO))
    except:
        pass

    thank_img = None
    # Cargar imagen del femboy
    try:
        femboy_img = pygame.image.load(rutas.ruta("assets/images/femboy.png")).convert_alpha()
        femboy_scale = min(140 / femboy_img.get_width(), 140 / femboy_img.get_height())
        femboy_img = pygame.transform.smoothscale(femboy_img,
            (int(femboy_img.get_width() * femboy_scale), int(femboy_img.get_height() * femboy_scale)))
    except:
        femboy_img = None

    # Cargar imagen del jugador
    clase_img = cargar_img(f"{jugador.clase.lower()}.png", (70, 70)) if jugador.clase.lower() != "tanque" else cargar_img("thank.png", (70, 70))
    # Colores representativos de cada clase
    colores_clase = {"Guerrera":(255,200,50),"Maga":(100,150,255),"Arquera":(100,255,100),
                     "Tanque":(180,150,80),"Asesina":(150,50,180),"Vampira":(200,50,100)}

    while True:
        reloj.tick(60)
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            avanzar = ((e.type == pygame.KEYDOWN and
                        e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE, pygame.K_SPACE)) or
                       (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1))
            if avanzar:
                if fase == 3:
                    dialogo_idx += 1
                    if dialogo_idx >= len(dialogo_lineas):
                        fase = 4
                else:
                    return

        frame += 1
        if fondo_rescate:
            pantalla.blit(fondo_rescate, (0, 0))
        else:
            pantalla.fill((10, 10, 20))

        # --- Dibujado de la jaula ---
        cx, cy = ANCHO // 2, int(cage_y)
        pygame.draw.line(pantalla, (100, 100, 100), (cx, 0), (cx, cy), 4)  # Cable de la jaula
        cage_w, cage_h = 200, 180
        cage_r = pygame.Rect(cx - cage_w // 2, cy, cage_w, cage_h)
        # Contorno de la jaula y base (se dibuja primero para que el femboy quede dentro)
        pygame.draw.rect(pantalla, (180, 160, 120), cage_r, 4)
        pygame.draw.line(pantalla, (100, 80, 60), (cage_r.x, cage_r.bottom), (cage_r.right, cage_r.bottom), 6)

        # --- Dibujado del femboy DENTRO de la jaula (detras de las rejas) ---
        if femboy_visible:
            fx = cx + femboy_x_offset
            fy = cage_r.bottom - 55
            if femboy_img:
                femboy_rect = femboy_img.get_rect(center=(fx, fy))
                pantalla.blit(femboy_img, femboy_rect)
            else:
                # Fallback: dibujar femboy como figuras geometricas
                # Cuerpo (triangulo)
                pygame.draw.polygon(pantalla, (255, 150, 200),
                    [(fx, fy - 20), (fx - 14, fy + 15), (fx + 14, fy + 15)])
                # Cabeza (circulo)
                pygame.draw.circle(pantalla, (255, 220, 200), (fx, fy - 35), 14)
                # Cabello (semicirculo)
                pygame.draw.circle(pantalla, (255, 220, 100), (fx, fy - 38), 15, 3)
                # Ojos
                pygame.draw.circle(pantalla, (0, 0, 0), (fx - 5, fy - 37), 2)
                pygame.draw.circle(pantalla, (0, 0, 0), (fx + 5, fy - 37), 2)
                # Mejillas sonrojadas
                pygame.draw.circle(pantalla, (255, 150, 150, 80), (fx - 8, fy - 32), 3)
                pygame.draw.circle(pantalla, (255, 150, 150, 80), (fx + 8, fy - 32), 3)
                # Brazos
                pygame.draw.line(pantalla, (255, 220, 200), (fx - 6, fy + 15), (fx - 8, fy + 30), 4)
                pygame.draw.line(pantalla, (255, 220, 200), (fx + 6, fy + 15), (fx + 8, fy + 30), 4)
                # Ojos brillantes cuando la puerta se abre (fase >= 1)
                if fase >= 1 and door_open:
                    pygame.draw.circle(pantalla, (150, 200, 255), (fx - 8, fy - 33), 2)
                    pygame.draw.circle(pantalla, (150, 200, 255), (fx + 8, fy - 33), 2)

        # --- Rejas de la jaula (se dibujan ENCIMA del femboy) ---
        if not door_open:
            for bx in range(cage_r.x + 15, cage_r.right - 10, 25):
                pygame.draw.line(pantalla, (180, 160, 120), (bx, cage_r.y), (bx, cage_r.bottom), 4)
        else:
            for bx in range(cage_r.x + 15, cage_r.x + cage_w // 2 - 10, 25):
                pygame.draw.line(pantalla, (180, 160, 120), (bx, cage_r.y), (bx, cage_r.bottom), 4)
            door_x = cage_r.right - 15
            pygame.draw.line(pantalla, (180, 160, 120), (door_x, cage_r.y), (door_x + 50, cage_r.y + 60), 3)
            pygame.draw.line(pantalla, (180, 160, 120), (door_x, cage_r.bottom), (door_x + 50, cage_r.bottom - 60), 3)
        # Candado en la puerta
        if not door_open:
            pygame.draw.rect(pantalla, (255, 200, 0), (cx - 8, cage_r.bottom - 25, 16, 16), 2)
            pygame.draw.circle(pantalla, (255, 200, 0), (cx, cage_r.bottom - 17), 3)

        # --- No se dibuja el jugador (circulo y rectangulo eliminados) ---

        # --- Logica de fases de la cinematica ---
        if fase == 0:
            # Fase 0: la jaula baja desde arriba
            if cage_y < target_y:
                cage_y += 2
            else:
                fase = 1
        elif fase == 1:
            # Fase 1: pausa antes de abrir la jaula
            if frame > 90:
                fase = 2
                door_open = True
        elif fase == 2:
            # Fase 2: el femboy sale de la jaula (se mueve a la derecha)
            if femboy_x_offset < 100:
                femboy_x_offset += 2
            else:
                if frame > 210:
                    fase = 3
                    dialogo_idx = 0  # Iniciar dialogo

        # --- Textos de fase ---
        if fase == 0:
            txt = fuente_g.render("RESCATANDO AL FEMBOY...", True, (255, 200, 100))
            pantalla.blit(txt, (ANCHO//2 - txt.get_width()//2, ALTO - 100))
        elif fase == 1:
            txt = fuente_p.render("La jaula ha aterrizado...", True, (200, 200, 200))
            pantalla.blit(txt, (ANCHO//2 - txt.get_width()//2, ALTO - 120))
            txt2 = fuente_g.render("ABRIENDO LA JAULA...", True, (255, 200, 100))
            pantalla.blit(txt2, (ANCHO//2 - txt2.get_width()//2, ALTO - 80))
        elif fase == 2:
            txt = fuente_g.render("¡EL FEMBOY HA SIDO RESCATADO!", True, (100, 255, 100))
            pantalla.blit(txt, (ANCHO//2 - txt.get_width()//2, ALTO - 80))
            # Particulas de celebracion (8 circulos de colores aleatorios)
            for _ in range(8):
                ax = random.randint(50, ANCHO - 50)
                ay = random.randint(50, ALTO - 150)
                pygame.draw.circle(pantalla, (255, random.randint(100, 200), random.randint(100, 200)),
                    (ax, ay), random.randint(2, 6))

        # --- Dialogo del femboy (fase 3) ---
        if fase == 3 and dialogo_idx < len(dialogo_lineas):
            fx = cx + 100
            fy = cage_r.bottom - 55
            if femboy_img:
                femboy_rect = femboy_img.get_rect(center=(fx, fy))
                pantalla.blit(femboy_img, femboy_rect)
            # Burbuja de dialogo
            bx, by = fx, fy - 130
            bw, bh = 500, 80
            burbuja = pygame.Surface((bw, bh), pygame.SRCALPHA)
            burbuja.fill((255, 255, 255, 220))
            pantalla.blit(burbuja, (bx - bw // 2, by))
            pygame.draw.rect(pantalla, (200, 200, 200), (bx - bw // 2, by, bw, bh), 2)
            pygame.draw.polygon(pantalla, (255, 255, 255), [(bx - 10, by + bh), (bx, by + bh + 15), (bx + 10, by + bh)])
            dtext = fuente_d.render(dialogo_lineas[dialogo_idx], True, (30, 30, 30))
            pantalla.blit(dtext, (bx - dtext.get_width() // 2, by + 20))
            continuar = fuente_p.render("Presiona ENTER para continuar...", True, (100, 100, 100))
            pantalla.blit(continuar, (bx - continuar.get_width() // 2, by + bh - 25))

        # --- Pantalla final de agradecimiento (fase 4) ---
        elif fase == 4:
            nombre_clase = jugador.clase
            cc = colores_clase.get(nombre_clase, (255, 255, 255))
            t1 = fuente_g.render(f"{nombre_clase}", True, cc)
            pantalla.blit(t1, (ANCHO//2 - t1.get_width()//2, ALTO - 120))
            if clase_img:
                pantalla.blit(clase_img, (ANCHO//2 + t1.get_width()//2 + 10, ALTO - 135))
            t2 = fuente_g.render("GRACIAS POR JUGAR!", True, (255, 200, 100))
            pantalla.blit(t2, (ANCHO//2 - t2.get_width()//2, ALTO - 70))

        pygame.display.flip()

def pantalla_victoria(pantalla, font, jugador, info):
    """Pantalla de victoria al completar las 20 mazmorras. Guarda record."""
    from guardado import guardar_record
    nombre = ""
    reloj = pygame.time.Clock()
    f_titulo = estilo.fuente(80, True)
    f_stat = estilo.fuente(28)
    inicio = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("victoria")

    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        if FONDO_MULTI:
            pantalla.blit(FONDO_MULTI, (0, 0))
            estilo.overlay(pantalla, 160)
        else:
            pantalla.fill((10, 16, 12))

        estilo.texto_animado_centrado(
            pantalla, "¡VICTORIA!", 42,
            progreso=estilo.progreso_entrada(inicio, 40, 520, tiempo_ms=ahora),
            tipo=tipo_anim, tam=80, color=(255, 218, 80), negrita=True,
            fuente_propia=f_titulo)
        estilo.texto_animado_centrado(
            pantalla, "Has conquistado las 20 mazmorras", 136,
            progreso=estilo.progreso_entrada(inicio, 180, 420, tiempo_ms=ahora),
            tipo=tipo_anim, tam=30, color=(130, 240, 160), negrita=True)

        panel_r = pygame.Rect(ANCHO // 2 - 470, 200, 940, 500)
        estilo.panel(pantalla, panel_r, borde=(255, 210, 80), fondo=(20, 26, 20), radio=24)
        dif_color = getattr(jugador, "dificultad_info", {}).get(
            "color", (255, 225, 110))
        stats = [
            ("PUNTAJE", f"{jugador.score:,}", (255, 225, 110)),
            ("NIVEL", str(jugador.nivel), (255, 225, 110)),
            ("CLASE", jugador.clase, (255, 225, 110)),
            ("ORO", f"${jugador.oro:,}", (255, 225, 110)),
            ("DIFICULTAD", getattr(jugador, "dificultad_nombre", "Normal"),
             dif_color),
        ]
        for i, (etiqueta, valor, color_val) in enumerate(stats):
            y = panel_r.y + 30 + i * 54
            p = estilo.progreso_entrada(inicio, 260 + i * 65, 380, tiempo_ms=ahora)
            estilo.linea_animada(pantalla, etiqueta, panel_r.x + 55, y,
                                 progreso=p, tipo=tipo_anim, tam=21,
                                 color=(170, 185, 170), negrita=True,
                                 fuente_propia=f_stat)
            estilo.linea_animada(pantalla, valor, panel_r.x + 250, y - 6,
                                 progreso=p, tipo=tipo_anim, tam=34,
                                 color=color_val, negrita=True)

        campo = pygame.Rect(panel_r.x + 250, panel_r.y + 305, 550, 66)
        estilo.linea_animada(pantalla, "TU NOMBRE", panel_r.x + 55,
                             panel_r.y + 320,
                             progreso=estilo.progreso_entrada(inicio, 620, 380,
                                                              tiempo_ms=ahora),
                             tipo=tipo_anim, tam=22, color=(170, 185, 170),
                             negrita=True, fuente_propia=f_stat)
        pygame.draw.rect(pantalla, (14, 18, 14), campo, border_radius=12)
        pygame.draw.rect(pantalla, (255, 218, 80), campo, 2, border_radius=12)
        cursor = "|" if pygame.time.get_ticks() % 1000 < 500 else " "
        estilo.texto(pantalla, (nombre + cursor)[:16], campo.x + 18, campo.y + 17,
                     tam=30, negrita=True)

        guardar = pygame.Rect(panel_r.centerx - 190, panel_r.bottom - 82, 380, 56)
        estilo.boton_animado(pantalla, guardar, "GUARDAR RECORD", activo=True,
                             hover=estilo.hover(guardar), tam=28,
                             progreso=estilo.progreso_entrada(
                                 inicio, 760, 420, tiempo_ms=ahora),
                             tipo=tipo_anim, color=(255, 218, 80))
        estilo.texto_animado_centrado(
            pantalla, "ENTER: guardar   ESC: guardar como Jugador",
            panel_r.bottom + 24,
            progreso=estilo.progreso_entrada(inicio, 880, 380, tiempo_ms=ahora),
            tipo=tipo_anim, tam=19, color=(170, 185, 170))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and guardar.collidepoint(e.pos):
                guardar_record(nombre.strip() or "Jugador", jugador.clase,
                               jugador.score, jugador.nivel, info["oleada"],
                               getattr(jugador, "dificultad", DIFICULTAD_DEFAULT))
                esperar_tecla(pantalla, font, "Record guardado! Gracias por jugar!")
                return
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_RETURN:
                    guardar_record(nombre.strip() or "Jugador", jugador.clase,
                                   jugador.score, jugador.nivel, info["oleada"],
                                   getattr(jugador, "dificultad", DIFICULTAD_DEFAULT))
                    esperar_tecla(pantalla, font, "Record guardado! Gracias por jugar!")
                    return
                elif e.key == pygame.K_ESCAPE:
                    guardar_record("Jugador", jugador.clase, jugador.score,
                                   jugador.nivel, info["oleada"],
                                   getattr(jugador, "dificultad", DIFICULTAD_DEFAULT))
                    esperar_tecla(pantalla, font, "Record guardado! Gracias por jugar!")
                    return
                elif e.key == pygame.K_BACKSPACE:
                    nombre = nombre[:-1]
                elif len(nombre) < 15 and e.unicode.isprintable():
                    nombre += e.unicode

def intro_story(pantalla, font):
    """Muestra la introduccion de la historia al iniciar una nueva partida.

    Todas las lineas comparten el mismo tamano y la misma tipografia para que
    la lectura sea uniforme y se vea bien en cualquier resolucion.
    """
    f_cuerpo = estilo.fuente(36, True)
    f_nota = estilo.fuente(19)

    fases = [
        [
            ("UN FEMBOY HA SIDO CAPTURADO", preferencias.color_acento()),
            ("por un gran dragón rojo...", (238, 205, 135)),
            ("Tu misión es salvarlo antes de que sea muy tarde.", (240, 233, 215)),
        ],
        [
            ("Infíltrate en las mazmorras y derrota enemigos para liberarlo,", (228, 234, 246)),
            ("usa tus habilidades especiales y sé valiente.", (228, 234, 246)),
            ("Te deseo mucha suerte, chauu.", preferencias.color_acento()),
        ],
    ]

    panel_w = min(1240, ANCHO - 120)
    ancho_texto = panel_w - 130
    alto_linea = 60

    # Ajustar cada linea al ancho del panel conservando el mismo tamano/fuente
    bloques = []
    for fase_lineas in fases:
        envueltas = []
        for txt, col in fase_lineas:
            for trozo in _envolver_texto(txt, f_cuerpo, ancho_texto):
                envueltas.append((trozo, col))
        bloques.append(envueltas)

    alto_max = max(len(b) for b in bloques)
    panel_h = min(160 + alto_max * alto_linea, ALTO - 200)
    panel_r = pygame.Rect(ANCHO // 2 - panel_w // 2,
                          ALTO // 2 - panel_h // 2 - 10, panel_w, panel_h)
    siguiente = pygame.Rect(ANCHO // 2 - 170, panel_r.bottom + 30, 340, 56)

    fase = 0
    reloj = pygame.time.Clock()
    tipo_anim = estilo.anim_pantalla("intro")
    inicio_fase = pygame.time.get_ticks()
    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 225)
        estilo.panel(pantalla, panel_r, fondo=(18, 20, 32), radio=26)

        contenido = bloques[fase]
        bloque_h = len(contenido) * alto_linea
        y = panel_r.y + (panel_h - bloque_h) // 2 - 8
        for idx, (txt, col) in enumerate(contenido):
            p = estilo.progreso_entrada(inicio_fase, 60 + idx * 110, 520,
                                        tiempo_ms=ahora)
            estilo.texto_animado_centrado(pantalla, txt, y, progreso=p,
                                          tipo=tipo_anim, tam=36, color=col,
                                          negrita=True, fuente_propia=f_cuerpo)
            y += alto_linea

        p_boton = estilo.progreso_entrada(inicio_fase, 620, 420, tiempo_ms=ahora)
        estilo.boton_animado(pantalla, siguiente, "CONTINUAR", activo=True,
                             hover=estilo.hover(siguiente), tam=26,
                             progreso=p_boton, tipo=tipo_anim)
        estilo.texto_animado_centrado(pantalla, "ENTER o CLIC para continuar",
                                      ALTO - 56, progreso=p_boton,
                                      tipo=tipo_anim, tam=19,
                                      color=(145, 158, 180),
                                      fuente_propia=f_nota)
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            avanzar = ((e.type == pygame.KEYDOWN and
                        e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE))
                       or (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1))
            if avanzar:
                if fase == 0:
                    fase = 1
                    inicio_fase = pygame.time.get_ticks()
                else:
                    return


def esperar_tecla(pantalla, font, msg):
    """Pantalla de aviso que espera ENTER o un clic para continuar."""
    reloj = pygame.time.Clock()
    tipo_anim = estilo.anim_pantalla("aviso")
    inicio = pygame.time.get_ticks()
    while True:
        reloj.tick(FPS)
        ahora = pygame.time.get_ticks()
        _fondo_menu(pantalla, 215)
        panel_r = pygame.Rect(ANCHO // 2 - 360, ALTO // 2 - 150, 720, 300)
        estilo.panel(pantalla, panel_r, fondo=(20, 26, 34), radio=22)
        estilo.texto_animado_centrado(
            pantalla, msg, panel_r.y + 65,
            progreso=estilo.progreso_entrada(inicio, 80, 420, tiempo_ms=ahora),
            tipo=tipo_anim, tam=30, color=(130, 245, 165), negrita=True)
        boton_r = pygame.Rect(panel_r.centerx - 150, panel_r.bottom - 90, 300, 54)
        estilo.boton_animado(pantalla, boton_r, "CONTINUAR", activo=True,
                             hover=estilo.hover(boton_r), tam=25,
                             progreso=estilo.progreso_entrada(inicio, 280, 420,
                                                              tiempo_ms=ahora),
                             tipo=tipo_anim)
        pygame.display.flip()
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                return

def nivel_subida(pantalla, font, jugador):
    """Menu de mejoras al subir de nivel: tarjetas grandes con valores actuales."""
    f_titulo = estilo.fuente(46, True)
    f_sub = estilo.fuente(22)
    f_nombre = estilo.fuente(25, True)
    f_desc = estilo.fuente(16)
    f_val = estilo.fuente(20, True)
    f_peq = estilo.fuente(14)

    cadencia_nueva = max(0.30, jugador.cadencia * 0.85)
    ops = [
        ("ataque", "Ataque +5", "Golpes y disparos mas fuertes.",
         str(jugador.ataque), str(jugador.ataque + 5)),
        ("vida", "Vida +25", "Mas vida maxima y te cura 25 HP.",
         str(jugador.max_vida), str(jugador.max_vida + 25)),
        ("defensa", "Defensa +2", "Reduces el dano que recibes.",
         str(jugador.defensa), str(jugador.defensa + 2)),
        ("velocidad", "Velocidad +1", "Te mueves mas rapido por el mapa.",
         str(jugador.vel), str(jugador.vel + 1)),
        ("regen", "Regeneracion +1/s", "Recuperas vida automaticamente.",
         f"{jugador.regeneracion}/s", f"{jugador.regeneracion + 1}/s"),
        ("vida_extra", "Vida extra +1", "Revives una vez al morir.",
         str(jugador.vidas_extra), str(jugador.vidas_extra + 1)),
        ("cadencia", "Cadencia +15%", "Disparas mas rapido.",
         f"{jugador.cadencia:.2f}x", f"{cadencia_nueva:.2f}x"),
    ]

    sel = 0
    reloj = pygame.time.Clock()
    overlay = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    overlay.fill((4, 6, 12, 215))
    inicio_ms = pygame.time.get_ticks()
    tipo_anim = estilo.anim_pantalla("nivel")
    particulas = estilo.ParticulasAmbiente(
        cantidad=42, velocidad=0.9, tam=(1, 3), subir=True,
        colores=((255, 214, 120), (150, 255, 190), (140, 210, 255)))

    while True:
        ahora = pygame.time.get_ticks()
        reloj.tick(FPS)
        pantalla.blit(overlay, (0, 0))
        particulas.actualizar()
        particulas.dibujar(pantalla)

        panel_w = min(1120, ANCHO - 100)
        panel_h = min(680, ALTO - 60)
        panel_r = pygame.Rect(ANCHO // 2 - panel_w // 2,
                              ALTO // 2 - panel_h // 2, panel_w, panel_h)
        estilo.panel(pantalla, panel_r, fondo=(19, 24, 38), radio=26)
        estilo.texto_animado_centrado(
            pantalla, "¡SUBISTE DE NIVEL!", panel_r.y + 20,
            progreso=estilo.progreso_entrada(inicio_ms, 30, 460, tiempo_ms=ahora),
            tipo="glow", tam=46, color=preferencias.color_acento(),
            negrita=True, fuente_propia=f_titulo)
        estilo.texto_animado_centrado(
            pantalla,
            f"Nivel {jugador.nivel} → {jugador.nivel + 1}   ·   Elige una mejora",
            panel_r.y + 78,
            progreso=estilo.progreso_entrada(inicio_ms, 150, 420, tiempo_ms=ahora),
            tipo="wipe", tam=22, color=(170, 184, 208), fuente_propia=f_sub)

        pad = 30
        gap = 16
        columnas = 2
        filas = (len(ops) + columnas - 1) // columnas
        arriba = panel_r.y + 118
        abajo = panel_r.bottom - 52
        card_w = (panel_r.width - pad * 2 - gap * (columnas - 1)) // columnas
        card_h = max(72, (abajo - arriba - gap * (filas - 1)) // filas)

        rects = []
        for i, (clave, nombre, desc, actual, nuevo) in enumerate(ops):
            col = i % columnas
            fila = i // columnas
            r = pygame.Rect(panel_r.x + pad + col * (card_w + gap),
                            arriba + fila * (card_h + gap), card_w, card_h)
            rects.append(r)
            activa = i == sel
            # Todas las tarjetas comparten la animacion de la pantalla de nivel
            p = estilo.progreso_entrada(inicio_ms, 190 + i * 65, 420, tiempo_ms=ahora)
            pe = estilo.suavizar(p)
            r_dib = r
            tarjeta = pygame.Surface(r_dib.size, pygame.SRCALPHA)
            cel = pygame.Rect(0, 0, r_dib.width, r_dib.height)
            pygame.draw.rect(tarjeta, preferencias.color_resaltado() if activa
                             else (26, 32, 47), cel, border_radius=16)
            pygame.draw.rect(tarjeta, preferencias.color_acento() if activa
                             else (48, 58, 76), cel, 2 if activa else 1,
                             border_radius=16)
            # Barra lateral de acento como en los botones
            pygame.draw.rect(tarjeta, preferencias.color_acento(),
                             (4, 12, 4, max(0, r_dib.height - 24)),
                             border_radius=2)
            if tipo_anim == "wipe":
                corte = int(cel.width * pe)
                if corte > 0:
                    tarjeta = tarjeta.subsurface((0, 0, corte, cel.height)).copy()
            pantalla.blit(estilo.con_alpha(tarjeta, int(255 * pe)), r_dib.topleft)

            estilo.linea_animada(pantalla, nombre, r.x + 18, r.y + 12,
                                 progreso=p, tipo=tipo_anim, tam=25,
                                 color=(preferencias.color_acento() if activa else
                                        tuple(min(255, c + 45)
                                              for c in preferencias.color_texto())),
                                 negrita=True, fuente_propia=f_nombre)
            estilo.linea_animada(pantalla, desc, r.x + 18,
                                 r.y + card_h - 34, progreso=p,
                                 tipo=tipo_anim, tam=16, color=(160, 175, 200),
                                 fuente_propia=f_desc)

            # Valores actual -> nuevo a la derecha
            x_val = r.right - 18
            ancho_nuevo = f_val.size(nuevo)[0]
            estilo.linea_animada(
                pantalla, nuevo, x_val - ancho_nuevo, r.y + 16,
                progreso=p, tipo=tipo_anim, tam=20,
                color=(130, 245, 165) if activa else (190, 210, 225),
                negrita=True, fuente_propia=f_val)
            etiqueta_act = f"actual {actual}"
            estilo.linea_animada(
                pantalla, etiqueta_act,
                x_val - f_peq.size(etiqueta_act)[0], r.y + 42,
                progreso=p, tipo=tipo_anim, tam=14, color=(140, 154, 178),
                fuente_propia=f_peq)

        if 0 <= sel < len(rects):
            p_sel = estilo.progreso_entrada(inicio_ms, 190 + sel * 65, 420,
                                             tiempo_ms=ahora)
            if p_sel > 0.95:
                estilo.barrido_seleccion(pantalla, rects[sel], ahora, velocidad=0.3)

        estilo.texto_animado_centrado(
            pantalla, "↑↓←→ / MOUSE: elegir     ENTER / CLIC: aceptar",
            panel_r.bottom - 32,
            progreso=estilo.progreso_entrada(inicio_ms, 720, 380, tiempo_ms=ahora),
            tipo="fade", tam=18, color=(145, 158, 180))
        pygame.display.flip()

        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); sys.exit()
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos): sel = i
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                for i, r in enumerate(rects):
                    if r.collidepoint(e.pos):
                        _click_opcion()
                        jugador.subir_nivel(ops[i][0]); return
            if e.type == pygame.KEYDOWN:
                if e.key in (preferencias.tecla("izquierda"), preferencias.tecla("arriba")):
                    sel = (sel - 1) % len(ops); _click_opcion()
                elif e.key in (preferencias.tecla("derecha"), preferencias.tecla("abajo")):
                    sel = (sel + 1) % len(ops); _click_opcion()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    _click_opcion()
                    jugador.subir_nivel(ops[sel][0]); return


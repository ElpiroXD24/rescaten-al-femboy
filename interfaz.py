import pygame
from configuracion import (BLANCO, ROJO, VERDE, NEGRO, AZUL, AMARILLO, GRIS,
                           ANCHO, ALTO, EXP_POR_NIVEL, ES_ANDROID)

class UI:
    """Maneja todo el HUD (interfaz de usuario) del juego: barras, textos, cooldowns, avisos."""

    def __init__(self, font):
        self.font = font

    def dibujar_barra_vida(self, pantalla, jugador, x=10, y=10, ancho=300, alto=25):
        """Dibuja la barra de vida del jugador con texto de vida actual/maxima."""
        # Fondo rojo oscuro de la barra
        pygame.draw.rect(pantalla, (60,0,0), (x,y,ancho,alto))
        # Relleno verde proporcional a la vida restante
        pygame.draw.rect(pantalla, VERDE, (x,y,ancho*(jugador.vida/jugador.max_vida),alto))
        # Borde blanco
        pygame.draw.rect(pantalla, BLANCO, (x,y,ancho,alto),2)
        # Texto "vida/max_vida" centrado
        t = self.font.render(f"{jugador.vida}/{jugador.max_vida}", True, BLANCO)
        pantalla.blit(t, (x+ancho//2-t.get_width()//2, y+2))

    def dibujar_barra_exp(self, pantalla, jugador, x=10, y=40, ancho=300, alto=12):
        """Dibuja la barra de experiencia y el nivel actual."""
        # Fondo gris oscuro
        pygame.draw.rect(pantalla, (30,30,30), (x,y,ancho,alto))
        # Relleno amarillo proporcional a la experiencia
        req = jugador.exp_requerida()
        pygame.draw.rect(pantalla, AMARILLO, (x,y,ancho*(jugador.exp/req),alto))
        # Texto "Lvl X (exp/requerido)"
        t = self.font.render(f"Lvl {jugador.nivel} ({jugador.exp}/{req})", True, BLANCO)
        pantalla.blit(t, (x+5, y-2))

    def dibujar_habilidad(self, pantalla, jugador):
        """Dibuja la habilidad secundaria (tecla X) y su cooldown.
        Solo se muestra para Maga, Arquera y Tanque (usan usar_habilidad() generico).
        Guerrera, Asesina y Vampira manejan su X en el panel de clase especifico.
        """
        # Solo Maga, Arquera, Tanque usan el sistema generico de habilidad X; los demas
        # tienen su propio panel de habilidades que ya incluye la tecla X
        if jugador.clase in ("Guerrera", "Asesina", "Vampira", "Maga"):
            return
        # Posicion fija en la esquina superior derecha
        x = ANCHO - 220
        y = 10
        # Color gris si esta en cooldown, celeste si esta listo
        color = (100, 100, 100) if jugador.habilidad_cooldown > 0 else (200, 200, 255)
        # Fondo del panel y nombre de la habilidad
        pygame.draw.rect(pantalla, (30, 30, 30), (x, y, 200, 35))
        t = self.font.render(f"[X] {jugador.habilidad_nombre}", True, color)
        pantalla.blit(t, (x + 5, y + 2))
        if jugador.habilidad_cooldown > 0:
            # Barra de progreso de cooldown
            prog = 1 - jugador.habilidad_cooldown / jugador.habilidad_cooldown_max
            pygame.draw.rect(pantalla, (60, 60, 60), (x, y + 28, 200, 5))
            pygame.draw.rect(pantalla, (100, 100, 200), (x, y + 28, 200 * prog, 5))
            # Texto de segundos restantes (redondeado hacia arriba)
            cd_text = self.font.render(f"{jugador.habilidad_cooldown//60+1}s", True, (180, 180, 180))
            pantalla.blit(cd_text, (x + 160, y + 2))
        else:
            # Indicador de "LISTO" en verde
            t2 = self.font.render("LISTO", True, (100, 255, 100))
            pantalla.blit(t2, (x + 155, y + 2))
        # Borde amarillo cuando la habilidad esta activa
        if jugador.habilidad_activa:
            pygame.draw.rect(pantalla, (255, 255, 0), (x, y, 200, 35), 2)

    def dibujar_info(self, pantalla, jugador, info):
        """Dibuja toda la informacion del jugador y el estado de la partida en pantalla."""
        # Barras de vida y experiencia
        self.dibujar_barra_vida(pantalla, jugador)
        self.dibujar_barra_exp(pantalla, jugador)
        # Las habilidades se dibujan en el panel unificado de la derecha,
        # dejando libre la esquina superior derecha para la zona segura.

        # Columna izquierda de datos del jugador
        y = 60
        datos = [
            f"Clase: {jugador.clase}",
            f"Dificultad: {getattr(jugador, 'dificultad_nombre', 'Normal')}",
            # Mazmorra actual / total, con estado (combate/descanso)
            f"Mazmorra: {info.get('mazmorra', info['oleada'])}/{info.get('total_mazmorras', '?')} ({info['estado']})",
            f"Oro: ${jugador.oro}",
            # Stats principales
            f"ATQ:{jugador.ataque} DEF:{jugador.defensa} VEL:{jugador.vel}",
        ]
        # Regeneracion solo se muestra si es > 0 (se obtiene al subir de nivel)
        if jugador.regeneracion > 0:
            datos.append(f"Regen: +{jugador.regeneracion} HP/s")
        # Vidas extra (revivir al morir)
        if jugador.vidas_extra > 0:
            datos.append(f"Vidas extra: {jugador.vidas_extra}")
        # Bonos meta obtenidos al completar Pesadilla
        if getattr(jugador, "bonus_oro_activo", False):
            datos.append(f"Bono de oro: x{jugador.bonus_oro_mult:.1f}")
        if getattr(jugador, "vampira_temporal", False):
            datos.append("Vampira temporal (Pesadilla)")
        # Vampira muestra su racha de asesinatos actual y maxima
        if jugador.clase == "Vampira":
            datos.append(f"Racha: {jugador.racha_asesinatos} (max: {jugador.max_racha})")
        for t in datos:
            color_txt = BLANCO
            if t.startswith("Dificultad:"):
                color_txt = getattr(jugador, "dificultad_info", {}).get(
                    "color", BLANCO)
            pantalla.blit(self.font.render(t, True, color_txt), (10, y))
            y += 25

        # --- Barra de Ultimate (centro superior) ---
        if jugador.clase in ("Vampira", "Guerrera", "Asesina", "Maga", "Arquera", "Tanque"):
            ux, uy = ANCHO // 2 - 150, 15
            # Fondo de la barra
            pygame.draw.rect(pantalla, (40, 10, 20), (ux, uy, 300, 18))
            # Progreso (0.0 a 1.0)
            prog = jugador.ultimate_bar / jugador.ultimate_max
            # Colores distintivos por clase cuando esta llena vs cargando
            colores = {
                "Vampira": ((200,50,100),(255,100,200)),
                "Guerrera": ((180,130,50),(255,220,80)),
                "Asesina": ((120,0,80),(200,50,180)),
                "Maga": ((80,80,200),(150,150,255)),
                "Arquera": ((80,180,80),(150,255,150)),
                "Tanque": ((180,150,80),(220,200,120)),
            }
            base, full = colores.get(jugador.clase, ((100,100,100),(200,200,200)))
            # Color mas brillante cuando esta al 100%
            color_bar = full if prog >= 1 else base
            pygame.draw.rect(pantalla, color_bar, (ux, uy, 300 * prog, 18))
            pygame.draw.rect(pantalla, BLANCO, (ux, uy, 300, 18), 1)
            # Texto: "DEFINITIVA [C]" si cargado, o "%" si cargando
            label_ulti = "DEFINITIVA [C]" if prog >= 1 else f"Ultimate {int(prog*100)}%"
            c = AMARILLO if prog >= 1 else (180, 180, 180)
            t = self.font.render(label_ulti, True, c)
            pantalla.blit(t, (ux + 150 - t.get_width() // 2, uy + 1))

        # --- Panel de habilidades por clase (unificado) ---
        def _panel(skills, max_cds, bar_color, activos=None, ult_label="ULTIMATE"):
            if ES_ANDROID:
                # En Android los cooldowns se muestran sobre los botones tactiles.
                return
            y_base = max(260, ALTO - 190)
            for i, (key, cd, ready, label) in enumerate(skills):
                yp = y_base + i * 40
                c = (100, 100, 100) if not ready else (200, 200, 255)
                pygame.draw.rect(pantalla, (30, 30, 30), (ANCHO-220, yp, 200, 30))
                pygame.draw.rect(pantalla, BLANCO, (ANCHO-220, yp, 200, 30), 1)
                pantalla.blit(self.font.render(f"[{key}] {label}", True, c), (ANCHO-215, yp + 2))
                if key == "C":
                    st = ult_label if ready else f"{int(jugador.ultimate_bar)}%"
                else:
                    if cd > 0:
                        mc = max_cds.get(key, 6000)
                        p = 1 - cd / mc
                        pygame.draw.rect(pantalla, (60, 60, 60), (ANCHO-220, yp + 26, 200, 4))
                        pygame.draw.rect(pantalla, bar_color, (ANCHO-220, yp + 26, 200 * p, 4))
                    st = "LISTO" if ready else f"{cd//1000+1}s"
                t2 = self.font.render(st, True, (100, 255, 100) if ready else (180, 180, 180))
                pantalla.blit(t2, (ANCHO-30 - t2.get_width(), yp + 2))
                if activos and activos.get(key, False):
                    pygame.draw.rect(pantalla, AMARILLO, (ANCHO-220, yp, 200, 30), 2)
        hc = lambda: 0 if jugador.habilidad_cooldown <= 0 else jugador.habilidad_cooldown*17
        hr = lambda: jugador.habilidad_cooldown <= 0
        if jugador.clase == "Vampira":
            _panel([("X",jugador.drenaje_cooldown,jugador.drenaje_cooldown<=0,"DRENAJE"),
                    ("Z",jugador.manto_cooldown,jugador.manto_cooldown<=0,"MANTO"),
                    ("Y",jugador.murcielago_cooldown,jugador.murcielago_cooldown<=0,"MURCIELAGO"),
                    ("C",0,jugador.ultimate_bar>=jugador.ultimate_max and not jugador.ultimate_activa,"FRENESI")],
                   {"X":8000,"Z":15000,"Y":25000},(200,50,100),{"Z":jugador.manto_activo,"Y":jugador.murcielago_activo})
        elif jugador.clase == "Guerrera":
            _panel([("Z",jugador.corte_cooldown,jugador.corte_cooldown<=0 and not jugador.corte_activo,"CORTE"),
                    ("X",jugador.embestida_cooldown,jugador.embestida_cooldown<=0 and not jugador.embestida_activo,"EMBESTIDA"),
                    ("Y",jugador.acometida_cooldown,jugador.acometida_cooldown<=0,"ACOMETIDA"),
                    ("C",0,jugador.ultimate_bar>=jugador.ultimate_max and not jugador.ultimate_activa,"VALQUIRIA")],
                   {"Z":3000,"X":5000,"Y":7000},(180,130,50),{"Z":jugador.corte_activo,"X":jugador.embestida_activo})
        elif jugador.clase == "Asesina":
            _panel([("Z",jugador.paso_cooldown,jugador.paso_cooldown<=0 and not jugador.paso_activo,"PASO"),
                    ("X",jugador.daga_cooldown,jugador.daga_cooldown<=0,"DAGAS"),
                    ("Y",jugador.humo_cooldown,jugador.humo_cooldown<=0 and not jugador.humo_activo,"HUMO"),
                    ("C",0,jugador.ultimate_bar>=jugador.ultimate_max and not jugador.ultimate_activa,"DANZA")],
                   {"Z":4000,"X":6000,"Y":10000},(150,0,120),{"Z":jugador.paso_activo,"Y":jugador.humo_activo})
        elif jugador.clase == "Maga":
            _panel([("X",hc(),hr(),"EXPLOSION"),
                    ("Z",jugador.teletransporte_cooldown,jugador.teletransporte_cooldown<=0,"TRANSPORTE"),
                    ("Y",jugador.descarga_cooldown,jugador.descarga_cooldown<=0,"DESCARGA"),
                    ("C",0,jugador.ultimate_bar>=jugador.ultimate_max and not jugador.ultimate_activa,"TORMENTA")],
                   {"X":6000,"Z":8000,"Y":8000},(100,100,200))
        elif jugador.clase == "Arquera":
            _panel([("X",hc(),hr(),"LLUVIA"),
                    ("Z",jugador.flecha_cooldown,jugador.flecha_cooldown<=0,"FLECHA"),
                    ("Y",jugador.salto_cooldown,jugador.salto_cooldown<=0,"SALTO"),
                    ("C",0,jugador.ultimate_bar>=jugador.ultimate_max and not jugador.ultimate_activa,"CELESTIAL")],
                   {"X":5000,"Z":8000,"Y":6000},(100,200,100))
        elif jugador.clase == "Tanque":
            _panel([("X",hc(),hr(),"INTIMIDAR"),
                    ("Z",jugador.grito_cooldown,jugador.grito_cooldown<=0 and not jugador.grito_activo,"GRITO"),
                    ("Y",jugador.aplastar_cooldown,jugador.aplastar_cooldown<=0,"APLASTAR"),
                    ("C",0,jugador.ultimate_bar>=jugador.ultimate_max and not jugador.ultimate_activa,"MURO")],
                   {"X":8000,"Z":12000,"Y":10000},(180,150,80),{"Z":jugador.grito_activo})

        # Barra de progreso de descanso (esquina inferior izquierda)
        if info["estado"] == "descanso":
            prog = info["descanso_progreso"] / info["descanso_max"]
            # Fondo de la barra
            pygame.draw.rect(pantalla, (30,30,30), (10,ALTO-40,200,15))
            # Relleno azul proporcional al tiempo de descanso restante
            pygame.draw.rect(pantalla, AZUL, (10,ALTO-40,200*prog,15))
            pygame.draw.rect(pantalla, BLANCO, (10,ALTO-40,200,15),1)
            # Texto de segundos restantes
            t = self.font.render(f"Descanso: {info['descanso_max']-info['descanso_progreso']}s", True, BLANCO)
            pantalla.blit(t, (220, ALTO-40))
        # Aviso de Boss activo en el centro de la pantalla
        if info.get("boss"):
            t = self.font.render("! BOSS ACTIVO !", True, (255,50,50))
            pantalla.blit(t, (ANCHO//2 - t.get_width()//2, 100))

    def dibujar_aviso_descanso(self, pantalla):
        """Muestra un aviso en pantalla durante el periodo de descanso."""
        t = self.font.render("DESCANSO - Mejor en las tiendas!", True, AMARILLO)
        pantalla.blit(t, (ANCHO//2 - t.get_width()//2, ALTO-80))

"""
ARCHIVO: oleadas.py
Sistema de oleadas del juego. Controla la generacion de enemigos,
la aparicion de jefes, los periodos de descanso entre oleadas,
y la deteccion de fin del juego (oleada 20 completada).
"""

import pygame, random
from configuracion import (TIEMPO_DESCANSO_BASE, RETRASO_MENU_NIVEL, RESPIRO_POST_MENU,
                           OLEADA_ENEMIGOS_BASE, OLEADA_ENEMIGOS_POR_OLEADA,
                           TOTAL_DUNGEONS, DIFICULTAD_DEFAULT, obtener_dificultad)
from enemigos import crear_enemigo, crear_boss


class SistemaOleadas:
    """Controla el flujo de oleadas: spawn de enemigos, bosses, descansos y fin del juego.
    
    Ciclo de vida de una oleada:
    1. COMBATE: spawnea enemigos gradualmente hasta agotar los restantes
    2. Aparece un jefe cuando se acabaron los enemigos normales
    3. Al morir el jefe, inicia DESCANS0 (si no es la ultima oleada)
    4. DESCANS0: tiempo para comprar en tiendas, luego inicia la siguiente oleada
    """

    def __init__(self, dificultad=DIFICULTAD_DEFAULT):
        # Dificultad elegida para la partida y sus multiplicadores
        self.dificultad = str(dificultad).lower()
        self.dificultad_info = obtener_dificultad(self.dificultad)
        # Oleada actual (empieza en 1)
        self.oleada = 1
        # Estado actual: "combate" o "descanso"
        self.estado = "combate"
        # Cantidad de enemigos que faltan por spawnear en esta oleada
        total_inicial = self._total_para(self.oleada)
        self.enemigos_restantes = total_inicial
        # Duracion del descanso en frames (se reduce con cada oleada)
        self.tiempo_descanso = TIEMPO_DESCANSO_BASE
        # Contador de frames transcurridos en el descanso actual
        self.contador_descanso = 0
        # Contador de frames para espaciar el spawn de enemigos
        self.contador_spawn = 0
        # Intervalo de frames entre cada spawn (se reduce en oleadas avanzadas)
        self.spawn_rate = max(2, int(round(20 * self.dificultad_info["spawn_rate"])))
        # Total de enemigos que tiene esta oleada (incluyendo los ya spawneados)
        self.total_enemigos_oleada = total_inicial
        # Enemigos eliminados en esta oleada
        self.enemigos_muertos_oleada = 0
        # Maximo de enemigos simultaneos en pantalla
        self.max_enemigos_pantalla = self._limite_pantalla(self.oleada)
        # Indica si hay un boss activo en la oleada actual
        self.boss_activo = False
        # Indica si el boss ya fue spawneado (para no spawnearlo dos veces)
        self.boss_spawneado = False
        # Bandera de juego completado (oleada 20 superada)
        self.game_complete = False

    def _total_para(self, oleada):
        """Calcula los enemigos totales de una oleada segun la dificultad."""
        mult = self.dificultad_info["cantidad_enemigos"]
        base = max(1, int(round(OLEADA_ENEMIGOS_BASE * mult)))
        extra = max(0, int(round(OLEADA_ENEMIGOS_POR_OLEADA * mult)))
        return base + extra * (oleada - 1)

    def _limite_pantalla(self, oleada):
        """Maximo de enemigos simultaneos, ajustado por dificultad."""
        mult = min(1.25, self.dificultad_info["cantidad_enemigos"])
        return max(10, min(60, int(round(min(18 + oleada * 3, 50) * mult))))

    def iniciar_oleada(self):
        """Prepara los parametros para la siguiente oleada.
        
        Cuanto mas avanzada la oleada:
        - Mas enemigos totales
        - Spawnean mas rapido (spawn_rate mas bajo)
        - Mas enemigos simultaneos permitidos
        - En oleada 20 solo aparece el boss (sin enemigos normales)
        """
        self.oleada += 1
        # Calcular cantidad de enemigos: base + extra por oleada, con dificultad
        self.total_enemigos_oleada = self._total_para(self.oleada)
        self.enemigos_restantes = self.total_enemigos_oleada
        self.estado = "combate"
        self.enemigos_muertos_oleada = 0
        # Los enemigos spawnean mas rapido en oleadas avanzadas (y dificultades altas)
        self.spawn_rate = max(2, int(round(
            max(3, 18 - self.oleada) * self.dificultad_info["spawn_rate"])))
        # Limite de enemigos en pantalla aumenta con la oleada y la dificultad
        self.max_enemigos_pantalla = self._limite_pantalla(self.oleada)
        self.boss_activo = False
        self.boss_spawneado = False
        # Oleada 20: solo jefe final, sin enemigos normales
        if self.oleada >= TOTAL_DUNGEONS:
            self.enemigos_restantes = 0

    def empezar_descanso(self):
        """Inicia el periodo de descanso entre oleadas.
        
        Durante el descanso el jugador puede comprar mejoras en las tiendas.
        La duracion del descanso se reduce en oleadas avanzadas.
        """
        self.estado = "descanso"
        self.contador_descanso = 0
        # El descanso debe durar al menos lo suficiente para mostrar el menu de
        # subida de nivel y dejar un respiro antes de la proxima oleada.
        minimo = RETRASO_MENU_NIVEL + RESPIRO_POST_MENU + 30
        self.tiempo_descanso = max(minimo, TIEMPO_DESCANSO_BASE - self.oleada * 10)

    def update(self, jugador_rect, enemigos):
        """Actualiza el estado de la oleada cada frame.
        
        Logica principal:
        - En combate: spawnea enemigos hasta agotarlos, luego spawnea boss
        - Boss eliminado: fin de oleada (victoria si es oleada 20, sino descanso)
        - En descanso: cuenta regresiva para siguiente oleada
        """
        if self.estado == "combate":
            # Spawn gradual de enemigos mientras queden y no se supere el limite
            if self.enemigos_restantes > 0 and len(enemigos) < self.max_enemigos_pantalla:
                self.contador_spawn += 1
                if self.contador_spawn >= self.spawn_rate:
                    self.contador_spawn = 0
                    enemigos.append(crear_enemigo(self.oleada, jugador_rect,
                                                  self.dificultad))
                    self.enemigos_restantes -= 1
            # Cuando se acaban los enemigos para spawnear, aparece el boss
            elif self.enemigos_restantes <= 0 and not self.boss_spawneado:
                enemigos.append(crear_boss(self.oleada, self.dificultad,
                                           jugador_rect))
                self.boss_spawneado = True
                self.boss_activo = True
            # Boss eliminado y sin enemigos vivos: determinar si es victoria o descanso
            # len(enemigos)==0 evita que la oleada termine mientras aun hay enemigos en pantalla (ej: invocados)
            elif self.enemigos_restantes <= 0 and self.boss_spawneado and not self.boss_activo and len(enemigos) == 0:
                if self.oleada >= TOTAL_DUNGEONS:
                    self.game_complete = True
                else:
                    self.empezar_descanso()
        elif self.estado == "descanso":
            self.contador_descanso += 1
            # Cuando termina el tiempo de descanso, iniciar siguiente oleada
            if self.contador_descanso >= self.tiempo_descanso:
                self.iniciar_oleada()

    def boss_muerto(self):
        """Marca al boss actual como eliminado (llamado desde main.py)."""
        self.boss_activo = False

    def enemigo_muerto(self):
        """Incrementa el contador de enemigos eliminados en la oleada actual."""
        self.enemigos_muertos_oleada += 1

    def en_descanso(self):
        """Retorna True si el juego esta en periodo de descanso."""
        return self.estado == "descanso"

    def is_game_complete(self):
        """Retorna True si se completaron las 20 oleadas."""
        return self.game_complete

    def get_info(self, enemigos_activos=0):
        """Retorna un diccionario con datos de la oleada para la UI.
        
        Incluye: numero de oleada, estado, enemigos restantes, progreso de descanso,
        indicador de boss activo, y progreso de mazmorras.
        """
        return {
            "oleada": self.oleada,
            "estado": self.estado,
            "restantes": enemigos_activos + self.enemigos_restantes,
            "total": self.total_enemigos_oleada,
            "descanso_progreso": self.contador_descanso,
            "descanso_max": self.tiempo_descanso,
            "boss": self.boss_activo,
            "mazmorra": self.oleada,
            "total_mazmorras": TOTAL_DUNGEONS,
            "dificultad": self.dificultad,
            "dificultad_nombre": self.dificultad_info["nombre"],
            "dificultad_color": self.dificultad_info["color"],
        }

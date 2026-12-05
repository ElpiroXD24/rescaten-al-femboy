"""
ARCHIVO: supervivencia.py
ESTA ES LA PRIMERA VERSIÓN DE ESTE JUEGO,
NO SE USA EN MAIN.PY NI AFECTA LA JUGABILIDAD DEL MISMO
ES SOLO PARA VER EL ANTES Y DESPUÉS DEL JUEGO
"""

import pygame, random, math
import estilo
pygame.init()

ANCHO, ALTO = 1000, 650
pantalla = pygame.display.set_mode((ANCHO, ALTO))
pygame.display.set_caption("RPG GOD MODE FINAL PRO MAX")

reloj = pygame.time.Clock()
font = estilo.fuente(26)

# Colores basicos
BLANCO=(255,255,255)
ROJO=(255,0,0)
VERDE=(0,255,0)
AZUL=(0,0,255)
NEGRO=(0,0,0)

# Stats de clases (version simplificada sin Vampira)
clases = {
    "Guerrero": {"vida":150,"ataque":15,"defensa":5,"vel":4},
    "Mago": {"vida":90,"ataque":25,"defensa":2,"vel":5},
    "Arquero": {"vida":110,"ataque":18,"defensa":3,"vel":6},
    "Tanque": {"vida":250,"ataque":10,"defensa":8,"vel":3},
    "Asesino": {"vida":80,"ataque":30,"defensa":1,"vel":8}
}

def seleccionar_clase():
    """Menu simple de seleccion de clase con teclas numericas."""
    while True:
        pantalla.fill(NEGRO)
        pantalla.blit(font.render("1 Guerrero 2 Mago 3 Arquero 4 Tanque 5 Asesino", True, BLANCO),(150,300))
        for e in pygame.event.get():
            if e.type == pygame.QUIT: pygame.quit(); exit()
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_1: return "Guerrero"
                if e.key == pygame.K_2: return "Mago"
                if e.key == pygame.K_3: return "Arquero"
                if e.key == pygame.K_4: return "Tanque"
                if e.key == pygame.K_5: return "Asesino"
        pygame.display.flip()

clase_actual = seleccionar_clase()

# Estado del jugador (diccionario, no clase como en la version principal)
jugador = {
    "rect": pygame.Rect(500,300,40,40),
    "vida": clases[clase_actual]["vida"],
    "max_vida": clases[clase_actual]["vida"],
    "ataque": clases[clase_actual]["ataque"],
    "defensa": clases[clase_actual]["defensa"],
    "vel": clases[clase_actual]["vel"],
    "nivel":1,
    "exp":0,
    "oro":0
}

enemigos=[]
balas=[]
npc = pygame.Rect(800,300,40,40)  # Tienda NPC

cooldown=0

# Sistema de oleadas simplificado
estado="combate"
oleada=1
enemigos_restantes=10
tiempo_descanso=180
contador_descanso=0

def disparar():
    """Dispara segun la clase seleccionada (patrones basicos)."""
    global cooldown
    if cooldown>0: return

    mx,my=pygame.mouse.get_pos()
    dx=mx-jugador["rect"].centerx
    dy=my-jugador["rect"].centery
    dist=math.hypot(dx,dy)
    if dist!=0:
        dx/=dist; dy/=dist

    def crear_bala(dx,dy,dmg,max_dist):
        balas.append({"x":jugador["rect"].centerx,"y":jugador["rect"].centery,
            "dx":dx,"dy":dy,"dmg":dmg,"dist":0,"max_dist":max_dist})

    if clase_actual=="Guerrero":
        for ang in [-0.2,0,0.2]:
            crear_bala(dx*10+ang*5,dy*10+ang*5,jugador["ataque"]*1.5,150)
        cooldown=25
    elif clase_actual=="Mago":
        crear_bala(dx*6,dy*6,jugador["ataque"]*2.5,400)
        cooldown=40
    elif clase_actual=="Arquero":
        crear_bala(dx*14,dy*14,jugador["ataque"],600)
        cooldown=10
    elif clase_actual=="Tanque":
        for ang in range(0,360,45):
            rad=math.radians(ang)
            crear_bala(math.cos(rad)*6,math.sin(rad)*6,jugador["ataque"],120)
        cooldown=50
    elif clase_actual=="Asesino":
        crear_bala(dx*16,dy*16,jugador["ataque"]*2,100)
        cooldown=8

def crear_enemigo():
    """Crea un enemigo basico en posicion aleatoria."""
    x=random.randint(0,ANCHO)
    y=random.randint(0,ALTO)
    enemigos.append({"rect":pygame.Rect(x,y,30,30),"vida":40})

def subir_nivel():
    """Mejora stats al subir de nivel."""
    jugador["nivel"]+=1
    jugador["ataque"]+=5
    jugador["max_vida"]+=20
    jugador["vida"]=jugador["max_vida"]

# Loop principal
corriendo=True
while corriendo:
    reloj.tick(60)
    pantalla.fill((20,20,40))

    if cooldown>0: cooldown-=1

    for e in pygame.event.get():
        if e.type==pygame.QUIT: corriendo=False
        if e.type==pygame.MOUSEBUTTONDOWN: disparar()

    teclas=pygame.key.get_pressed()

    # Movimiento del jugador
    if jugador["vida"]>0:
        if teclas[pygame.K_w]: jugador["rect"].y-=jugador["vel"]
        if teclas[pygame.K_s]: jugador["rect"].y+=jugador["vel"]
        if teclas[pygame.K_a]: jugador["rect"].x-=jugador["vel"]
        if teclas[pygame.K_d]: jugador["rect"].x+=jugador["vel"]

    jugador["rect"].clamp_ip(pantalla.get_rect())

    # Logica de oleadas simplificada
    if estado=="combate":
        if enemigos_restantes>0:
            if random.randint(1,20)==1:
                crear_enemigo()
                enemigos_restantes-=1
        elif len(enemigos)==0:
            estado="descanso"
            contador_descanso=0
    elif estado=="descanso":
        contador_descanso+=1
        if contador_descanso>=tiempo_descanso:
            oleada+=1
            enemigos_restantes=10+oleada*2
            estado="combate"

    # Movimiento y colision de enemigos
    for enemigo in enemigos[:]:
        dx=jugador["rect"].x-enemigo["rect"].x
        dy=jugador["rect"].y-enemigo["rect"].y
        dist=math.hypot(dx,dy)
        if dist!=0:
            dx/=dist; dy/=dist
        enemigo["rect"].x+=dx*2
        enemigo["rect"].y+=dy*2

        if jugador["rect"].colliderect(enemigo["rect"]):
            jugador["vida"]-=max(1,10-jugador["defensa"])

    # Actualizacion de balas
    for bala in balas[:]:
        bala["x"]+=bala["dx"]
        bala["y"]+=bala["dy"]
        bala["dist"]+=math.hypot(bala["dx"],bala["dy"])

        if bala["dist"]>=bala["max_dist"]:
            balas.remove(bala)
            continue

        r=pygame.Rect(bala["x"],bala["y"],5,5)
        for enemigo in enemigos[:]:
            if r.colliderect(enemigo["rect"]):
                enemigo["vida"]-=bala["dmg"]
                if bala in balas: balas.remove(bala)
                if enemigo["vida"]<=0:
                    enemigos.remove(enemigo)
                    jugador["exp"]+=20
                    jugador["oro"]+=10
                    if jugador["exp"]>=100:
                        jugador["exp"]=0
                        subir_nivel()
                break

    # Tienda (solo disponible durante descanso)
    pygame.draw.rect(pantalla,(0,255,0),npc)
    if jugador["rect"].colliderect(npc) and estado=="descanso":
        pantalla.blit(font.render("E: +5 ATK (50 oro)",True,BLANCO),(650,260))
        if teclas[pygame.K_e] and jugador["oro"]>=50:
            jugador["ataque"]+=5
            jugador["oro"]-=50

    # Dibujado
    for enemigo in enemigos:
        pygame.draw.rect(pantalla,ROJO,enemigo["rect"])
    for bala in balas:
        pygame.draw.rect(pantalla,BLANCO,(bala["x"],bala["y"],5,5))
    pygame.draw.rect(pantalla,AZUL,jugador["rect"])

    # UI basica
    pygame.draw.rect(pantalla,ROJO,(10,10,200,20))
    pygame.draw.rect(pantalla,VERDE,(10,10,200*(jugador["vida"]/jugador["max_vida"]),20))
    pantalla.blit(font.render(f"Clase: {clase_actual}",True,BLANCO),(10,40))
    pantalla.blit(font.render(f"Oleada: {oleada}",True,BLANCO),(10,70))
    pantalla.blit(font.render(f"Oro: {jugador['oro']}",True,BLANCO),(10,100))

    if estado=="descanso":
        pantalla.blit(font.render("DESCANSO - TIENDA ABIERTA",True,BLANCO),(350,300))

    # Game Over
    if jugador["vida"]<=0:
        pantalla.blit(font.render("GAME OVER - R",True,BLANCO),(400,300))
        if teclas[pygame.K_r]:
            jugador["vida"]=jugador["max_vida"]
            jugador["nivel"]=1
            jugador["exp"]=0
            jugador["oro"]=0
            enemigos.clear()

    pygame.display.flip()

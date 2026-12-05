"""
ARCHIVO: version.py
Version central del juego. Se usa en el menu, en la web y en el actualizador.

Al publicar una version nueva:
1. Cambia VERSION, FECHA y NOTAS aqui.
2. Ejecuta: python compilar.py
3. Copia la carpeta descargas/ al servidor de actualizaciones.
"""

VERSION = "2.0.0"
FECHA = "2026-12-04"
CANAL = "estable"
NOMBRE = "Operacion: Rescaten al Femboy"
NOTAS = ("Camara que sigue al jugador, mapa 1.7x con parallax, minimapa, "
         "zona segura dentro del mundo y mejoras de estabilidad.")

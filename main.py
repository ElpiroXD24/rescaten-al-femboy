"""
Punto de entrada para la version Android (Buildozer/python-for-android).

Buildozer busca un archivo llamado main.py. Desde aqui arrancamos el juego
normal; toda la logica esta en principal.py.
"""

from principal import main


if __name__ == "__main__":
    main()

[app]

# Nombre visible de la app
title = Rescaten al Femboy
package.name = rescatenalfemboy
package.domain = org.juego

# Codigo fuente y recursos
source.dir = .
source.include_exts = py,png,jpg,jpeg,mp3,json,txt,ttf,otf
source.exclude_dirs = tests,bin,dist,descargas,build_pyinstaller,saves,datos,web,__pycache__,.git,.github,.vscode,.buildozer,p4a-recipes
source.exclude_patterns = *.spec,*.bat,*.exe,*.zip,*.log,*.md,savegame.json,ajustes.json

version = 2.0.0

# Dependencias (pygame usa SDL2; la receta local parchea el bug de SIMD)
# Fijamos Python 3.10 por compatibilidad con pygame 2.1.0 (p4a v2024.01.21).
requirements = python3==3.10.13,hostpython3==3.10.13,pygame,jpeg,png

# Pantalla
orientation = landscape
fullscreen = 1

# Android
android.permissions = INTERNET
android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True

# python-for-android
# Fijamos una release estable; la receta de pygame se sobreescribe en p4a-recipes/.
p4a.branch = v2024.01.21
p4a.local_recipes = ./p4a-recipes

# Logs
log_level = 2
warn_on_root = 0

[buildozer]
log_level = 2
warn_on_root = 0

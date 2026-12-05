# Salón de la Fama (página web de records)

Página local con los rankings del juego: puntaje, oro acumulado, enemigos,
victorias, pesadillas, mazmorras, nivel y tiempo. Usa la misma base de datos
SQLite que el juego (`datos/juego.db`).

## Cómo iniciar la página

1. Abre `iniciar_web.bat` (o ejecuta `python servidor.py --abrir`).
2. La página se abre en `http://127.0.0.1:8000`.
3. Si el navegador no se abre solo, entra manualmente a esa dirección.

Para detener el servidor, cierra la ventana o pulsa `Ctrl+C`.

## Descargar el ejecutable

1. Compila el juego con `python compilar.py`.
2. El script usa PyInstaller y genera
   `descargas/RescatenAlFemboy_vX.Y.Z.zip` (carpeta portable con el `.exe`,
   `_internal/`, `assets/` y `web/`).
3. Calcula el tamaño y el SHA-256 del ZIP y escribe
   `descargas/manifiesto.json` y `descargas/historial.json`.
4. Abre la web con `iniciar_web.bat`: la sección **Descargar juego** muestra
   la versión, la fecha, el tamaño, el hash y el botón de descarga.

Para publicar una versión nueva cambia `VERSION`, `FECHA` y `NOTAS` en
`version.py` y vuelve a ejecutar `python compilar.py`.

## Actualizaciones desde el juego

- El juego comprueba si hay una versión nueva al arrancar, en segundo plano.
- En el menú principal, **Actualizaciones** muestra la versión instalada, la
  disponible, las notas y un botón para descargar y aplicar el paquete.
- La descarga verifica el tamaño y el SHA-256 antes de instalar.
- En la versión empaquetada (`.exe` de Windows) la actualización se aplica con
  un script auxiliar que espera al cierre del juego, copia los archivos nuevos
  y vuelve a abrir el ejecutable.
- Si ejecutas el juego desde el código fuente, se avisa de que la actualización
  automática solo está disponible en el `.exe`; usa el ZIP de la web.

### Servidor de actualizaciones

La URL se puede cambiar de tres formas (por orden de prioridad):

1. Variable de entorno `JUEGO_ACTUALIZACIONES`.
2. Menú **Actualizaciones** → **Cambiar servidor** (se guarda en `ajustes.json`).
3. Valor por defecto de `configuracion.py` (`http://127.0.0.1:8000`).

## Servidor en red local (LAN)

- Abre `iniciar_web_lan.bat` o ejecuta `python servidor.py --lan --abrir`.
- La consola muestra dos direcciones: la local y la de la red
  (`http://IP-DEL-EQUIPO:8000`).
- En cada instalación del juego, configura esa URL en
  **Actualizaciones → Cambiar servidor**.
- Si Windows lo pide, permite Python en el firewall para que otros equipos
  puedan conectarse.

## Cuentas y verificación

- El registro principal se hace **desde el juego**: menú principal → **Cuenta**.
- También se puede crear una cuenta desde la web, pero quedará **pendiente**.
- Para activar una cuenta creada en la web, inicia sesión una vez desde el
  juego con ese correo y contraseña. Después ya podrás entrar en la web.
- La web solo permite iniciar sesión a cuentas verificadas.
- Las contraseñas se guardan con PBKDF2-HMAC-SHA256 y salt aleatorio.

## Cómo aparecen los records

- Al terminar una partida (derrota o victoria) con sesión iniciada en el juego,
  el resultado se sube automáticamente al perfil.
- El perfil y los rankings se actualizan al recargar la web.
- La sesión del juego se guarda en `datos/sesion.json`.

## Recompensas de Pesadilla

Al completar las 20 mazmorras en **Pesadilla**:

- Las próximas **3 partidas** nuevas reciben un **50% extra de oro**.
- Se obtiene **1 uso temporal de la Vampira**, utilizable **solo en Pesadilla**.
- Las recompensas se guardan en `recompensas.json`.
- La pantalla de recompensas aparece automáticamente tras la victoria.

La Vampira permanente se sigue desbloqueando con el código secreto del menú
principal (`24/12/2010`).

## Archivos

- `web/index.html`, `web/estilos.css`, `web/app.js`: interfaz web.
- `servidor.py`: servidor HTTP, API JSON, `/api/version` y `/descargas/`.
- `cuentas.py`: cuentas, sesión, subida de partidas y rankings en SQLite.
- `recompensas.py`: bonos de oro y usos de Vampira temporal.
- `version.py`: versión, fecha, canal y notas que comparten juego y web.
- `actualizador.py`: comprobación, descarga, verificación y reinicio del juego.
- `rutas.py`: rutas comunes en modo fuente y en el `.exe` empaquetado.
- `compilar.py`: PyInstaller + ZIP + manifiesto e historial de versiones.
- `descargas/`: ZIP publicado, `manifiesto.json`, `historial.json` y `LEEME.txt`.
- `datos/juego.db`: base de datos compartida (se crea automáticamente).

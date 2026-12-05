@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ================================================================
echo   OPERACION: RESCATEN AL FEMBOY - SALON DE LA FAMA (RED LOCAL)
echo   Iniciando el servidor para toda la red local...
echo ================================================================
python servidor.py --lan --abrir
if errorlevel 1 (
    echo.
    echo No se pudo iniciar el servidor. Verifica que Python este instalado.
    echo Si Windows bloquea el puerto, permite Python en el firewall.
)
echo.
echo Copia la direccion "Web en LAN" que aparece arriba para abrirla
echo desde otro dispositivo de la misma red.
pause

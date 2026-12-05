@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ================================================================
echo   OPERACION: RESCATEN AL FEMBOY - SALON DE LA FAMA
echo   Iniciando el servidor local de records...
echo ================================================================
python servidor.py --abrir
if errorlevel 1 (
    echo.
    echo No se pudo iniciar el servidor. Verifica que Python este instalado.
)
pause


@echo off
REM =====================================================
REM INICIO GENERAL DEL SISTEMA
REM Bitacora de Soporte y Dashboard de Monitoreo
REM =====================================================

REM Detectamos automaticamente la carpeta del proyecto.
set "CARPETA_PROYECTO=%~dp0"

REM Nos ubicamos en la carpeta principal.
cd /d "%CARPETA_PROYECTO%"

echo.
echo ==============================================
echo   INICIANDO BITACORA DE SOPORTE Y MONITOREO
echo ==============================================
echo.

REM -----------------------------------------------------
REM PASO 1: Iniciar el backend.
REM -----------------------------------------------------
echo [1/3] Iniciando backend...
call "%CARPETA_PROYECTO%iniciar_backend.bat"

if errorlevel 1 (
    echo ERROR: No fue posible iniciar el backend.
    pause
    exit /b 1
)

REM -----------------------------------------------------
REM PASO 2: Esperar a que el backend este disponible.
REM -----------------------------------------------------
echo.
echo [2/3] Esperando respuesta del backend...

REM Comprobamos que el backend responda correctamente mediante su endpoint de salud.
powershell -NoProfile -Command "$limite=(Get-Date).AddSeconds(30); while ((Get-Date) -lt $limite) { try { $respuesta=Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; if ($respuesta.status -eq 'ok') { exit 0 } } catch { }; Start-Sleep -Seconds 1 }; exit 1"

if errorlevel 1 (
    echo ERROR: El backend no respondio dentro del tiempo esperado.
    pause
    exit /b 1
)

REM -----------------------------------------------------
REM PASO 3: Iniciar el agente de monitoreo.
REM -----------------------------------------------------
echo.
echo [3/3] Iniciando agente de monitoreo...

call "%CARPETA_PROYECTO%iniciar_agente.bat"

if errorlevel 1 (
    echo ERROR: No fue posible iniciar el agente.
    pause
    exit /b 1
)

echo.
echo ==============================================
echo   SISTEMA INICIADO CORRECTAMENTE
echo ==============================================
echo.
echo Backend: http://127.0.0.1:8000
echo Dashboard: http://127.0.0.1:8000
echo Agente de monitoreo: Activo
echo.

exit /b 0

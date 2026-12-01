@echo off
setlocal
REM Inicia el backend empaquetado desde la carpeta del proyecto.
set "ROOT=%~dp0"
set "EXE=%ROOT%ejecutables\backend.exe"
set "LOGDIR=%ROOT%logs"
set "LOG=%LOGDIR%\backend.log"

if not exist "%LOGDIR%" mkdir "%LOGDIR%"
if not exist "%EXE%" (
    echo ERROR: No existe ejecutables\backend.exe. Ejecuta build_backend.bat primero.
    exit /b 1
)

REM Comprueba si existe algun servicio de PostgreSQL en ejecucion.
powershell -NoProfile -Command "$servicio = Get-Service -Name 'postgresql*' -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Running' }; if ($servicio) { exit 0 } else { exit 1 }"

if errorlevel 1 (
    echo ERROR: No se encontro un servicio de PostgreSQL en ejecucion.
    exit /b 1
)

REM Evita iniciar otra instancia si el puerto 8000 ya está ocupado.
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
    echo El backend ya se encuentra en ejecucion o el puerto 8000 esta ocupado.
    exit /b 0
)

REM El .env y frontend\dist se resuelven desde la raíz del proyecto.
cd /d "%ROOT%"
echo Iniciando backend empaquetado...
start "Backend FastAPI" cmd /c ""%EXE%" >> "%LOG%" 2>&1"
exit /b 0

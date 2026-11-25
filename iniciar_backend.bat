
@echo off
REM =====================================================
REM INICIO DEL BACKEND FASTAPI
REM Bitacora de Soporte y Dashboard de Monitoreo
REM =====================================================

REM Detectamos automaticamente la carpeta del proyecto.
set "CARPETA_PROYECTO=%~dp0"

REM Definimos la ruta del interprete de Python.
set "PYTHON=%CARPETA_PROYECTO%.venv\Scripts\python.exe"

REM Definimos la carpeta de registros.
set "CARPETA_LOGS=%CARPETA_PROYECTO%logs"

REM Definimos el archivo donde se guardara el registro del backend.
set "ARCHIVO_LOG=%CARPETA_LOGS%\backend.log"

REM Creamos la carpeta de registros si no existe.
if not exist "%CARPETA_LOGS%" mkdir "%CARPETA_LOGS%"

REM Comprobamos que exista Python.
if not exist "%PYTHON%" (
    echo ERROR: No se encontro Python del entorno virtual.
    echo ERROR: No se encontro Python del entorno virtual. >> "%CARPETA_LOGS%\inicio_error.log"
    exit /b 1
)

REM Comprobamos que PostgreSQL este iniciado.
sc query postgresql-x64-18 | findstr /C:"RUNNING" >nul

if errorlevel 1 (
    echo ERROR: PostgreSQL no esta iniciado.
    echo ERROR: PostgreSQL no esta iniciado. >> "%CARPETA_LOGS%\inicio_error.log"
    exit /b 1
)

REM Comprobamos si el puerto 8000 ya esta ocupado.
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"

if errorlevel 1 (
    echo El backend ya se encuentra en ejecucion o el puerto 8000 esta ocupado.
    exit /b 0
)

REM Nos ubicamos en la carpeta principal del proyecto.
cd /d "%CARPETA_PROYECTO%"

REM Iniciamos FastAPI en una ventana independiente.
echo Iniciando backend FastAPI...

start "Backend FastAPI" cmd /c ""%PYTHON%" -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000 >> "%ARCHIVO_LOG%" 2>&1"

exit /b 0

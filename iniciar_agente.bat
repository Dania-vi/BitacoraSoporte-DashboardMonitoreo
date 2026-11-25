
@echo off
REM =====================================================
REM INICIO DEL AGENTE DE MONITOREO
REM Bitacora de Soporte y Dashboard de Monitoreo
REM =====================================================

REM Detectamos automaticamente la carpeta del proyecto.
set "CARPETA_PROYECTO=%~dp0"

REM Definimos la ruta del ejecutable del agente.
set "AGENTE=%CARPETA_PROYECTO%ejecutables\agente_monitoreo.exe"

REM Definimos la carpeta donde se guardaran los registros.
set "CARPETA_LOGS=%CARPETA_PROYECTO%logs"

REM Creamos la carpeta de registros si no existe.
if not exist "%CARPETA_LOGS%" mkdir "%CARPETA_LOGS%"

REM Comprobamos que exista el ejecutable.
if not exist "%AGENTE%" (
    echo ERROR: No se encontro el ejecutable del agente. >> "%CARPETA_LOGS%\agente_inicio_error.log"
    echo No se encontro el ejecutable del agente.
    exit /b 1
)

REM Evitamos iniciar otra instancia del agente.
powershell -NoProfile -Command "if (Get-Process -Name 'agente_monitoreo' -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"

if errorlevel 1 (
    echo El agente ya se encuentra en ejecucion.
    exit /b 0
)

REM Iniciamos el agente de monitoreo.
echo Iniciando agente de monitoreo...
start "Agente de Monitoreo" "%AGENTE%"

exit /b 0

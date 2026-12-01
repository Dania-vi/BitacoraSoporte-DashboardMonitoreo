@echo off
setlocal
REM Compila backend.exe desde la raíz del repositorio.
set "ROOT=%~dp0"
cd /d "%ROOT%"

echo === COMPILACION DEL BACKEND ===
python --version
if errorlevel 1 (
    echo ERROR: Instala Python 3.12 y agregalo al PATH.
    pause
    exit /b 1
)

REM Crea un entorno virtual aislado si todavía no existe.
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 goto error
)
set "PYTHON=%ROOT%.venv\Scripts\python.exe"

echo [1/4] Instalando dependencias...
"%PYTHON%" -m pip install --upgrade pip
if errorlevel 1 goto error
"%PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto error
"%PYTHON%" -m pip install -r requirements-build.txt
if errorlevel 1 goto error

echo [2/4] Preparando rutas del proyecto...
"%PYTHON%" preparar_backend.py
if errorlevel 1 goto error

echo [3/4] Generando backend.exe...
"%PYTHON%" -m PyInstaller --clean --noconfirm backend.spec
if errorlevel 1 goto error

echo [4/4] Copiando ejecutable...
if not exist "ejecutables" mkdir "ejecutables"
copy /Y "dist\backend.exe" "ejecutables\backend.exe"
if errorlevel 1 goto error

echo Compilacion terminada: ejecutables\backend.exe
pause
exit /b 0

:error
echo ERROR: No fue posible completar la compilacion. Revisa los mensajes anteriores.
pause
exit /b 1

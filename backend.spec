# -*- mode: python ; coding: utf-8 -*-
# Configuracion de PyInstaller para incluir todos los modulos del backend.
from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

# Permite que PyInstaller encuentre el paquete app dentro de backend.
RUTA_BACKEND = str((Path.cwd() / "backend").resolve())
if RUTA_BACKEND not in sys.path:
    sys.path.insert(0, RUTA_BACKEND)

paquetes = ["app", "fastapi", "starlette", "uvicorn", "sqlalchemy",
            "psycopg", "pydantic", "dotenv", "reportlab",
            "requests", "websockets"]
datas, binaries, hiddenimports = [], [], []

# Recopila recursos y modulos que algunas dependencias cargan dinamicamente.
for paquete in paquetes:
    d, b, h = collect_all(paquete)
    datas += d
    binaries += b
    hiddenimports += h

# Incluye todos los submodulos propios de la aplicacion.
hiddenimports += collect_submodules("app")

a = Analysis(["backend_launcher.py"], pathex=[RUTA_BACKEND],
             binaries=binaries, datas=datas, hiddenimports=hiddenimports,
             hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[],
             noarchive=False, optimize=0)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name="backend", debug=False, bootloader_ignore_signals=False,
          strip=False, upx=False, console=True,
          disable_windowed_traceback=False, argv_emulation=False,
          target_arch=None, codesign_identity=None, entitlements_file=None)

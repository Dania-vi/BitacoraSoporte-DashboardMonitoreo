# Punto de entrada de PyInstaller para iniciar FastAPI.
import sys
from pathlib import Path

# En modo .exe, subimos un nivel desde "ejecutables"
# para localizar la carpeta principal del proyecto.
if getattr(sys, "frozen", False):
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent.parent
else:
    CARPETA_PROYECTO = Path(__file__).resolve().parent

# Agrega backend al path para localizar el paquete app.
CARPETA_BACKEND = CARPETA_PROYECTO / "backend"
if str(CARPETA_BACKEND) not in sys.path:
    sys.path.insert(0, str(CARPETA_BACKEND))

from app.main import app
import uvicorn

if __name__ == "__main__":
    # Inicia API, portal y WebSockets.
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

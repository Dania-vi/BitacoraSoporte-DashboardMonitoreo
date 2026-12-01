
# Comprueba que la ruta del backend esté configurada correctamente.
from pathlib import Path

# Localizamos el archivo principal del backend.
archivo = Path("backend/app/main.py")

if not archivo.is_file():
    raise SystemExit(
        "No se encontró backend/app/main.py. "
        "Ejecuta este script desde la raíz del proyecto."
    )

# Leemos el código actual sin modificarlo.
contenido = archivo.read_text(encoding="utf-8")

# Verificamos que exista la configuración correcta para el ejecutable.
bloque_esperado = """if getattr(sys, "frozen", False):
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent.parent
else:
    CARPETA_PROYECTO = Path(__file__).resolve().parents[2]"""

if bloque_esperado not in contenido:
    raise SystemExit(
        "La configuración de rutas no coincide. "
        "Revisa backend/app/main.py."
    )

# No modificamos main.py para evitar duplicar bloques de código.
print("Configuración de rutas verificada correctamente.")

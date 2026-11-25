
# Importa las herramientas necesarias para manejar variables y rutas.
import os
import sys
from pathlib import Path

# Permite cargar las variables de configuración desde un archivo .env.
from dotenv import load_dotenv


# --------------------------------------------------
# 1. DETECTAR LA CARPETA DEL AGENTE
# --------------------------------------------------

# Comprueba si el programa se ejecuta como archivo .exe.
if getattr(sys, "frozen", False):
    # Si es un .exe, busca la configuración junto al ejecutable.
    CARPETA_AGENTE = Path(sys.executable).resolve().parent
else:
    # Si se ejecuta como código Python, busca la configuración junto a este archivo.
    CARPETA_AGENTE = Path(__file__).resolve().parent


# --------------------------------------------------
# 2. CARGAR EL ARCHIVO DE CONFIGURACIÓN
# --------------------------------------------------

# Construye la ruta completa del archivo .env.
RUTA_ENV = CARPETA_AGENTE / ".env"

# Carga las variables configuradas en el archivo .env.
load_dotenv(RUTA_ENV)


# --------------------------------------------------
# 3. OBTENER LAS VARIABLES DE CONFIGURACIÓN
# --------------------------------------------------

# Dirección del backend al que se enviarán las métricas.
URL_API = os.getenv("URL_API", "").rstrip("/")

# Identificador del servidor que se está monitoreando.
SERVIDOR_ID = int(os.getenv("SERVIDOR_ID", "0"))

# Tiempo de espera entre cada envío de métricas, expresado en segundos.
INTERVALO_SEGUNDOS = int(os.getenv("INTERVALO_SEGUNDOS", "60"))


# --------------------------------------------------
# 4. VALIDAR LA CONFIGURACIÓN
# --------------------------------------------------

# Comprueba que se haya configurado la dirección de la API.
if not URL_API:
    raise ValueError(
        "Debes configurar URL_API en el archivo .env del agente."
    )

# Comprueba que se haya indicado un identificador de servidor válido.
if SERVIDOR_ID <= 0:
    raise ValueError(
        "Debes configurar un SERVIDOR_ID válido en el archivo .env."
    )

# Comprueba que el intervalo de envío sea mayor que cero.
if INTERVALO_SEGUNDOS <= 0:
    raise ValueError(
        "INTERVALO_SEGUNDOS debe ser mayor que cero."
    )
# --------------------------------------------------
# 5. CONFIGURACIÓN DEL PROCESAMIENTO POR LOTES
# --------------------------------------------------

# Cantidad máxima de mediciones que se enviarán juntas.
TAMANO_LOTE = int(os.getenv("TAMANO_LOTE", "5"))

# Tiempo máximo de espera para enviar las mediciones acumuladas.
TIEMPO_MAXIMO_LOTE = int(os.getenv("TIEMPO_MAXIMO_LOTE", "120"))

# Comprueba que el tamaño del lote sea positivo.
if TAMANO_LOTE <= 0:
    raise ValueError(
        "TAMANO_LOTE debe ser mayor que cero."
    )

# Comprueba que el tiempo máximo de espera sea positivo.
if TIEMPO_MAXIMO_LOTE <= 0:
    raise ValueError(
        "TIEMPO_MAXIMO_LOTE debe ser mayor que cero."
    )
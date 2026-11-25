
# Permite identificar el sistema operativo y el nombre del equipo.
import platform

# Permite obtener información de CPU, memoria RAM y disco.
import psutil

# Permite medir la latencia de la conexión a Internet.
import socket
import time


def obtener_metricas_servidor():
    """
    Recopila las métricas del equipo donde se ejecuta el agente.
    Esta función es independiente del backend.
    """

    # Inicializa las variables de las métricas.
    uso_cpu = None
    memoria = None
    disco = None

    # Consulta el uso de CPU.
    try:
        uso_cpu = psutil.cpu_percent(interval=1)
    except (psutil.Error, OSError) as error:
        print(f"No se pudo obtener el uso de CPU: {error}")

    # Consulta el uso de memoria RAM.
    try:
        memoria = psutil.virtual_memory()
    except (psutil.Error, OSError) as error:
        print(f"No se pudo obtener la información de RAM: {error}")

    # Determina la unidad principal según el sistema operativo.
    unidad = "C:\\" if platform.system() == "Windows" else "/"

    # Consulta el espacio disponible en disco.
    try:
        disco = psutil.disk_usage(unidad)
    except (psutil.Error, OSError) as error:
        print(f"No se pudo obtener la información del disco: {error}")

    # Inicializa los datos de conectividad.
    internet_disponible = False
    latencia_ms = None

    # Comprueba la conexión a Internet.
    try:
        inicio = time.perf_counter()

        with socket.create_connection(("1.1.1.1", 53), timeout=3):
            fin = time.perf_counter()

        # Convierte la duración de la conexión a milisegundos.
        latencia_ms = round((fin - inicio) * 1000)
        internet_disponible = True

    except OSError as error:
        print(f"No se pudo comprobar Internet: {error}")

    # Evita devolver información incompleta.
    if uso_cpu is None or memoria is None or disco is None:
        raise RuntimeError(
            "No fue posible obtener todas las métricas esenciales del equipo."
        )

    # Devuelve las métricas con los nombres que espera el backend.
    return {
        "nombre_equipo": platform.node(),
        "sistema_operativo": platform.system(),
        "cpu_uso_porcentaje": uso_cpu,
        "ram_uso_porcentaje": memoria.percent,
        "ram_usada_mb": round(memoria.used / (1024 ** 2), 2),
        "disco_uso_porcentaje": disco.percent,
        "disco_libre_gb": round(disco.free / (1024 ** 3), 2),
        "internet_activo": internet_disponible,
        "latencia_ms": latencia_ms,
    }

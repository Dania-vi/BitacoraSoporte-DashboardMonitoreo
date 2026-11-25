
# Permite identificar el sistema operativo y el nombre del equipo.
import platform

# Permite obtener información de CPU, memoria RAM y disco.
import psutil

# Permite medir la latencia de una conexión de red.
import socket
import time


def obtener_metricas_servidor():
    """
    Obtiene las métricas actuales del equipo donde se ejecuta el agente.

    Controla los errores de recopilación para evitar que un fallo
    inesperado cierre el proceso de monitoreo.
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

    # Comprueba la conectividad a Internet independientemente
    # de los resultados de CPU, RAM y disco.
    try:
        inicio = time.perf_counter()

        with socket.create_connection(("1.1.1.1", 53), timeout=3):
            fin = time.perf_counter()

        # Convierte la duración de la conexión a milisegundos.
        latencia_ms = round((fin - inicio) * 1000)
        internet_disponible = True

    except OSError as error:
        print(f"No se pudo comprobar la conexión a Internet: {error}")

    # Si alguna métrica esencial no pudo obtenerse,
    # informa el problema para evitar devolver datos incompletos.
    if uso_cpu is None or memoria is None or disco is None:
        raise RuntimeError(
            "No fue posible obtener todas las métricas esenciales del equipo."
        )

    # Devuelve los datos con los nombres que utiliza el proyecto.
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


# Permite trabajar con rutas y archivos del proyecto.
from pathlib import Path

# Permite controlar el intervalo entre mediciones y los tiempos de espera.
import time

# Permite convertir las mediciones a formato JSON.
import json

# Permite enviar solicitudes HTTP al backend.
import requests

# Permite identificar el nombre del equipo.
import platform

# Permite registrar eventos y errores en archivos de log.
import logging

# Permite acceder a archivos temporales de forma segura.
import os

# Importa la recopilación local de métricas.
from metricas import obtener_metricas_servidor

# Importa la configuración del agente.
from config import (
    URL_API,
    SERVIDOR_ID,
    INTERVALO_SEGUNDOS,
    CARPETA_AGENTE,
    TAMANO_LOTE,
    TIEMPO_MAXIMO_LOTE,
)


# ---------------------------------------------------------
# 1. CONFIGURACIÓN DE RUTAS
# ---------------------------------------------------------

# Endpoint para registrar mediciones individuales.
URL_METRICAS = f"{URL_API}/api/metricas-servidor/"

# Endpoint para registrar varias mediciones juntas.
URL_METRICAS_LOTE = f"{URL_API}/api/metricas-servidor/lote"

# Archivo donde se guardan las mediciones pendientes.
ARCHIVO_PENDIENTES = CARPETA_AGENTE / "metricas_pendientes.jsonl"

# Archivo donde se conservan las mediciones rechazadas.
ARCHIVO_RECHAZADAS = CARPETA_AGENTE / "metricas_rechazadas.jsonl"

# Archivos temporales para actualizar las colas.
ARCHIVO_TEMPORAL = ARCHIVO_PENDIENTES.with_suffix(".tmp")
ARCHIVO_RECHAZADAS_TEMPORAL = ARCHIVO_RECHAZADAS.with_suffix(".tmp")

# Tamaño máximo aceptado por el endpoint del backend.
TAMANO_MAXIMO_API = 50

# Evita enviar lotes mayores al límite de la API.
TAMANO_ENVIO = min(TAMANO_LOTE, TAMANO_MAXIMO_API)


# ---------------------------------------------------------
# 2. CONFIGURACIÓN DE LOGS
# ---------------------------------------------------------

# Carpeta donde se almacenarán los registros.
CARPETA_LOGS = CARPETA_AGENTE / "logs"

# Crea la carpeta si todavía no existe.
CARPETA_LOGS.mkdir(parents=True, exist_ok=True)

# Archivo donde se guardarán los registros.
ARCHIVO_LOG = CARPETA_LOGS / "agente_monitoreo.log"

# Configura el registro de eventos y errores.
logging.basicConfig(
    filename=str(ARCHIVO_LOG),
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    encoding="utf-8"
)

# Obtiene el registrador del agente.
logger = logging.getLogger("agente_monitoreo")


# ---------------------------------------------------------
# 3. FUNCIONES PARA GUARDAR ARCHIVOS
# ---------------------------------------------------------

def convertir_a_json(datos):
    """Convierte una medición a una línea JSON."""

    return json.dumps(datos, ensure_ascii=False) + "\n"


def reemplazar_archivo_atomico(ruta, ruta_temporal, lineas):
    """
    Escribe primero en un archivo temporal y después sustituye
    el archivo original.

    Esto ayuda a evitar que una interrupción deje incompleta
    la cola original de mediciones.
    """

    try:
        with ruta_temporal.open("w", encoding="utf-8") as archivo:
            archivo.writelines(lineas)
            archivo.flush()
            os.fsync(archivo.fileno())

        ruta_temporal.replace(ruta)
        return True

    except OSError as error:
        logger.exception(
            "No se pudo actualizar el archivo %s: %s",
            ruta.name,
            error
        )
        return False


def agregar_lineas_atomico(ruta, ruta_temporal, nuevas_lineas):
    """
    Agrega varias líneas sin sustituir directamente el archivo
    original hasta que la escritura temporal termine correctamente.
    """

    try:
        if ruta.exists():
            with ruta.open("r", encoding="utf-8") as archivo:
                lineas_existentes = archivo.readlines()
        else:
            lineas_existentes = []

        todas_las_lineas = lineas_existentes + nuevas_lineas

        return reemplazar_archivo_atomico(
            ruta,
            ruta_temporal,
            todas_las_lineas
        )

    except OSError as error:
        logger.exception(
            "No se pudieron agregar registros a %s: %s",
            ruta.name,
            error
        )
        return False


def guardar_pendientes_en_lote(mediciones):
    """
    Guarda varias mediciones pendientes en una sola operación.
    Devuelve True solamente cuando la escritura fue exitosa.
    """

    if not mediciones:
        return True

    lineas = [
        convertir_a_json(medicion)
        for medicion in mediciones
    ]

    resultado = agregar_lineas_atomico(
        ARCHIVO_PENDIENTES,
        ARCHIVO_TEMPORAL,
        lineas
    )

    if resultado:
        logger.warning(
            "Se guardaron localmente %s mediciones pendientes.",
            len(mediciones)
        )

    return resultado


def guardar_rechazada(linea):
    """
    Conserva una medición que la API rechazó definitivamente.
    """

    return agregar_lineas_atomico(
        ARCHIVO_RECHAZADAS,
        ARCHIVO_RECHAZADAS_TEMPORAL,
        [linea]
    )


# ---------------------------------------------------------
# 4. ENVÍO DE MEDICIONES INDIVIDUALES
# ---------------------------------------------------------

def enviar_datos(datos):
    """
    Envía una medición al endpoint individual.

    Devuelve:
    True: envío correcto.
    False: error temporal.
    None: rechazo HTTP 4xx.
    """

    try:
        respuesta = requests.post(
            URL_METRICAS,
            json=datos,
            timeout=10
        )

        respuesta.raise_for_status()

        resultado = respuesta.json()

        logger.info(
            "Métrica individual enviada correctamente. ID: %s",
            resultado.get("id")
        )

        return True

    except requests.exceptions.HTTPError as error:
        codigo = error.response.status_code

        logger.error(
            "Error HTTP al enviar una medición individual: %s",
            codigo
        )

        if codigo >= 500:
            return False

        return None

    except requests.exceptions.RequestException as error:
        logger.error(
            "Error de conexión al enviar una medición: %s",
            error
        )
        return False


# ---------------------------------------------------------
# 5. ENVÍO DE MEDICIONES POR LOTES
# ---------------------------------------------------------

def enviar_lote(mediciones):
    """
    Envía varias mediciones al endpoint de procesamiento por lotes.

    El identificador del servidor se envía una sola vez.
    """

    # El backend recibe los datos de cada medición sin repetir
    # el identificador del servidor.
    datos_lote = []

    for medicion in mediciones:
        datos_lote.append({
            clave: valor
            for clave, valor in medicion.items()
            if clave != "servidor_id"
        })

    payload = {
        "servidor_id": SERVIDOR_ID,
        "metricas": datos_lote
    }

    try:
        respuesta = requests.post(
            URL_METRICAS_LOTE,
            json=payload,
            timeout=20
        )

        respuesta.raise_for_status()

        resultado = respuesta.json()

        logger.info(
            "Lote enviado correctamente. Mediciones registradas: %s",
            resultado.get("cantidad_registrada", len(mediciones))
        )

        print(
            f"Lote enviado correctamente: "
            f"{len(mediciones)} mediciones."
        )

        return True

    except requests.exceptions.HTTPError as error:
        codigo = error.response.status_code

        logger.error(
            "Error HTTP al enviar el lote. Código: %s",
            codigo
        )

        # Los errores 5xx pueden ser temporales.
        if codigo >= 500:
            return False

        # Un error 4xx puede requerir revisar las mediciones
        # individualmente para identificar cuáles fueron rechazadas.
        return None

    except requests.exceptions.RequestException as error:
        logger.error(
            "No se pudo conectar con el backend para enviar el lote: %s",
            error
        )
        return False


# ---------------------------------------------------------
# 6. PROCESAR LOTES RECHAZADOS POR LA API
# ---------------------------------------------------------

def procesar_lote_rechazado(mediciones):
    """
    Si el endpoint de lotes rechaza la solicitud, intenta enviar
    las mediciones individualmente.

    Las mediciones rechazadas definitivamente se conservan
    en el archivo de rechazadas.
    """

    for indice, medicion in enumerate(mediciones):

        resultado = enviar_datos(medicion)

        if resultado is True:
            continue

        if resultado is None:
            linea = convertir_a_json(medicion)

            if guardar_rechazada(linea):
                logger.warning(
                    "Una medición fue rechazada y guardada por separado."
                )
                continue

            # Si no se pudo conservar como rechazada,
            # se mantiene en la cola de pendientes.
            return mediciones[indice:]

        # Si existe un error temporal, se conservan
        # esta medición y las siguientes.
        return mediciones[indice:]

    return []


# ---------------------------------------------------------
# 7. PROCESAR UN LOTE Y CONSERVAR LOS ERRORES
# ---------------------------------------------------------

def procesar_lote(mediciones):
    """
    Intenta enviar un lote.

    Si ocurre un error temporal, guarda las mediciones localmente.
    Si existe un rechazo HTTP 4xx, intenta enviarlas individualmente.

    Devuelve True cuando todas las mediciones fueron enviadas
    o quedaron conservadas correctamente en archivos locales.
    """

    if not mediciones:
        return True

    resultado = enviar_lote(mediciones)

    if resultado is True:
        return True

    if resultado is False:
        # Ante un problema temporal, guardar el lote completo.
        if guardar_pendientes_en_lote(mediciones):
            print(
                "No hay comunicación con el backend. "
                "Las mediciones quedaron guardadas localmente."
            )
            return True

        # No se eliminan las mediciones de la memoria
        # si tampoco pudieron guardarse en el archivo.
        return False

    # Si el lote fue rechazado, intentar el envío individual.
    restantes = procesar_lote_rechazado(mediciones)

    if not restantes:
        return True

    # Guardar únicamente las mediciones que todavía no se procesaron.
    if guardar_pendientes_en_lote(restantes):
        return True

    return False


# ---------------------------------------------------------
# 8. REENVIAR MEDICIONES PENDIENTES
# ---------------------------------------------------------

def reenviar_pendientes():
    """
    Recupera las mediciones almacenadas localmente y las envía
    en grupos.

    Si ocurre un error temporal, conserva la medición afectada
    y todas las posteriores.
    """

    if not ARCHIVO_PENDIENTES.exists():
        return

    try:
        with ARCHIVO_PENDIENTES.open("r", encoding="utf-8") as archivo:
            lineas = archivo.readlines()

    except OSError as error:
        logger.exception(
            "No se pudo leer el archivo de pendientes: %s",
            error
        )
        return

    if not lineas:
        return

    print(
        f"Hay {len(lineas)} mediciones pendientes. "
        "Intentando reenviarlas..."
    )

    logger.info(
        "Inicio del reenvío de %s mediciones pendientes.",
        len(lineas)
    )

    pendientes_restantes = []

    indice = 0

    while indice < len(lineas):

        # Preparar un grupo de mediciones.
        grupo_lineas = lineas[indice:indice + TAMANO_ENVIO]

        mediciones = []
        lineas_validas = True

        for linea in grupo_lineas:
            try:
                mediciones.append(json.loads(linea))

            except json.JSONDecodeError:
                # No se elimina una línea dañada.
                pendientes_restantes.extend(lineas[indice:])
                lineas_validas = False

                logger.warning(
                    "Se encontró una línea JSON inválida "
                    "en el archivo de pendientes."
                )
                break

        if not lineas_validas:
            break

        # Verificar que todas las mediciones pertenezcan
        # al servidor configurado para este agente.
        if any(
            medicion.get("servidor_id") != SERVIDOR_ID
            for medicion in mediciones
        ):
            pendientes_restantes.extend(lineas[indice:])

            logger.error(
                "Se encontraron mediciones asociadas a otro servidor. "
                "Se conservarán sin enviarlas."
            )
            break

        # Intentar enviar el grupo.
        resultado = enviar_lote(mediciones)

        if resultado is True:
            indice += len(grupo_lineas)
            continue

        if resultado is None:
            # El lote fue rechazado: intentar cada registro
            # individualmente para identificar los rechazos.
            restantes = procesar_lote_rechazado(mediciones)

            if restantes:
                # Conservar las líneas originales de los registros
                # que todavía no pudieron procesarse.
                cantidad_procesada = len(mediciones) - len(restantes)

                pendientes_restantes.extend(
                    grupo_lineas[cantidad_procesada:]
                )
                pendientes_restantes.extend(lineas[indice + len(grupo_lineas):])
                break

            indice += len(grupo_lineas)
            continue

        # Si ocurrió un error temporal, conservar este grupo
        # y todas las mediciones posteriores.
        pendientes_restantes.extend(lineas[indice:])
        break

    # Actualizar la cola solamente después de procesar los registros.
    if not reemplazar_archivo_atomico(
        ARCHIVO_PENDIENTES,
        ARCHIVO_TEMPORAL,
        pendientes_restantes
    ):
        logger.error(
            "No se pudo actualizar la cola. "
            "El archivo original se conserva."
        )
        return

    if pendientes_restantes:
        logger.warning(
            "Todavía quedan %s mediciones pendientes.",
            len(pendientes_restantes)
        )

        print(
            f"Siguen pendientes {len(pendientes_restantes)} mediciones."
        )

    else:
        logger.info("Todas las mediciones pendientes fueron procesadas.")
        print("Todas las mediciones pendientes fueron procesadas.")


# ---------------------------------------------------------
# 9. PREPARAR UNA MEDICIÓN ACTUAL
# ---------------------------------------------------------

def preparar_medicion(metricas):
    """
    Organiza los datos recopilados con los nombres que espera
    el esquema de validación del backend.
    """

    return {
        "servidor_id": SERVIDOR_ID,
        "cpu_uso_porcentaje": metricas["cpu_uso_porcentaje"],
        "ram_uso_porcentaje": metricas["ram_uso_porcentaje"],
        "ram_usada_mb": metricas["ram_usada_mb"],
        "disco_uso_porcentaje": metricas["disco_uso_porcentaje"],
        "disco_libre_gb": metricas["disco_libre_gb"],
        "internet_activo": metricas["internet_activo"],
        "latencia_ms": metricas["latencia_ms"],
    }


# ---------------------------------------------------------
# 10. FUNCIÓN PRINCIPAL DEL AGENTE
# ---------------------------------------------------------

def ejecutar_agente():
    """
    Recopila métricas periódicamente y las envía por lotes.

    El agente conserva las mediciones en memoria mientras
    acumula el tamaño configurado o espera el tiempo máximo.
    """

    nombre_equipo = platform.node()

    # Lista de mediciones que todavía no forman un lote completo.
    mediciones_acumuladas = []

    # Momento en que comenzó la acumulación del lote.
    inicio_lote = time.monotonic()

    print("==============================================")
    print(" AGENTE DE MONITOREO INICIADO")
    print("==============================================")
    print(f"Equipo: {nombre_equipo}")
    print(f"Servidor asociado: {SERVIDOR_ID}")
    print(f"API: {URL_METRICAS_LOTE}")
    print(f"Intervalo de medición: {INTERVALO_SEGUNDOS} segundos")
    print(f"Tamaño del lote: {TAMANO_ENVIO} mediciones")
    print(f"Tiempo máximo del lote: {TIEMPO_MAXIMO_LOTE} segundos")
    print("Presiona Ctrl + C para detenerlo.\n")

    logger.info(
        "Agente iniciado. Equipo: %s. Servidor: %s.",
        nombre_equipo,
        SERVIDOR_ID
    )

    try:
        while True:

            # 1. Intentar recuperar mediciones pendientes.
            try:
                reenviar_pendientes()

            except Exception:
                logger.exception(
                    "Error inesperado al reenviar mediciones pendientes."
                )

            # 2. Recopilar las métricas actuales.
            try:
                metricas = obtener_metricas_servidor()

            except Exception:
                logger.exception(
                    "Error al recopilar las métricas del equipo."
                )

                print(
                    "No fue posible recopilar las métricas. "
                    "Se volverá a intentar."
                )

                time.sleep(INTERVALO_SEGUNDOS)
                continue

            # 3. Preparar y acumular la medición.
            try:
                medicion = preparar_medicion(metricas)

                mediciones_acumuladas.append(medicion)

                print("\n----- MÉTRICAS RECOPILADAS -----")

                for nombre, valor in metricas.items():
                    print(f"{nombre}: {valor}")

                print(
                    f"Mediciones acumuladas: "
                    f"{len(mediciones_acumuladas)}/{TAMANO_ENVIO}"
                )

                logger.info("Nueva medición recopilada correctamente.")

            except Exception:
                logger.exception(
                    "No se pudo preparar la medición recopilada."
                )

                time.sleep(INTERVALO_SEGUNDOS)
                continue

            # 4. Comprobar si se alcanzó el tamaño del lote.
            lote_completo = (
                len(mediciones_acumuladas) >= TAMANO_ENVIO
            )

            # 5. Comprobar si se alcanzó el tiempo máximo.
            tiempo_transcurrido = time.monotonic() - inicio_lote

            tiempo_agotado = (
                tiempo_transcurrido >= TIEMPO_MAXIMO_LOTE
            )

            # 6. Enviar cuando se cumpla cualquiera de las condiciones.
            if lote_completo or tiempo_agotado:

                print("\nPreparando envío del lote...")

                lote_a_enviar = list(mediciones_acumuladas)

                if procesar_lote(lote_a_enviar):

                    # Limpiar la memoria solamente si el lote
                    # fue enviado o quedó guardado localmente.
                    mediciones_acumuladas.clear()

                    # Reiniciar el contador de tiempo.
                    inicio_lote = time.monotonic()

                else:
                    # Conservar el lote en memoria si no se pudo
                    # enviar ni guardar localmente.
                    logger.error(
                        "El lote permanece en memoria porque "
                        "no pudo conservarse en el archivo local."
                    )

                    print(
                        "ADVERTENCIA: el lote permanece en memoria. "
                        "Se intentará nuevamente."
                    )

            # 7. Esperar antes de la siguiente medición.
            time.sleep(INTERVALO_SEGUNDOS)

    except KeyboardInterrupt:

        print("\nDeteniendo el agente de monitoreo...")

        # Intentar procesar las mediciones que todavía están en memoria.
        if mediciones_acumuladas:

            print(
                f"Intentando guardar o enviar "
                f"{len(mediciones_acumuladas)} mediciones restantes..."
            )

            if not procesar_lote(mediciones_acumuladas):
                logger.error(
                    "No fue posible enviar ni guardar todas "
                    "las mediciones al detener el agente."
                )

        logger.info("Agente de monitoreo detenido manualmente.")

        print("Agente de monitoreo detenido.")


# ---------------------------------------------------------
# 11. INICIAR EL AGENTE
# ---------------------------------------------------------

if __name__ == "__main__":
    ejecutar_agente()


# Permite trabajar con fechas y horas.
from datetime import datetime, timedelta

# Permite esperar entre cada revisión sin bloquear FastAPI.
import asyncio

# Permite registrar información y errores.
import logging

# Importa la sesión de PostgreSQL.
from app.database.session import SessionLocal

# Importa el modelo de los servidores.
from app.models.servidor import Servidor


# Configura el registro de eventos del servicio.
logger = logging.getLogger(__name__)


# Tiempo máximo sin recibir métricas antes de declarar desconexión.
TIEMPO_DESCONEXION_SEGUNDOS = 120

# Frecuencia con la que se revisa el estado de los servidores.
INTERVALO_REVISION_SEGUNDOS = 15


def revisar_servidores_desconectados():
    """
    Comprueba qué servidores llevan más de 120 segundos
    sin enviar mediciones y actualiza su estado.
    """

    # Crea una sesión independiente para esta revisión.
    db = SessionLocal()

    try:
        # Obtiene la fecha y hora actuales.
        ahora = datetime.now()

        # Calcula el límite máximo permitido sin comunicación.
        limite = ahora - timedelta(
            seconds=TIEMPO_DESCONEXION_SEGUNDOS
        )

        # Busca servidores que ya habían establecido comunicación,
        # pero cuya última conexión superó el tiempo permitido.
        servidores = (
            db.query(Servidor)
            .filter(
                Servidor.ultima_conexion.isnot(None),
                Servidor.ultima_conexion < limite,
                Servidor.estado_actual != "Desconectado",
            )
            .all()
        )

        # Cambia el estado de los servidores que dejaron de reportar.
        for servidor in servidores:
            servidor.estado_actual = "Desconectado"

            logger.warning(
                "El servidor %s (ID %s) fue marcado como Desconectado.",
                servidor.nombre_host,
                servidor.id,
            )

        # Guarda los cambios si se encontró algún servidor.
        if servidores:
            db.commit()

    except Exception:
        # Revierte los cambios si ocurre un error.
        db.rollback()

        # Registra el error para facilitar su diagnóstico.
        logger.exception(
            "Error al revisar los servidores desconectados."
        )

    finally:
        # Cierra la conexión con PostgreSQL.
        db.close()


async def ejecutar_revision_desconexiones():
    """
    Ejecuta la revisión periódicamente sin bloquear FastAPI.
    """

    logger.info(
        "Servicio de detección de desconexiones iniciado."
    )

    try:
        while True:
            # Ejecuta la revisión en un hilo para no bloquear
            # el ciclo de eventos de FastAPI.
            await asyncio.to_thread(
                revisar_servidores_desconectados
            )

            # Espera 15 segundos antes de la siguiente revisión.
            await asyncio.sleep(INTERVALO_REVISION_SEGUNDOS)

    except asyncio.CancelledError:
        # Registra el cierre ordenado del servicio.
        logger.info(
            "Servicio de detección de desconexiones detenido."
        )

        raise

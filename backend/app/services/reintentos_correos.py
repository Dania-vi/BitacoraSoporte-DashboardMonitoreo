
# Permite registrar errores y eventos del servicio.
import logging

# Permite controlar ejecuciones simultáneas.
import threading

# Permite crear sesiones independientes con PostgreSQL.
from app.database.session import SessionLocal

# Importa los modelos de alertas y servidores.
from app.models.alerta import Alerta
from app.models.servidor import Servidor

# Importa el servicio encargado de enviar correos.
from app.services.correo import enviar_correo_alerta


# Configura el registro de eventos de este módulo.
logger = logging.getLogger(__name__)

# Evita que dos tareas procesen simultáneamente las mismas alertas.
bloqueo_correos = threading.Lock()


def procesar_alertas_pendientes() -> dict:
    """
    Busca alertas de monitoreo pendientes y vuelve a intentar
    su envío por correo.

    Agrupa las alertas por servidor y solamente las marca
    como enviadas cuando el correo se entrega correctamente.
    """

    # Intenta adquirir el bloqueo sin esperar.
    # Si otro proceso ya está enviando correos, no inicia otro envío.
    if not bloqueo_correos.acquire(blocking=False):
        logger.info(
            "El envío de correos ya está en ejecución. "
            "Se omite esta revisión."
        )

        return {
            "correos_enviados": 0,
            "correos_pendientes": 0,
            "en_proceso": True,
        }

    # Inicializa la sesión para poder cerrarla incluso ante errores.
    db = None

    # Contadores de resultados.
    correos_enviados = 0
    correos_pendientes = 0

    try:
        # Crea una sesión independiente con PostgreSQL.
        db = SessionLocal()

        # Consulta únicamente alertas de monitoreo pendientes.
        alertas_pendientes = (
            db.query(Alerta)
            .filter(
                Alerta.tipo_alerta == "Monitoreo",
                Alerta.correo_enviado.is_(False),
                Alerta.servidor_id.isnot(None),
            )
            .order_by(
                Alerta.servidor_id.asc(),
                Alerta.fecha_hora.asc(),
                Alerta.id.asc(),
            )
            .all()
        )

        # Si no existen alertas pendientes, termina el proceso.
        if not alertas_pendientes:
            logger.info("No existen alertas de monitoreo pendientes.")

            return {
                "correos_enviados": 0,
                "correos_pendientes": 0,
                "en_proceso": False,
            }

        # Agrupa las alertas por identificador de servidor.
        alertas_por_servidor = {}

        for alerta in alertas_pendientes:
            servidor_id = alerta.servidor_id

            if servidor_id not in alertas_por_servidor:
                alertas_por_servidor[servidor_id] = []

            alertas_por_servidor[servidor_id].append(alerta)

        # Procesa cada grupo de alertas por separado.
        for servidor_id, alertas in alertas_por_servidor.items():

            try:
                # Consulta el nombre del servidor.
                servidor = (
                    db.query(Servidor)
                    .filter(Servidor.id == servidor_id)
                    .first()
                )

                # Utiliza un nombre alternativo si no existe.
                nombre_servidor = (
                    servidor.nombre_host
                    if servidor
                    else f"Servidor ID {servidor_id}"
                )

                # Prepara los detalles de las alertas.
                detalles_alertas = []

                for alerta in alertas:
                    detalles_alertas.append(
                        f"""
Métrica: {alerta.metrica_afectada or 'No especificada'}
Valor: {alerta.valor_registrado if alerta.valor_registrado is not None else 'No especificado'}
Nivel: {alerta.nivel_alerta or 'Sin clasificar'}
Descripción: {alerta.mensaje or 'Sin descripción'}
Fecha: {alerta.fecha_hora}
"""
                    )

                # Construye el asunto del correo.
                asunto = (
                    f"Alertas de monitoreo - {nombre_servidor} "
                    f"({len(alertas)} alertas)"
                )

                # Construye el contenido del correo.
                mensaje = f"""
BITÁCORA DE SOPORTE TÉCNICO Y MONITOREO

Se detectaron alertas de monitoreo pendientes de notificación.

Servidor: {nombre_servidor}
Identificador: {servidor_id}

ALERTAS DETECTADAS:

{"".join(detalles_alertas)}

Se recomienda revisar las condiciones reportadas.

Este mensaje fue generado automáticamente
por el sistema de monitoreo.
"""

                # Intenta enviar el correo agrupado.
                correo_enviado = enviar_correo_alerta(
                    asunto=asunto,
                    mensaje=mensaje,
                )

                if correo_enviado:
                    # Marca las alertas únicamente después del envío exitoso.
                    for alerta in alertas:
                        alerta.correo_enviado = True

                    # Confirma los cambios en PostgreSQL.
                    db.commit()

                    correos_enviados += 1

                    logger.info(
                        "Se notificaron %s alertas del servidor %s.",
                        len(alertas),
                        servidor_id,
                    )

                else:
                    # Conserva las alertas pendientes.
                    db.rollback()

                    correos_pendientes += 1

                    logger.warning(
                        "Continúan pendientes %s alertas del servidor %s.",
                        len(alertas),
                        servidor_id,
                    )

            except Exception:
                # Revierte los cambios del grupo si ocurre un error.
                db.rollback()

                correos_pendientes += 1

                logger.exception(
                    "Error al procesar alertas del servidor %s.",
                    servidor_id,
                )

        # Devuelve el resumen de los resultados.
        return {
            "correos_enviados": correos_enviados,
            "correos_pendientes": correos_pendientes,
            "en_proceso": False,
        }

    except Exception:
        # Registra errores generales durante la consulta.
        if db is not None:
            db.rollback()

        logger.exception(
            "Error al consultar las alertas de monitoreo pendientes."
        )

        return {
            "correos_enviados": correos_enviados,
            "correos_pendientes": correos_pendientes,
            "en_proceso": False,
        }

    finally:
        # Cierra la sesión de PostgreSQL.
        if db is not None:
            db.close()

        # Libera el bloqueo para permitir futuras ejecuciones.
        bloqueo_correos.release()

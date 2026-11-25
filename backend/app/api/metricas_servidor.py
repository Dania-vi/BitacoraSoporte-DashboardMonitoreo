
# Importa las herramientas necesarias para crear las rutas de la API.
from fastapi import APIRouter, Depends, HTTPException

# Permite trabajar con las sesiones de PostgreSQL.
from sqlalchemy.orm import Session

# Permite identificar errores de integridad de la base de datos.
from sqlalchemy.exc import IntegrityError

# Permite registrar errores durante el envío de correos.
import logging

# Permite obtener la fecha y hora de la última comunicación.
from datetime import datetime

# Importa la dependencia que proporciona la sesión de la base de datos.
from app.database.dependencies import get_db

# Importa los modelos de métricas y servidores.
from app.models.metrica_servidor import MetricaServidor
from app.models.servidor import Servidor

# Importa los esquemas para recibir mediciones individuales y por lotes.
from app.schemas.metrica_servidor import (
    MetricaServidorCreate,
    MetricaServidorLoteCreate
)

# Importa los servicios y umbrales para clasificar las métricas.
from app.services.alertas_automaticas import (
    revisar_metricas_y_generar_alertas,
    obtener_nivel_alerta,
    UMBRAL_CPU,
    UMBRAL_RAM,
    UMBRAL_DISCO,
)

# Importa el administrador para enviar actualizaciones al dashboard.
from app.services.websocket_manager import manager

# Permite ejecutar el envío de correos sin bloquear FastAPI.
import asyncio

# Importa el servicio centralizado de notificaciones pendientes.
from app.services.reintentos_correos import (
    procesar_alertas_pendientes,
)


# Configura el registro de errores de este módulo.
logger = logging.getLogger(__name__)


# Define las rutas relacionadas con las métricas de los servidores.
router = APIRouter(
    prefix="/api/metricas-servidor",
    tags=["Métricas de servidores"],
)


# Determina el estado general del servidor según sus métricas.
def determinar_estado_servidor(metricas: dict) -> str:
    """
    Clasifica el estado general del servidor.

    Problema tiene prioridad sobre Advertencia.
    Si no existen condiciones anormales, devuelve Activo.
    """

    # Obtiene los valores actuales de las métricas.
    cpu = metricas.get("cpu_uso_porcentaje")
    ram = metricas.get("ram_uso_porcentaje")
    disco = metricas.get("disco_uso_porcentaje")
    internet = metricas.get("internet_activo")

    # Clasifica cada recurso utilizando los umbrales existentes.
    nivel_cpu = obtener_nivel_alerta(cpu, UMBRAL_CPU)
    nivel_ram = obtener_nivel_alerta(ram, UMBRAL_RAM)
    nivel_disco = obtener_nivel_alerta(disco, UMBRAL_DISCO)

    # Si algún recurso alcanza un nivel crítico,
    # el servidor se clasifica como Problema.
    if "Problema" in (nivel_cpu, nivel_ram, nivel_disco):
        return "Problema"

    # La pérdida de Internet también representa un problema.
    if internet is False:
        return "Problema"

    # Si algún recurso supera su umbral de advertencia,
    # pero ninguno está en nivel crítico, se clasifica como Advertencia.
    if "Advertencia" in (nivel_cpu, nivel_ram, nivel_disco):
        return "Advertencia"

    # Si no existe ninguna condición anormal, está Activo.
    return "Activo"


# Consulta todas las mediciones registradas.
@router.get("/")
def obtener_metricas(db: Session = Depends(get_db)):

    # Recupera las métricas almacenadas en PostgreSQL.
        # Recupera todas las métricas ordenadas desde PostgreSQL.
    # Primero agrupa por servidor y después ordena por fecha e ID,
    # mostrando primero las mediciones más recientes de cada servidor.
    metricas = (
        db.query(MetricaServidor)
        .order_by(
            MetricaServidor.servidor_id.asc(),
            MetricaServidor.fecha_hora.desc(),
            MetricaServidor.id.desc()
        )
        .all()
    )

    # Convierte cada medición en un objeto que FastAPI devuelve como JSON.
    return [
        {
            "id": metrica.id,
            "servidor_id": metrica.servidor_id,
            "fecha_hora": metrica.fecha_hora,
            "cpu_uso_porcentaje": metrica.cpu_uso_porcentaje,
            "ram_uso_porcentaje": metrica.ram_uso_porcentaje,
            "ram_usada_mb": metrica.ram_usada_mb,
            "disco_uso_porcentaje": metrica.disco_uso_porcentaje,
            "disco_libre_gb": metrica.disco_libre_gb,
            "internet_activo": metrica.internet_activo,
            "latencia_ms": metrica.latencia_ms,
        }
        for metrica in metricas
    ]


# Registra una medición nueva y revisa si debe generar alertas.
@router.post("/")
async def crear_metrica(
    datos: MetricaServidorCreate,
    db: Session = Depends(get_db),
):

    # Aquí guardaremos las alertas creadas por esta medición.
    alertas_nuevas = []

    try:
        # Busca el servidor al que pertenece la medición.
        servidor = (
            db.query(Servidor)
            .filter(Servidor.id == datos.servidor_id)
            .first()
        )

        # Si no existe, no se puede asociar la medición.
        if servidor is None:
            raise HTTPException(
                status_code=404,
                detail="No se encontró el servidor asociado a la medición.",
            )

        # Busca la medición anterior del mismo servidor.
        # Es importante hacerlo antes de insertar la nueva medición.
        metrica_anterior = (
            db.query(MetricaServidor)
            .filter(
                MetricaServidor.servidor_id == datos.servidor_id
            )
            .order_by(
                MetricaServidor.fecha_hora.desc(),
                MetricaServidor.id.desc(),
            )
            .first()
        )

        # Si existe una medición anterior, prepara sus valores
        # para compararlos con los actuales.
        metricas_anteriores = None

        if metrica_anterior is not None:
            metricas_anteriores = {
                "cpu_uso_porcentaje": (
                    metrica_anterior.cpu_uso_porcentaje
                ),
                "ram_uso_porcentaje": (
                    metrica_anterior.ram_uso_porcentaje
                ),
                "disco_uso_porcentaje": (
                    metrica_anterior.disco_uso_porcentaje
                ),
                "internet_activo": (
                    metrica_anterior.internet_activo
                ),
            }

        # Construye el nuevo registro con los datos recibidos.
        nueva_metrica = MetricaServidor(
            servidor_id=datos.servidor_id,
            cpu_uso_porcentaje=datos.cpu_uso_porcentaje,
            ram_uso_porcentaje=datos.ram_uso_porcentaje,
            ram_usada_mb=datos.ram_usada_mb,
            disco_uso_porcentaje=datos.disco_uso_porcentaje,
            disco_libre_gb=datos.disco_libre_gb,
            internet_activo=datos.internet_activo,
            latencia_ms=datos.latencia_ms,
        )

        # Añade la medición a la transacción actual.
        db.add(nueva_metrica)

        # Actualiza la fecha y hora de la última comunicación.
        servidor.ultima_conexion = datetime.now()

        # Clasifica el estado del servidor con las métricas recibidas.
        servidor.estado_actual = determinar_estado_servidor({
            "cpu_uso_porcentaje": datos.cpu_uso_porcentaje,
            "ram_uso_porcentaje": datos.ram_uso_porcentaje,
            "disco_uso_porcentaje": datos.disco_uso_porcentaje,
            "internet_activo": datos.internet_activo,
        })

        # Prepara los valores actuales para revisar los umbrales.
        metricas_actuales = {
            "cpu_uso_porcentaje": datos.cpu_uso_porcentaje,
            "ram_uso_porcentaje": datos.ram_uso_porcentaje,
            "ram_usada_mb": datos.ram_usada_mb,
            "disco_uso_porcentaje": datos.disco_uso_porcentaje,
            "disco_libre_gb": datos.disco_libre_gb,
            "internet_activo": datos.internet_activo,
            "latencia_ms": datos.latencia_ms,
        }

        # Revisa los umbrales y obtiene las alertas que se generaron.
        alertas_nuevas = revisar_metricas_y_generar_alertas(
            db=db,
            servidor_id=datos.servidor_id,
            metricas=metricas_actuales,
            metricas_anteriores=metricas_anteriores,
        )

        # Guarda la medición, el estado del servidor y sus alertas
        # dentro de una sola transacción.
        db.commit()

        # Recupera los valores generados por PostgreSQL.
        db.refresh(nueva_metrica)
        db.refresh(servidor)

        # ---------------------------------------------------------
        # ENVÍO DE ACTUALIZACIONES MEDIANTE WEBSOCKET
        # ---------------------------------------------------------

        try:
            # Notifica al dashboard que existen métricas nuevas.
            await manager.broadcast({
                "tipo": "metricas_actualizadas",

                # Información actualizada del servidor.
                "servidor": {
                    "id": servidor.id,
                    "nombre_host": servidor.nombre_host,
                    "estado_actual": servidor.estado_actual,
                    "ultima_conexion": (
                        servidor.ultima_conexion.isoformat()
                        if servidor.ultima_conexion else None
                    ),
                },

                # Datos de la medición recién registrada.
                "metrica": {
                    "id": nueva_metrica.id,
                    "servidor_id": nueva_metrica.servidor_id,
                    "fecha_hora": (
                        nueva_metrica.fecha_hora.isoformat()
                        if nueva_metrica.fecha_hora else None
                    ),
                    "cpu_uso_porcentaje": (
                        float(nueva_metrica.cpu_uso_porcentaje)
                        if nueva_metrica.cpu_uso_porcentaje is not None
                        else None
                    ),
                    "ram_uso_porcentaje": (
                        float(nueva_metrica.ram_uso_porcentaje)
                        if nueva_metrica.ram_uso_porcentaje is not None
                        else None
                    ),
                    "ram_usada_mb": (
                        float(nueva_metrica.ram_usada_mb)
                        if nueva_metrica.ram_usada_mb is not None
                        else None
                    ),
                    "disco_uso_porcentaje": (
                        float(nueva_metrica.disco_uso_porcentaje)
                        if nueva_metrica.disco_uso_porcentaje is not None
                        else None
                    ),
                    "disco_libre_gb": (
                        float(nueva_metrica.disco_libre_gb)
                        if nueva_metrica.disco_libre_gb is not None
                        else None
                    ),
                    "internet_activo": nueva_metrica.internet_activo,
                    "latencia_ms": nueva_metrica.latencia_ms,
                },
            })

        except Exception:
            # Un error de WebSocket no debe afectar el registro de métricas.
            logger.exception(
                "No se pudo enviar la actualización WebSocket "
                "del servidor %s.",
                servidor.id,
            )

    except HTTPException:
        # Conserva los errores HTTP, como el servidor inexistente.
        db.rollback()
        raise

    except IntegrityError:
        # Revierte los cambios si se incumple una restricción.
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=(
                "No se pudo registrar la métrica. "
                "Verifica que el servidor exista y que los datos sean válidos."
            ),
        )

    except Exception as error:
        # Revierte la transacción si ocurre otro error.
        db.rollback()

        # Registra el detalle para facilitar la revisión.
        logger.exception(
            "Error al registrar la métrica o sus alertas: %s",
            error,
        )

        raise HTTPException(
            status_code=500,
            detail="Ocurrió un error al registrar la métrica y sus alertas.",
        )

    # ---------------------------------------------------------

    # ---------------------------------------------------------
    # ENVÍO CENTRALIZADO DE ALERTAS POR CORREO
    # ---------------------------------------------------------

    # Solo inicia el procesamiento cuando la medición generó alertas.
    if alertas_nuevas:

        try:
            # Ejecuta el servicio centralizado en un hilo independiente.
            # Este servicio busca todas las alertas de monitoreo pendientes
            # y las agrupa por servidor antes de enviar los correos.
            resultado = await asyncio.to_thread(
                procesar_alertas_pendientes
            )

            # Registra el resultado del procesamiento.
            logger.info(
                "Procesamiento de correos finalizado. "
                "Enviados: %s. Pendientes: %s.",
                resultado["correos_enviados"],
                resultado["correos_pendientes"],
            )

            # Informa si otro proceso ya estaba enviando correos.
            if resultado.get("en_proceso"):
                logger.info(
                    "El envío de correos ya estaba en ejecución. "
                    "Las alertas nuevas se procesarán posteriormente."
                )

        except Exception:
            # Un error de correo no debe afectar la medición guardada.
            logger.exception(
                "Error al procesar las alertas pendientes del servidor %s.",
                datos.servidor_id,
            )


    # Devuelve la medición guardada correctamente.
    return {
        "id": nueva_metrica.id,
        "servidor_id": nueva_metrica.servidor_id,
        "fecha_hora": nueva_metrica.fecha_hora,
        "cpu_uso_porcentaje": nueva_metrica.cpu_uso_porcentaje,
        "ram_uso_porcentaje": nueva_metrica.ram_uso_porcentaje,
        "ram_usada_mb": nueva_metrica.ram_usada_mb,
        "disco_uso_porcentaje": nueva_metrica.disco_uso_porcentaje,
        "disco_libre_gb": nueva_metrica.disco_libre_gb,
        "internet_activo": nueva_metrica.internet_activo,
        "latencia_ms": nueva_metrica.latencia_ms,
    }

# ---------------------------------------------------------
# ENDPOINT: REGISTRAR VARIAS MÉTRICAS EN UN SOLO LOTE
# ---------------------------------------------------------

@router.post("/lote")
async def crear_metricas_lote(
    datos: MetricaServidorLoteCreate,
    db: Session = Depends(get_db),
):
    """
    Recibe varias mediciones de un mismo servidor.

    Registra las mediciones dentro de una transacción,
    actualiza el estado del servidor y genera las alertas
    correspondientes.
    """

    alertas_nuevas = []

    try:
        # 1. Comprobar que el servidor exista.
        servidor = (
            db.query(Servidor)
            .filter(Servidor.id == datos.servidor_id)
            .first()
        )

        if servidor is None:
            raise HTTPException(
                status_code=404,
                detail="No se encontró el servidor asociado al lote.",
            )

        # 2. Recuperar la última medición registrada.
        metrica_anterior = (
            db.query(MetricaServidor)
            .filter(
                MetricaServidor.servidor_id == datos.servidor_id
            )
            .order_by(
                MetricaServidor.fecha_hora.desc(),
                MetricaServidor.id.desc(),
            )
            .first()
        )

        # Preparar los valores anteriores para comparar alertas.
        metricas_anteriores = None

        if metrica_anterior is not None:
            metricas_anteriores = {
                "cpu_uso_porcentaje": metrica_anterior.cpu_uso_porcentaje,
                "ram_uso_porcentaje": metrica_anterior.ram_uso_porcentaje,
                "disco_uso_porcentaje": metrica_anterior.disco_uso_porcentaje,
                "internet_activo": metrica_anterior.internet_activo,
            }

        # 3. Construir los registros del lote.
        nuevas_metricas = []

        for medicion in datos.metricas:
            nueva_metrica = MetricaServidor(
                servidor_id=datos.servidor_id,
                cpu_uso_porcentaje=medicion.cpu_uso_porcentaje,
                ram_uso_porcentaje=medicion.ram_uso_porcentaje,
                ram_usada_mb=medicion.ram_usada_mb,
                disco_uso_porcentaje=medicion.disco_uso_porcentaje,
                disco_libre_gb=medicion.disco_libre_gb,
                internet_activo=medicion.internet_activo,
                latencia_ms=medicion.latencia_ms,
            )

            nuevas_metricas.append(nueva_metrica)

        # Agregar todas las mediciones a la sesión.
        # SQLAlchemy podrá preparar los registros conjuntamente.
        db.add_all(nuevas_metricas)

        # 4. Revisar las alertas respetando el orden de las mediciones.
        for medicion in datos.metricas:

            metricas_actuales = {
                "cpu_uso_porcentaje": medicion.cpu_uso_porcentaje,
                "ram_uso_porcentaje": medicion.ram_uso_porcentaje,
                "ram_usada_mb": medicion.ram_usada_mb,
                "disco_uso_porcentaje": medicion.disco_uso_porcentaje,
                "disco_libre_gb": medicion.disco_libre_gb,
                "internet_activo": medicion.internet_activo,
                "latencia_ms": medicion.latencia_ms,
            }

            # Comparar cada medición con la anterior.
            alertas_generadas = revisar_metricas_y_generar_alertas(
                db=db,
                servidor_id=datos.servidor_id,
                metricas=metricas_actuales,
                metricas_anteriores=metricas_anteriores,
            )

            alertas_nuevas.extend(alertas_generadas)

            # La medición actual será la referencia de la siguiente.
            metricas_anteriores = metricas_actuales

        # 5. Actualizar el estado del servidor con la última medición.
        ultima_medicion = datos.metricas[-1]

        servidor.estado_actual = determinar_estado_servidor({
            "cpu_uso_porcentaje": ultima_medicion.cpu_uso_porcentaje,
            "ram_uso_porcentaje": ultima_medicion.ram_uso_porcentaje,
            "disco_uso_porcentaje": ultima_medicion.disco_uso_porcentaje,
            "internet_activo": ultima_medicion.internet_activo,
        })

        servidor.ultima_conexion = datetime.now()

        # 6. Guardar todas las mediciones y alertas.
        # Si ocurre un error, se revertirá la transacción completa.
        db.commit()

        # Recuperar los valores generados por PostgreSQL.
        for metrica in nuevas_metricas:
            db.refresh(metrica)

        db.refresh(servidor)

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=(
                "No se pudo registrar el lote. "
                "Verifica que el servidor exista y que los datos sean válidos."
            ),
        )

    except Exception as error:
        db.rollback()

        logger.exception(
            "Error al registrar el lote de métricas del servidor %s: %s",
            datos.servidor_id,
            error,
        )

        raise HTTPException(
            status_code=500,
            detail="Ocurrió un error al registrar el lote de métricas.",
        )

    # 7. Notificar al dashboard mediante WebSocket.
    # Los errores de comunicación no deben afectar los registros guardados.
    for metrica in nuevas_metricas:
        try:
            await manager.broadcast({
                "tipo": "metricas_actualizadas",

                "servidor": {
                    "id": servidor.id,
                    "nombre_host": servidor.nombre_host,
                    "estado_actual": servidor.estado_actual,
                    "ultima_conexion": (
                        servidor.ultima_conexion.isoformat()
                        if servidor.ultima_conexion else None
                    ),
                },

                "metrica": {
                    "id": metrica.id,
                    "servidor_id": metrica.servidor_id,
                    "fecha_hora": (
                        metrica.fecha_hora.isoformat()
                        if metrica.fecha_hora else None
                    ),
                    "cpu_uso_porcentaje": (
                        float(metrica.cpu_uso_porcentaje)
                        if metrica.cpu_uso_porcentaje is not None else None
                    ),
                    "ram_uso_porcentaje": (
                        float(metrica.ram_uso_porcentaje)
                        if metrica.ram_uso_porcentaje is not None else None
                    ),
                    "ram_usada_mb": (
                        float(metrica.ram_usada_mb)
                        if metrica.ram_usada_mb is not None else None
                    ),
                    "disco_uso_porcentaje": (
                        float(metrica.disco_uso_porcentaje)
                        if metrica.disco_uso_porcentaje is not None else None
                    ),
                    "disco_libre_gb": (
                        float(metrica.disco_libre_gb)
                        if metrica.disco_libre_gb is not None else None
                    ),
                    "internet_activo": metrica.internet_activo,
                    "latencia_ms": metrica.latencia_ms,
                },
            })

        except Exception:
            logger.exception(
                "No se pudo notificar por WebSocket la métrica %s.",
                metrica.id,
            )

    # 8. Procesar las alertas por correo sin bloquear el registro.
    if alertas_nuevas:
        try:
            resultado = await asyncio.to_thread(
                procesar_alertas_pendientes
            )

            logger.info(
                "Procesamiento de alertas del lote finalizado. "
                "Enviados: %s. Pendientes: %s.",
                resultado["correos_enviados"],
                resultado["correos_pendientes"],
            )

        except Exception:
            logger.exception(
                "Error al procesar las alertas del lote del servidor %s.",
                datos.servidor_id,
            )

    # 9. Devolver el resultado del registro.
    return {
        "mensaje": "Lote de métricas registrado correctamente.",
        "servidor_id": servidor.id,
        "cantidad_registrada": len(nuevas_metricas),
        "metricas": [
            {
                "id": metrica.id,
                "servidor_id": metrica.servidor_id,
                "fecha_hora": metrica.fecha_hora,
                "cpu_uso_porcentaje": metrica.cpu_uso_porcentaje,
                "ram_uso_porcentaje": metrica.ram_uso_porcentaje,
                "ram_usada_mb": metrica.ram_usada_mb,
                "disco_uso_porcentaje": metrica.disco_uso_porcentaje,
                "disco_libre_gb": metrica.disco_libre_gb,
                "internet_activo": metrica.internet_activo,
                "latencia_ms": metrica.latencia_ms,
            }
            for metrica in nuevas_metricas
        ],
    }

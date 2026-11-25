# ============================================================
# PROGRAMADOR DE RESPALDOS AUTOMÁTICOS
# ============================================================

# Permite ejecutar tareas sin bloquear el ciclo de eventos de FastAPI.
import asyncio

# Permite registrar eventos y errores.
import logging

# Permite leer variables del archivo .env.
import os

# Permite trabajar con fechas y tiempos.
from datetime import datetime, timedelta

# Permite trabajar con rutas de archivos y carpetas.
from pathlib import Path

# Permite cargar las variables de configuración.
from dotenv import load_dotenv

# Permite identificar errores de integridad en PostgreSQL.
from sqlalchemy.exc import IntegrityError

# Sesiones de conexión a PostgreSQL.
from app.database.session import SessionLocal

# Modelos utilizados por el programador.
from app.models.respaldo import Respaldo
from app.models.ciclo_respaldo import CicloRespaldo

# Servicio de respaldos y bloqueo compartido.
from app.services.respaldos_automaticos import (
    ejecutar_respaldo_postgres,
    bloqueo_respaldo,
    RespaldoEnEjecucion
)

# Servicio encargado de generar y registrar el ZIP de la aplicación.
from app.services.respaldos_archivos import registrar_respaldo_archivos


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

# Obtenemos la carpeta principal del proyecto.
RUTA_PROYECTO = Path(__file__).resolve().parents[3]

# Cargamos las variables del archivo .env.
RUTA_ENV = RUTA_PROYECTO / ".env"
load_dotenv(dotenv_path=RUTA_ENV, override=True)

# Hora programada para realizar los respaldos.
HORA_RESPALDO = 23
MINUTO_RESPALDO = 0

# Máximo de intentos permitidos por ciclo.
MAX_INTENTOS = 3

# Tiempo de espera entre intentos fallidos: 30 minutos.
INTERVALO_REINTENTO = 30 * 60

# Tiempo de espera cuando ocurre un error del programador.
INTERVALO_ERROR_PROGRAMADOR = 30 * 60

# Tipo de respaldo registrado en la tabla respaldos.
TIPO_RESPALDO_AUTOMATICO = "Automatico"

# Estados que puede tener un ciclo de respaldo.
ESTADO_PENDIENTE = "Pendiente"
ESTADO_EN_PROCESO = "En_proceso"
ESTADO_EXITOSO = "Exitoso"
ESTADO_AGOTADO = "Agotado"

# Logger de Uvicorn.
logger = logging.getLogger("uvicorn.error")


# ============================================================
# OBTENER IDENTIFICADORES DESDE EL ARCHIVO .ENV
# ============================================================

def obtener_identificadores_respaldo():
    """
    Obtiene los identificadores del equipo y servidor
    desde el archivo .env.

    BACKUP_EQUIPO_ID es obligatorio.
    BACKUP_SERVIDOR_ID es opcional.
    """

    equipo_id_texto = os.getenv("BACKUP_EQUIPO_ID")
    servidor_id_texto = os.getenv("BACKUP_SERVIDOR_ID")

    if not equipo_id_texto:
        raise ValueError(
            "Falta configurar BACKUP_EQUIPO_ID en el archivo .env."
        )

    try:
        equipo_id = int(equipo_id_texto)

        servidor_id = (
            int(servidor_id_texto)
            if servidor_id_texto
            else None
        )

    except ValueError:
        raise ValueError(
            "Los identificadores de respaldo deben ser números enteros."
        )

    if equipo_id <= 0:
        raise ValueError(
            "BACKUP_EQUIPO_ID debe ser un número positivo."
        )

    if servidor_id is not None and servidor_id <= 0:
        raise ValueError(
            "BACKUP_SERVIDOR_ID debe ser un número positivo."
        )

    return equipo_id, servidor_id


# ============================================================
# CALCULAR EL PERIODO DEL CICLO
# ============================================================

def obtener_periodo_ciclo(ahora: datetime):
    """
    Cada ciclo comienza a las 23:00 y termina a las 23:00
    del día siguiente.

    La fecha del ciclo corresponde al día en que comienza.
    """

    hora_programada = ahora.replace(
        hour=HORA_RESPALDO,
        minute=MINUTO_RESPALDO,
        second=0,
        microsecond=0
    )

    # Si todavía no son las 23:00, el ciclo actual
    # comenzó a las 23:00 del día anterior.
    if ahora < hora_programada:
        inicio_ciclo = hora_programada - timedelta(days=1)

    else:
        inicio_ciclo = hora_programada

    fin_ciclo = inicio_ciclo + timedelta(days=1)

    return inicio_ciclo, fin_ciclo


# ============================================================
# CONSULTAR UN CICLO EXISTENTE
# ============================================================

def consultar_ciclo_existente(db, fecha_ciclo):
    """
    Busca un ciclo por su fecha.

    Esta función no crea registros nuevos.
    """

    return (
        db.query(CicloRespaldo)
        .filter(
            CicloRespaldo.fecha_ciclo == fecha_ciclo
        )
        .first()
    )


# ============================================================
# OBTENER O CREAR EL CICLO
# ============================================================

def obtener_o_crear_ciclo(db, inicio_ciclo):
    """
    Busca el ciclo correspondiente a la fecha indicada.

    Si todavía no existe, crea un registro nuevo.
    """

    fecha_ciclo = inicio_ciclo.date()

    ciclo = consultar_ciclo_existente(
        db,
        fecha_ciclo
    )

    if ciclo:
        return ciclo

    # Creamos el ciclo sin registrar todavía ningún intento.
    nuevo_ciclo = CicloRespaldo(
        fecha_ciclo=fecha_ciclo,
        intentos_realizados=0,
        estado=ESTADO_PENDIENTE,
        proxima_ejecucion=inicio_ciclo
    )

    try:
        db.add(nuevo_ciclo)
        db.commit()
        db.refresh(nuevo_ciclo)

        logger.info(
            "Nuevo ciclo de respaldo creado para %s.",
            fecha_ciclo
        )

        return nuevo_ciclo

    except IntegrityError:

        # Si el registro ya fue creado por otro proceso,
        # revertimos la transacción y consultamos el existente.
        db.rollback()

        return consultar_ciclo_existente(
            db,
            fecha_ciclo
        )


# ============================================================
# CONSULTAR RESPALDOS REGISTRADOS DURANTE UN CICLO
# ============================================================

def consultar_respaldos_del_ciclo(db, ciclo):
    """
    Recupera los respaldos de PostgreSQL y de archivos
    registrados durante el periodo correspondiente al ciclo.
    """

    inicio_ciclo = datetime.combine(
        ciclo.fecha_ciclo,
        datetime.min.time()
    ).replace(
        hour=HORA_RESPALDO,
        minute=MINUTO_RESPALDO
    )

    fin_ciclo = inicio_ciclo + timedelta(days=1)

    return (
        db.query(Respaldo)
        .filter(
            Respaldo.tipo_respaldo.in_([
                TIPO_RESPALDO_AUTOMATICO,
                "Automatico archivos"
            ]),
            Respaldo.fecha_hora >= inicio_ciclo,
            Respaldo.fecha_hora < fin_ciclo
        )
        .order_by(Respaldo.fecha_hora.desc())
        .all()
    )


# ============================================================
# RECUPERAR EL CICLO SI EL BACKEND SE REINICIA
# ============================================================

def recuperar_ciclo_interrumpido(db, ciclo):
    """
    Recupera un intento que quedó En_proceso después de un reinicio.

    El ciclo solamente se considera exitoso si encuentra:
    - Un respaldo PostgreSQL exitoso.
    - Un respaldo ZIP de archivos exitoso.

    Si falta uno de los dos registros o alguno falló, programa
    un nuevo intento sin incrementar nuevamente el contador.
    """

    if ciclo.estado != ESTADO_EN_PROCESO:
        return

    logger.warning(
        "Se detectó un ciclo interrumpido: %s.",
        ciclo.fecha_ciclo
    )

    respaldos = consultar_respaldos_del_ciclo(db, ciclo)

    # Filtramos únicamente los registros generados desde el inicio
    # del último intento. Así no confundimos respaldos anteriores.
    respaldos_intento = [
        registro
        for registro in respaldos
        if ciclo.fecha_inicio
        and registro.fecha_hora >= ciclo.fecha_inicio
    ]

    respaldo_postgres = next(
        (
            registro for registro in respaldos_intento
            if registro.tipo_respaldo == TIPO_RESPALDO_AUTOMATICO
        ),
        None
    )

    respaldo_archivos = next(
        (
            registro for registro in respaldos_intento
            if registro.tipo_respaldo == "Automatico archivos"
        ),
        None
    )

    postgres_exitoso = (
        respaldo_postgres is not None
        and respaldo_postgres.resultado == "Exitoso"
    )

    archivos_exitoso = (
        respaldo_archivos is not None
        and respaldo_archivos.resultado == "Exitoso"
    )

    # Guardamos el ID del respaldo PostgreSQL en el campo existente.
    ciclo.respaldo_id = (
        respaldo_postgres.id
        if respaldo_postgres is not None
        else None
    )

    if postgres_exitoso and archivos_exitoso:
        ciclo.estado = ESTADO_EXITOSO
        ciclo.fecha_fin = max(
            respaldo_postgres.fecha_hora,
            respaldo_archivos.fecha_hora
        )
        ciclo.proxima_ejecucion = None
        ciclo.ultimo_error = None

        logger.info(
            "Se recuperó el ciclo %s: ambos respaldos fueron exitosos.",
            ciclo.fecha_ciclo
        )

    else:
        errores = []

        if respaldo_postgres is None:
            errores.append("No se encontró el registro del respaldo PostgreSQL.")
        elif respaldo_postgres.resultado != "Exitoso":
            errores.append(
                respaldo_postgres.detalles_error
                or "El respaldo PostgreSQL terminó con errores."
            )

        if respaldo_archivos is None:
            errores.append("No se encontró el registro del ZIP de archivos.")
        elif respaldo_archivos.resultado != "Exitoso":
            errores.append(
                respaldo_archivos.detalles_error
                or "El respaldo de archivos terminó con errores."
            )

        ciclo.ultimo_error = " | ".join(errores)
        ciclo.fecha_fin = datetime.now()

        if ciclo.intentos_realizados >= MAX_INTENTOS:
            ciclo.estado = ESTADO_AGOTADO
            ciclo.proxima_ejecucion = None
        else:
            ciclo.estado = ESTADO_PENDIENTE
            ciclo.proxima_ejecucion = (
                datetime.now()
                + timedelta(seconds=INTERVALO_REINTENTO)
            )

    ciclo.actualizado_en = datetime.now()
    db.commit()

    logger.info(
        "Ciclo recuperado. Estado: %s | Intentos: %s.",
        ciclo.estado,
        ciclo.intentos_realizados
    )


# ============================================================
# REGISTRAR EL INICIO DE UN INTENTO
# ============================================================

def preparar_intento(db, ciclo):
    """
    Registra el inicio de un intento antes de ejecutar pg_dump.

    De esta manera, si el proceso se interrumpe, el intento
    no desaparece del conteo.

    Esta función se ejecuta únicamente después de obtener
    el bloqueo compartido.
    """

    if ciclo.intentos_realizados >= MAX_INTENTOS:

        ciclo.estado = ESTADO_AGOTADO
        ciclo.proxima_ejecucion = None
        ciclo.fecha_fin = datetime.now()

        db.commit()

        return False

    # Incrementamos el contador antes de comenzar el respaldo.
    ciclo.intentos_realizados += 1

    # Actualizamos el estado del ciclo.
    ciclo.estado = ESTADO_EN_PROCESO

    # Guardamos la hora de inicio del intento.
    ciclo.fecha_inicio = datetime.now()

    # Limpiamos los datos del intento anterior.
    ciclo.fecha_fin = None
    ciclo.proxima_ejecucion = None
    ciclo.ultimo_error = None
    ciclo.respaldo_id = None

    # Confirmamos los cambios antes de ejecutar pg_dump.
    db.commit()

    logger.info(
        "Iniciando intento %s de %s para el ciclo %s.",
        ciclo.intentos_realizados,
        MAX_INTENTOS,
        ciclo.fecha_ciclo
    )

    return True


# ============================================================
# EJECUTAR UN RESPALDO PROGRAMADO
# ============================================================

def ejecutar_respaldo_programado(
    fecha_ciclo,
    equipo_id,
    servidor_id
):
    """
    Ejecuta PostgreSQL y el ZIP de archivos dentro del mismo intento.

    El bloqueo se obtiene una sola vez y protege ambos respaldos.
    El contador del ciclo aumenta una sola vez por operación completa.
    """

    with bloqueo_respaldo():

        db = SessionLocal()
        intento_iniciado = False

        try:
            logger.info(
                "Ejecutando respaldo completo. Equipo: %s | Servidor: %s.",
                equipo_id,
                servidor_id
            )

            ciclo = consultar_ciclo_existente(db, fecha_ciclo)

            if not ciclo:
                raise RuntimeError("No se encontró el ciclo de respaldo.")

            # Si quedó un intento interrumpido, lo recuperamos
            # antes de iniciar uno nuevo.
            if ciclo.estado == ESTADO_EN_PROCESO:
                recuperar_ciclo_interrumpido(db, ciclo)
                db.refresh(ciclo)

            if ciclo.estado in (ESTADO_EXITOSO, ESTADO_AGOTADO):
                return None

            if (
                ciclo.proxima_ejecucion is not None
                and ciclo.proxima_ejecucion > datetime.now()
            ):
                logger.info(
                    "El ciclo tiene un reintento programado para %s.",
                    ciclo.proxima_ejecucion
                )
                return None

            if not preparar_intento(db, ciclo):
                return None

            intento_iniciado = True
            numero_intento = ciclo.intentos_realizados

            logger.info(
                "Iniciando intento %s de %s para el ciclo %s.",
                numero_intento,
                MAX_INTENTOS,
                fecha_ciclo
            )

            respaldo_postgres = None
            respaldo_archivos = None
            error_ejecucion = None

            # Primer respaldo: base de datos PostgreSQL.
            # El bloqueo ya está adquirido, por eso se indica
            # bloqueo_adquirido=True para evitar adquirirlo otra vez.
            respaldo_postgres = ejecutar_respaldo_postgres(
                db=db,
                equipo_id=equipo_id,
                servidor_id=servidor_id,
                tipo_respaldo=TIPO_RESPALDO_AUTOMATICO,
                bloqueo_adquirido=True
            )

            logger.info(
                "Respaldo PostgreSQL: ID %s | Resultado: %s.",
                respaldo_postgres.id,
                respaldo_postgres.resultado
            )

            # Segundo respaldo: archivos críticos de la aplicación.
            # Se ejecuta aunque PostgreSQL haya devuelto Fallido,
            # para conservar ambos resultados independientes.
            respaldo_archivos = registrar_respaldo_archivos(
                db=db,
                equipo_id=equipo_id,
                servidor_id=servidor_id
            )

            # Diferenciamos el ZIP automático de los ZIP manuales.
            # Así la recuperación de ciclos no puede confundirlos.
            respaldo_archivos.tipo_respaldo = "Automatico archivos"
            db.commit()
            db.refresh(respaldo_archivos)

            logger.info(
                "Respaldo de archivos: ID %s | Resultado: %s.",
                respaldo_archivos.id,
                respaldo_archivos.resultado
            )

            # El ciclo se marca exitoso únicamente si ambos registros
            # tienen resultado Exitoso.
            actualizar_resultado_ciclo(
                fecha_ciclo=fecha_ciclo,
                respaldo_postgres=respaldo_postgres,
                respaldo_archivos=respaldo_archivos
            )

            return {
                "respaldo_postgres": respaldo_postgres,
                "respaldo_archivos": respaldo_archivos
            }

        except Exception as error:
            if intento_iniciado:
                try:
                    actualizar_resultado_ciclo(
                        fecha_ciclo=fecha_ciclo,
                        error=str(error)
                    )
                except Exception:
                    logger.exception(
                        "No fue posible actualizar el ciclo después del error."
                    )

            logger.exception(
                "No fue posible completar el respaldo automático."
            )
            raise

        finally:
            db.close()


# ============================================================
# ACTUALIZAR EL RESULTADO DEL CICLO
# ============================================================

def actualizar_resultado_ciclo(
    fecha_ciclo,
    respaldo_postgres=None,
    respaldo_archivos=None,
    error=None
):
    """
    Actualiza el ciclo después de un intento completo.

    El ciclo solo termina como Exitoso cuando PostgreSQL y
    el ZIP de archivos se generaron correctamente.
    """

    db = SessionLocal()

    try:
        ciclo = consultar_ciclo_existente(db, fecha_ciclo)

        if not ciclo:
            raise RuntimeError(
                "No se encontró el ciclo para actualizar su resultado."
            )

        ciclo.fecha_fin = datetime.now()
        ciclo.actualizado_en = datetime.now()

        if respaldo_postgres is not None:
            ciclo.respaldo_id = respaldo_postgres.id

        postgres_exitoso = (
            respaldo_postgres is not None
            and respaldo_postgres.resultado == "Exitoso"
        )

        archivos_exitoso = (
            respaldo_archivos is not None
            and respaldo_archivos.resultado == "Exitoso"
        )

        if postgres_exitoso and archivos_exitoso:
            ciclo.estado = ESTADO_EXITOSO
            ciclo.proxima_ejecucion = None
            ciclo.ultimo_error = None

            logger.info(
                "El ciclo %s finalizó correctamente: ambos respaldos exitosos.",
                fecha_ciclo
            )

        else:
            detalles = []

            if error:
                detalles.append(str(error))

            if respaldo_postgres is None:
                detalles.append("No se pudo generar o registrar el respaldo PostgreSQL.")
            elif respaldo_postgres.resultado != "Exitoso":
                detalles.append(
                    respaldo_postgres.detalles_error
                    or "El respaldo PostgreSQL terminó con errores."
                )

            if respaldo_archivos is None:
                detalles.append("No se pudo generar o registrar el ZIP de archivos.")
            elif respaldo_archivos.resultado != "Exitoso":
                detalles.append(
                    respaldo_archivos.detalles_error
                    or "El respaldo de archivos terminó con errores."
                )

            ciclo.ultimo_error = " | ".join(detalles) or (
                "El respaldo completo no pudo finalizar."
            )

            if ciclo.intentos_realizados >= MAX_INTENTOS:
                ciclo.estado = ESTADO_AGOTADO
                ciclo.proxima_ejecucion = None

                logger.error(
                    "Se agotaron los %s intentos del ciclo %s.",
                    MAX_INTENTOS,
                    fecha_ciclo
                )
            else:
                ciclo.estado = ESTADO_PENDIENTE
                ciclo.proxima_ejecucion = (
                    datetime.now()
                    + timedelta(seconds=INTERVALO_REINTENTO)
                )

                logger.warning(
                    "El respaldo completo falló. Próximo intento: %s.",
                    ciclo.proxima_ejecucion
                )

        db.commit()

    except Exception:
        db.rollback()
        logger.exception(
            "No fue posible actualizar el estado del ciclo."
        )
        raise

    finally:
        db.close()


# ============================================================
# CALCULAR SEGUNDOS DE ESPERA
# ============================================================

def calcular_segundos_espera(fecha_objetivo):
    """
    Calcula cuántos segundos faltan para una fecha y hora.
    """

    diferencia = (
        fecha_objetivo - datetime.now()
    ).total_seconds()

    return max(0, diferencia)


# ============================================================
# PROGRAMADOR PRINCIPAL
# ============================================================

async def ejecutar_programador_respaldos():
    """
    Mantiene activo el programador de respaldos.

    Funcionamiento:

    1. Programa el respaldo diario a las 23:00.
    2. Permite un máximo de tres intentos por ciclo.
    3. Espera 30 minutos entre intentos fallidos.
    4. Conserva los intentos en PostgreSQL.
    5. Recupera ciclos interrumpidos al reiniciar FastAPI.
    6. No repite ciclos que ya finalizaron correctamente.
    7. Comparte el bloqueo con los respaldos manuales.
    """

    logger.info(
        "Programador iniciado. "
        "Horario: 23:00 | Máximo de intentos: 3."
    )

    while True:

        try:

            # ------------------------------------------------
            # 1. OBTENER LA FECHA Y HORA ACTUALES
            # ------------------------------------------------

            ahora = datetime.now()

            # Calculamos la hora programada del día actual.
            hora_programada_hoy = ahora.replace(
                hour=HORA_RESPALDO,
                minute=MINUTO_RESPALDO,
                second=0,
                microsecond=0
            )

            # ------------------------------------------------
            # 2. DETERMINAR EL CICLO CORRESPONDIENTE
            # ------------------------------------------------

            inicio_ciclo, fin_ciclo = obtener_periodo_ciclo(
                ahora
            )

            fecha_ciclo = inicio_ciclo.date()

            # ------------------------------------------------
            # 3. CONSULTAR O CREAR EL CICLO
            # ------------------------------------------------

            db = SessionLocal()

            try:

                ciclo = consultar_ciclo_existente(
                    db,
                    fecha_ciclo
                )

                # Si no existe un ciclo y todavía no llegan
                # las 23:00 del día actual, esperamos.
                #
                # Esto evita adelantar el primer respaldo
                # durante una instalación nueva.

                if ciclo is None and ahora < hora_programada_hoy:

                    segundos_espera = calcular_segundos_espera(
                        hora_programada_hoy
                    )

                    logger.info(
                        "No existe un ciclo pendiente. "
                        "El primer respaldo se realizará a las 23:00."
                    )

                    tiempo_espera = max(
                        segundos_espera,
                        1
                    )

                else:

                    tiempo_espera = None

                    # Si no existe el ciclo, pero ya llegó
                    # la hora programada, lo creamos.
                    if ciclo is None:

                        ciclo = obtener_o_crear_ciclo(
                            db,
                            inicio_ciclo
                        )

                    # Consultamos los valores actuales.
                    # No recuperamos aquí los ciclos En_proceso:
                    # esa operación requiere obtener primero
                    # el bloqueo compartido.
                    db.refresh(ciclo)

                    estado = ciclo.estado
                    intentos = ciclo.intentos_realizados
                    proxima_ejecucion = ciclo.proxima_ejecucion

            finally:
                db.close()

            # ------------------------------------------------
            # 4. ESPERAR SI TODAVÍA NO LLEGA LA HORA
            # ------------------------------------------------

            if tiempo_espera is not None:

                await asyncio.sleep(tiempo_espera)

                continue

            # ------------------------------------------------
            # 5. SI EL CICLO YA TERMINÓ
            # ------------------------------------------------

            if estado in (
                ESTADO_EXITOSO,
                ESTADO_AGOTADO
            ):

                segundos_espera = calcular_segundos_espera(
                    fin_ciclo
                )

                logger.info(
                    "El ciclo %s terminó con estado %s. "
                    "Se esperará al siguiente ciclo.",
                    fecha_ciclo,
                    estado
                )

                await asyncio.sleep(
                    max(segundos_espera, 1)
                )

                continue

            # ------------------------------------------------
            # 6. SI EXISTE UN REINTENTO PROGRAMADO
            # ------------------------------------------------

            if proxima_ejecucion is not None:

                segundos_espera = calcular_segundos_espera(
                    proxima_ejecucion
                )

                if segundos_espera > 0:

                    logger.info(
                        "Siguiente intento programado para %s.",
                        proxima_ejecucion
                    )

                    await asyncio.sleep(
                        segundos_espera
                    )

                    continue

            # ------------------------------------------------
            # 7. OBTENER LA CONFIGURACIÓN DEL RESPALDO
            # ------------------------------------------------

            equipo_id, servidor_id = (
                obtener_identificadores_respaldo()
            )

            # ------------------------------------------------
            # 8. EJECUTAR EL RESPALDO AUTOMÁTICO
            # ------------------------------------------------

            try:

                # El bloqueo, la sesión de PostgreSQL,
                # el registro del intento y el respaldo
                # se ejecutan dentro del mismo hilo.
                #
                # Así no compartimos conexiones entre hilos
                # y no incrementamos intentos antes del bloqueo.

                respaldo = await asyncio.to_thread(
                    ejecutar_respaldo_programado,
                    fecha_ciclo,
                    equipo_id,
                    servidor_id
                )

                if respaldo is not None:

                    logger.info(
                        "Proceso automático completo finalizado. "
                        "PostgreSQL: %s | Archivos: %s.",
                        respaldo["respaldo_postgres"].resultado,
                        respaldo["respaldo_archivos"].resultado
                    )

            except RespaldoEnEjecucion:

                # Otro respaldo manual o automático está activo.
                #
                # No se incrementó el contador de intentos.
                # Volveremos a comprobar el estado en 60 segundos.

                logger.info(
                    "Ya existe un respaldo en ejecución. "
                    "Se volverá a comprobar en 60 segundos."
                )

                await asyncio.sleep(60)

            except Exception:

                logger.exception(
                    "Ocurrió un error durante el respaldo "
                    "automático del ciclo %s.",
                    fecha_ciclo
                )

                await asyncio.sleep(10)

            # El ciclo vuelve al inicio del while.
            # Se consulta el estado actualizado y se decide
            # si corresponde esperar, reintentar o finalizar.

        except asyncio.CancelledError:

            logger.info(
                "Programador de respaldos detenido."
            )

            raise

        except Exception:

            logger.exception(
                "Error inesperado en el programador de respaldos."
            )

            await asyncio.sleep(
                INTERVALO_ERROR_PROGRAMADOR
            )
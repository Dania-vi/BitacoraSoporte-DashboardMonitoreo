
# ============================================================
# SERVICIO DE RESPALDOS AUTOMÁTICOS
# ============================================================

# Permite leer variables de configuración y manipular archivos.
import os
import shutil
import subprocess
import logging

# Permite registrar la fecha y hora de cada respaldo.
from datetime import datetime

# Permite trabajar con rutas de archivos y carpetas.
from pathlib import Path

# Permite cargar la configuración del archivo .env.
from dotenv import load_dotenv

# Permite trabajar con sesiones de base de datos mediante SQLAlchemy.
from sqlalchemy.orm import Session

# Permite ejecutar instrucciones SQL para controlar el bloqueo.
from sqlalchemy import text

# Permite crear un administrador de contexto para el bloqueo.
from contextlib import contextmanager

# Motor de conexión a PostgreSQL.
from app.database.connection import engine

# Modelo utilizado para registrar cada operación de respaldo.
from app.models.respaldo import Respaldo

# Función utilizada para enviar correos de alerta.
from app.services.correo import enviar_correo_alerta


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

# Obtenemos la carpeta principal del proyecto.
RUTA_PROYECTO = Path(__file__).resolve().parents[3]

# Cargamos el archivo .env ubicado en la raíz del proyecto.
RUTA_ENV = RUTA_PROYECTO / ".env"
load_dotenv(dotenv_path=RUTA_ENV, override=True)

# Obtenemos la carpeta donde se almacenarán los respaldos.
# La ruta se configura desde el archivo .env.
# Si no existe esa variable, se utiliza una carpeta local.
RUTA_RESPALDOS = Path(
    os.getenv(
        "BACKUP_DIR",
        str(Path.home() / "BitacoraRespaldos")
    )
).expanduser()

# Nombre descriptivo del dispositivo o destino de almacenamiento.
# No se presupone que siempre será una memoria USB.
NOMBRE_DISPOSITIVO = os.getenv(
    "BACKUP_DEVICE_NAME",
    "Destino de almacenamiento configurado"
)

# Tiempo máximo para generar un respaldo: 30 minutos.
TIEMPO_MAXIMO_RESPALDO = 1800

# Tiempo máximo para comprobar que el archivo sea legible.
TIEMPO_MAXIMO_VALIDACION = 120

# Utilizamos el registro de eventos de Uvicorn.
logger = logging.getLogger("uvicorn.error")


# ============================================================
# EXCEPCIÓN PARA RESPALDOS SIMULTÁNEOS
# ============================================================

class RespaldoEnEjecucion(Exception):
    """
    Se utiliza cuando otro respaldo ya está en ejecución.

    Permite distinguir este caso de otros errores del proceso
    y responder con un HTTP 409 desde la API.
    """
    pass


# ============================================================
# BLOQUEO COMPARTIDO PARA EVITAR RESPALDOS SIMULTÁNEOS
# ============================================================

@contextmanager
def bloqueo_respaldo():
    """
    Obtiene un bloqueo exclusivo utilizando PostgreSQL.

    El bloqueo es compartido por todos los procesos que utilicen
    esta misma base de datos y estos mismos identificadores.

    La conexión que obtiene el bloqueo permanece abierta durante
    toda la ejecución del respaldo.

    Cuando termina el proceso, se libera el bloqueo y se cierra
    la conexión.
    """

    # Creamos una conexión independiente para mantener el bloqueo.
    conexion = engine.connect()

    # Indicamos inicialmente que no se ha obtenido el bloqueo.
    bloqueo_obtenido = False

    try:
        # Intentamos obtener el bloqueo sin esperar.
        # Si otro respaldo lo tiene, PostgreSQL devuelve False.
        resultado = conexion.execute(
            text(
                "SELECT pg_try_advisory_lock(7242026, 19001)"
            )
        )

        bloqueo_obtenido = bool(resultado.scalar())

        # Cerramos el resultado de la consulta.
        resultado.close()

        # Si no se obtuvo el bloqueo, informamos que ya existe
        # otro respaldo en ejecución.
        if not bloqueo_obtenido:
            raise RespaldoEnEjecucion(
                "Ya existe otro respaldo en ejecución. "
                "Espera a que termine para iniciar uno nuevo."
            )

        logger.info(
            "Se obtuvo el bloqueo exclusivo para ejecutar un respaldo."
        )

        # Mientras se encuentre aquí, el bloqueo permanece activo.
        yield

    finally:

        # Liberamos el bloqueo solamente si fue obtenido.
        if bloqueo_obtenido:
            try:
                conexion.execute(
                    text(
                        "SELECT pg_advisory_unlock(7242026, 19001)"
                    )
                )

                logger.info(
                    "Se liberó el bloqueo de respaldos."
                )

            except Exception:
                # Si ocurre un problema al liberar el bloqueo,
                # el cierre de la conexión también hará que
                # PostgreSQL libere el bloqueo de sesión.
                logger.exception(
                    "No se pudo liberar el bloqueo de respaldos."
                )

        # Cerramos la conexión utilizada para mantener el bloqueo.
        conexion.close()


# ============================================================
# OBTENER CONFIGURACIÓN DE POSTGRESQL
# ============================================================

def obtener_configuracion_bd():
    """
    Obtiene los datos de conexión de PostgreSQL desde el .env.

    Las credenciales no se escriben directamente en el código.
    """

    configuracion = {
        "host": os.getenv("DB_HOST"),
        "port": os.getenv("DB_PORT"),
        "database": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
    }

    # Identificamos las variables que no fueron configuradas.
    faltantes = [
        nombre
        for nombre, valor in configuracion.items()
        if not valor
    ]

    # Si falta algún dato, detenemos el proceso con un mensaje claro.
    if faltantes:
        raise ValueError(
            "Faltan variables de configuración de PostgreSQL: "
            + ", ".join(faltantes)
        )

    return configuracion


# ============================================================
# VALIDAR EL DESTINO DE LOS RESPALDOS
# ============================================================

def validar_destino_respaldo():
    """
    Comprueba que el destino configurado exista y permita escribir.

    Esta validación ayuda a detectar, por ejemplo, que una memoria
    externa esté desconectada o que no haya permisos de escritura.

    Importante:
    La función comprueba que la ruta esté disponible, pero no puede
    confirmar por sí sola que el dispositivo sea físicamente una USB.
    """

    # Obtenemos la unidad o raíz correspondiente a la ruta configurada.
    unidad = Path(RUTA_RESPALDOS.anchor)

    # Comprobamos que la unidad o ubicación de almacenamiento exista.
    if not unidad.exists():
        raise FileNotFoundError(
            f"No está disponible la unidad o ubicación: {unidad}"
        )

    # Creamos la carpeta de respaldos si todavía no existe.
    RUTA_RESPALDOS.mkdir(parents=True, exist_ok=True)

    # Consultamos el espacio disponible en el destino.
    espacio = shutil.disk_usage(RUTA_RESPALDOS)

    if espacio.free <= 0:
        raise OSError(
            "El destino configurado no tiene espacio disponible."
        )

    # Generamos un archivo temporal para comprobar permisos de escritura.
    archivo_prueba = RUTA_RESPALDOS / (
        f".prueba_escritura_{os.getpid()}.tmp"
    )

    try:
        archivo_prueba.write_text(
            "Prueba de escritura del sistema de respaldos.",
            encoding="utf-8"
        )

    finally:
        # Eliminamos el archivo temporal después de la comprobación.
        if archivo_prueba.exists():
            archivo_prueba.unlink()

    # Registramos información útil para revisar el funcionamiento.
    espacio_libre_gb = espacio.free / (1024 ** 3)

    logger.info(
        "Destino de respaldos validado: %s. Espacio libre: %.2f GB.",
        RUTA_RESPALDOS,
        espacio_libre_gb
    )

    return espacio


# ============================================================
# VALIDAR EL ARCHIVO DE RESPALDO
# ============================================================

def validar_archivo_respaldo(archivo: Path):
    """
    Comprueba que el archivo exista, no esté vacío y pueda ser
    reconocido por pg_restore.

    La opción --list permite revisar la estructura del archivo
    sin restaurar ni modificar ninguna base de datos.
    """

    # Comprobamos que el archivo exista.
    if not archivo.exists():
        raise FileNotFoundError(
            "No se encontró el archivo de respaldo generado."
        )

    # Comprobamos que el archivo tenga contenido.
    if archivo.stat().st_size == 0:
        raise RuntimeError(
            "El archivo de respaldo está vacío."
        )

    # Localizamos la herramienta pg_restore.
    ejecutable = shutil.which("pg_restore")

    if not ejecutable:
        raise FileNotFoundError(
            "No se encontró pg_restore. "
            "Verifica la instalación de PostgreSQL."
        )

    # Solicitamos a PostgreSQL que revise el contenido del archivo.
    proceso = subprocess.run(
        [
            ejecutable,
            "--list",
            str(archivo)
        ],
        capture_output=True,
        text=True,
        timeout=TIEMPO_MAXIMO_VALIDACION,
        check=False
    )

    # Si pg_restore devuelve un error, el archivo no se considera válido.
    if proceso.returncode != 0:
        raise RuntimeError(
            proceso.stderr.strip()
            or "No fue posible validar el archivo de respaldo."
        )

    logger.info(
        "El archivo de respaldo pasó la validación: %s",
        archivo.name
    )

    return True


# ============================================================
# EJECUTAR EL PROCESO INTERNO DE RESPALDO
# ============================================================

def _ejecutar_respaldo_postgres_bajo_bloqueo(
    db: Session,
    equipo_id: int,
    servidor_id: int | None = None,
    tipo_respaldo: str = "Completo"
):
    """
    Genera un respaldo de PostgreSQL utilizando pg_dump.

    Esta función contiene el proceso real de respaldo.
    Debe ejecutarse únicamente cuando el bloqueo ya está obtenido.

    Después de generarlo:
    1. Comprueba que el destino esté disponible.
    2. Ejecuta pg_dump.
    3. Comprueba que el archivo no esté vacío.
    4. Valida su estructura con pg_restore --list.
    5. Registra el resultado en la tabla de respaldos.
    6. Envía un correo si ocurre un fallo.
    """

    # Inicializamos los datos del respaldo.
    archivo_respaldo = None
    archivo_validado = False
    resultado = "Fallido"
    tamanio_mb = None
    detalles_error = None

    logger.info(
        "Iniciando proceso de respaldo de PostgreSQL."
    )

    try:

        # ----------------------------------------------------
        # 1. Validar el destino de almacenamiento.
        # ----------------------------------------------------

        validar_destino_respaldo()

        # ----------------------------------------------------
        # 2. Obtener la configuración de la base de datos.
        # ----------------------------------------------------

        configuracion = obtener_configuracion_bd()

        # ----------------------------------------------------
        # 3. Localizar pg_dump.
        # ----------------------------------------------------

        ejecutable = shutil.which("pg_dump")

        if not ejecutable:
            raise FileNotFoundError(
                "No se encontró pg_dump. "
                "Verifica la instalación de PostgreSQL."
            )

        # ----------------------------------------------------
        # 4. Crear un nombre único para el archivo.
        # ----------------------------------------------------

        fecha_archivo = datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )

        nombre_archivo = (
            f"bitacora_soporte_{fecha_archivo}.backup"
        )

        archivo_respaldo = RUTA_RESPALDOS / nombre_archivo

        # ----------------------------------------------------
        # 5. Preparar las credenciales para pg_dump.
        # ----------------------------------------------------

        # PGPASSWORD evita escribir la contraseña directamente
        # en el comando que ejecuta el respaldo.
        entorno = os.environ.copy()
        entorno["PGPASSWORD"] = configuracion["password"]

        # ----------------------------------------------------
        # 6. Construir el comando de respaldo.
        # ----------------------------------------------------

        # El formato custom permite utilizar pg_restore.
        comando = [
            ejecutable,
            "--host", configuracion["host"],
            "--port", configuracion["port"],
            "--username", configuracion["user"],
            "--dbname", configuracion["database"],
            "--format=custom",
            "--no-password",
            "--file", str(archivo_respaldo)
        ]

        # ----------------------------------------------------
        # 7. Ejecutar pg_dump.
        # ----------------------------------------------------

        proceso = subprocess.run(
            comando,
            env=entorno,
            capture_output=True,
            text=True,
            timeout=TIEMPO_MAXIMO_RESPALDO,
            check=False
        )

        # Revisamos si pg_dump terminó correctamente.
        if proceso.returncode != 0:
            raise RuntimeError(
                proceso.stderr.strip()
                or "PostgreSQL no pudo completar el respaldo."
            )

        # ----------------------------------------------------
        # 8. Validar el archivo generado.
        # ----------------------------------------------------

        validar_archivo_respaldo(archivo_respaldo)

        # Indicamos que el archivo ya pasó la validación.
        archivo_validado = True

        # Calculamos su tamaño en megabytes.
        tamanio_mb = round(
            archivo_respaldo.stat().st_size / (1024 * 1024),
            2
        )

        # Si llegamos hasta aquí, el respaldo fue exitoso.
        resultado = "Exitoso"

        logger.info(
            "Respaldo generado correctamente: %s (%.2f MB).",
            archivo_respaldo,
            tamanio_mb
        )

    except Exception as error:

        # Guardamos el mensaje del error para la bitácora.
        detalles_error = str(error)

        logger.exception(
            "Ocurrió un error durante el respaldo de PostgreSQL."
        )

        # Si el archivo todavía no pasó la validación,
        # intentamos eliminar únicamente el archivo de esta operación.
        # Nunca eliminamos respaldos anteriores.
        if (
            archivo_respaldo
            and archivo_respaldo.exists()
            and not archivo_validado
        ):
            try:
                archivo_respaldo.unlink()
                archivo_respaldo = None

            except OSError:
                detalles_error += (
                    " No fue posible eliminar el archivo incompleto."
                )

    # ========================================================
    # REGISTRAR EL RESULTADO EN LA BITÁCORA
    # ========================================================

    # Construimos el registro que se guardará en la base de datos.
    nuevo_respaldo = Respaldo(
        equipo_id=equipo_id,
        servidor_id=servidor_id,
        fecha_hora=datetime.now(),

        # Guardamos el tipo de respaldo recibido.
        # Si no se especifica, se conserva el valor "Completo".
        tipo_respaldo=tipo_respaldo,

        tamanio_mb=tamanio_mb,
        resultado=resultado,

        # El nombre del dispositivo se obtiene de la configuración.
        dispositivo_externo=NOMBRE_DISPOSITIVO,

        # Si se generó un archivo, guardamos su ruta.
        # Si falló antes de generarlo, registramos el destino configurado.
        ruta_destino=(
            str(archivo_respaldo)
            if archivo_respaldo
            else str(RUTA_RESPALDOS)
        ),

        detalles_error=detalles_error
    )

    # Guardamos el registro de la operación.
    db.add(nuevo_respaldo)

    try:
        db.commit()
        db.refresh(nuevo_respaldo)

    except Exception:

        # Si falla el registro, revertimos la transacción.
        db.rollback()

        # No eliminamos un archivo que ya haya sido validado.
        logger.exception(
            "No fue posible registrar el resultado del respaldo."
        )

        raise

    # ========================================================
    # ENVIAR CORREO CUANDO EL RESPALDO FALLA
    # ========================================================

    if resultado == "Fallido":

        asunto = (
            "Alerta: Fallo en el respaldo de la base de datos"
        )

        mensaje = (
            "Se ha detectado un fallo durante la ejecución "
            "de un respaldo.\n\n"
            f"ID del respaldo: {nuevo_respaldo.id}\n"
            f"Fecha y hora: {nuevo_respaldo.fecha_hora}\n"
            f"Equipo relacionado: {nuevo_respaldo.equipo_id}\n"
            f"Servidor relacionado: {nuevo_respaldo.servidor_id}\n"
            f"Destino configurado: {nuevo_respaldo.ruta_destino}\n"
            f"Detalle del error: {nuevo_respaldo.detalles_error}\n\n"
            "Se recomienda revisar el servicio de respaldos."
        )

        # Un problema al enviar el correo no debe detener el sistema.
        try:
            enviado = enviar_correo_alerta(asunto, mensaje)

            if not enviado:
                logger.warning(
                    "El respaldo falló y no fue posible enviar "
                    "el correo de alerta."
                )

        except Exception:
            logger.exception(
                "Ocurrió un error al intentar enviar el correo de alerta."
            )

    # Devolvemos el registro para que otras partes del sistema
    # puedan consultar el resultado de la operación.
    return nuevo_respaldo


# ============================================================
# FUNCIÓN PÚBLICA PARA EJECUTAR RESPALDOS
# ============================================================

def ejecutar_respaldo_postgres(
    db: Session,
    equipo_id: int,
    servidor_id: int | None = None,
    tipo_respaldo: str = "Completo",
    bloqueo_adquirido: bool = False
):
    """
    Ejecuta un respaldo manual o automático.

    Cuando se ejecuta manualmente:
        Obtiene su propio bloqueo antes de iniciar.

    Cuando se ejecuta desde el programador:
        Puede reutilizar el bloqueo que el programador ya obtuvo.

    Esto permite que los respaldos manuales y automáticos compartan
    la misma protección sin intentar adquirir dos bloqueos.
    """

    # Si el programador ya obtuvo el bloqueo, ejecutamos directamente
    # el proceso interno sin solicitar otro.
    if bloqueo_adquirido:

        return _ejecutar_respaldo_postgres_bajo_bloqueo(
            db=db,
            equipo_id=equipo_id,
            servidor_id=servidor_id,
            tipo_respaldo=tipo_respaldo
        )

    # Si es una ejecución manual, obtenemos el bloqueo aquí.
    with bloqueo_respaldo():

        return _ejecutar_respaldo_postgres_bajo_bloqueo(
            db=db,
            equipo_id=equipo_id,
            servidor_id=servidor_id,
            tipo_respaldo=tipo_respaldo
        )

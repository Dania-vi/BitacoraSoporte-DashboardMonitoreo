
# ============================================================
# SERVICIO DE RESPALDO DE ARCHIVOS DE LA APLICACIÓN
# ============================================================

# Permite consultar variables de entorno y utilizar herramientas del sistema.
import os
import shutil
import zipfile
import logging

# Permite registrar la fecha y hora de cada respaldo.
from datetime import datetime

# Permite trabajar con rutas de archivos y carpetas.
from pathlib import Path

# Permite cargar la configuración del archivo .env.
from dotenv import load_dotenv

# Permite trabajar con sesiones de base de datos.
from sqlalchemy.orm import Session

# Modelo utilizado para registrar cada respaldo.
from app.models.respaldo import Respaldo

# Función utilizada para enviar correos de alerta.
from app.services.correo import enviar_correo_alerta


# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

# Obtenemos la carpeta principal del proyecto.
RUTA_PROYECTO = Path(__file__).resolve().parents[3]

# Cargamos las variables del archivo .env.
RUTA_ENV = RUTA_PROYECTO / ".env"
load_dotenv(dotenv_path=RUTA_ENV, override=True)

# Obtenemos la carpeta donde se almacenarán los respaldos.
# Se utiliza BACKUP_DIR o, si no existe, una carpeta del usuario.
RUTA_RESPALDOS = Path(
    os.getenv(
        "BACKUP_DIR",
        str(Path.home() / "BitacoraRespaldos")
    )
).expanduser()

# Nombre descriptivo del destino de almacenamiento.
NOMBRE_DISPOSITIVO = os.getenv(
    "BACKUP_DEVICE_NAME",
    "Destino de almacenamiento configurado"
)

# Logger utilizado por Uvicorn.
logger = logging.getLogger("uvicorn.error")


# ============================================================
# CONFIGURACIÓN DE ARCHIVOS Y CARPETAS
# ============================================================

# Carpetas que no deben incluirse en el respaldo.
CARPETAS_EXCLUIDAS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".vscode",
    "logs",
}

# Archivos específicos que no deben incluirse.
ARCHIVOS_EXCLUIDOS = {
    "prueba_reintentos.py",
}

# Extensiones que no deben formar parte del respaldo.
EXTENSIONES_EXCLUIDAS = {
    ".pyc",
    ".pyo",
    ".log",
    ".bak",
}

# Carpetas principales que se incluirán en el respaldo.
CARPETAS_RESPALDO = [
    "backend",
    "frontend",
    "agente_monitoreo",
    "database",
    "docs",
]

# Archivos importantes ubicados en la raíz del proyecto.
ARCHIVOS_RAIZ_RESPALDO = [
    "requirements.txt",
    ".gitignore",
]


# ============================================================
# DETERMINAR QUÉ ARCHIVOS DEBEN EXCLUIRSE
# ============================================================

def debe_excluir_archivo(ruta: Path) -> bool:
    """
    Determina si un archivo debe excluirse del respaldo.

    Se excluyen:
    - Archivos .env y cualquier variante.
    - Archivos temporales.
    - Archivos de registros.
    - Archivos de respaldo anteriores.
    - Archivos ubicados dentro de carpetas excluidas.
    """

    # Excluimos cualquier archivo que comience con .env.
    # Esto protege contraseñas y credenciales de configuración.
    if ruta.name.startswith(".env"):
        return True

    # Excluimos archivos específicos.
    if ruta.name in ARCHIVOS_EXCLUIDOS:
        return True

    # Excluimos extensiones temporales o innecesarias.
    if ruta.suffix.lower() in EXTENSIONES_EXCLUIDAS:
        return True

    # Excluimos archivos que se encuentren dentro de carpetas
    # que no deben formar parte del respaldo.
    if any(
        carpeta in CARPETAS_EXCLUIDAS
        for carpeta in ruta.parts
    ):
        return True

    return False


# ============================================================
# OBTENER LOS ARCHIVOS QUE SE INCLUIRÁN EN EL ZIP
# ============================================================

def obtener_archivos_respaldo() -> list[Path]:
    """
    Recorre las carpetas principales del proyecto y obtiene
    únicamente los archivos que deben incluirse en el respaldo.

    Se utiliza os.walk para evitar recorrer el contenido de
    carpetas excluidas como node_modules y .venv.
    """

    archivos = []

    # Comprobamos que el destino de respaldos no esté dentro
    # de la carpeta del proyecto, para evitar respaldar el ZIP
    # que se está generando.
    ruta_proyecto_resuelta = RUTA_PROYECTO.resolve()
    ruta_destino_resuelta = RUTA_RESPALDOS.resolve()

    if ruta_destino_resuelta.is_relative_to(ruta_proyecto_resuelta):
        raise ValueError(
            "La carpeta de respaldos debe estar fuera de la "
            "carpeta principal del proyecto."
        )

    # Recorremos cada carpeta principal configurada.
    for nombre_carpeta in CARPETAS_RESPALDO:

        carpeta = RUTA_PROYECTO / nombre_carpeta

        # Si una carpeta no existe, registramos una advertencia.
        if not carpeta.is_dir():
            logger.warning(
                "No se encontró la carpeta para respaldar: %s",
                carpeta
            )
            continue

        # Recorremos las carpetas y archivos.
        for raiz, directorios, nombres_archivos in os.walk(carpeta):

            # Evitamos entrar en carpetas excluidas.
            directorios[:] = sorted(
                nombre
                for nombre in directorios
                if nombre not in CARPETAS_EXCLUIDAS
            )

            # Revisamos cada archivo encontrado.
            for nombre_archivo in nombres_archivos:

                ruta_archivo = Path(raiz) / nombre_archivo

                # Comprobamos si el archivo debe excluirse.
                if debe_excluir_archivo(ruta_archivo):
                    continue

                archivos.append(ruta_archivo)

    # Agregamos los archivos importantes de la raíz.
    for nombre_archivo in ARCHIVOS_RAIZ_RESPALDO:

        ruta_archivo = RUTA_PROYECTO / nombre_archivo

        if ruta_archivo.is_file():
            archivos.append(ruta_archivo)

    # Ordenamos las rutas para mantener un resultado consistente.
    archivos.sort()

    return archivos


# ============================================================
# VALIDAR EL DESTINO DE LOS RESPALDOS
# ============================================================

def validar_destino_archivos() -> bool:
    """
    Comprueba que el destino configurado exista,
    permita escribir y tenga espacio disponible.
    """

    # Verificamos que la carpeta exista.
    if not RUTA_RESPALDOS.exists():
        raise FileNotFoundError(
            f"No existe la carpeta de respaldos: {RUTA_RESPALDOS}"
        )

    # Comprobamos que sea un directorio.
    if not RUTA_RESPALDOS.is_dir():
        raise NotADirectoryError(
            "El destino configurado no es una carpeta válida."
        )

    # Comprobamos los permisos de escritura.
    if not os.access(RUTA_RESPALDOS, os.W_OK):
        raise PermissionError(
            "No hay permisos de escritura en el destino de respaldos."
        )

    # Consultamos el espacio disponible.
    espacio = shutil.disk_usage(RUTA_RESPALDOS)

    # Establecemos un mínimo de 10 MB disponibles.
    espacio_minimo = 10 * 1024 * 1024

    if espacio.free < espacio_minimo:
        raise OSError(
            "No hay suficiente espacio disponible para generar "
            "el respaldo de archivos."
        )

    logger.info(
        "Destino de respaldos validado: %s",
        RUTA_RESPALDOS
    )

    return True


# ============================================================
# CREAR Y VALIDAR EL ARCHIVO ZIP
# ============================================================

def crear_zip_archivos() -> tuple[Path, float]:
    """
    Genera un archivo ZIP con los archivos importantes
    de la aplicación.

    Después comprueba que el archivo exista, no esté vacío
    y pueda leerse correctamente.

    Devuelve:
    - Ruta del archivo ZIP.
    - Tamaño del archivo en MB.
    """

    archivo_zip = None

    try:

        # Validamos el destino antes de comenzar.
        validar_destino_archivos()

        # Obtenemos los archivos que se incluirán.
        archivos = obtener_archivos_respaldo()

        # Evitamos generar un ZIP vacío.
        if not archivos:
            raise RuntimeError(
                "No se encontraron archivos para generar el respaldo."
            )

        # Generamos una fecha y hora para identificar el respaldo.
        fecha_hora = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

        # Construimos el nombre del archivo ZIP.
        nombre_zip = f"aplicacion_bitacora_{fecha_hora}.zip"

        archivo_zip = RUTA_RESPALDOS / nombre_zip

        # Creamos el archivo ZIP con compresión.
        with zipfile.ZipFile(
            archivo_zip,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=6
        ) as zip_respaldo:

            # Agregamos cada archivo conservando su estructura.
            for ruta_archivo in archivos:

                # Obtenemos la ruta relativa respecto al proyecto.
                ruta_relativa = ruta_archivo.relative_to(
                    RUTA_PROYECTO
                )

                # Guardamos el archivo dentro del ZIP.
                zip_respaldo.write(
                    ruta_archivo,
                    arcname=str(ruta_relativa)
                )

        # Comprobamos que el ZIP exista.
        if not archivo_zip.exists():
            raise RuntimeError(
                "No se generó el archivo ZIP de respaldo."
            )

        # Comprobamos que el archivo no esté vacío.
        if archivo_zip.stat().st_size == 0:
            raise RuntimeError(
                "El archivo ZIP generado está vacío."
            )

        # Abrimos el ZIP para comprobar su integridad.
        with zipfile.ZipFile(archivo_zip, mode="r") as zip_respaldo:

            # testzip devuelve el nombre del primer archivo dañado.
            archivo_danado = zip_respaldo.testzip()

            if archivo_danado:
                raise RuntimeError(
                    f"Se detectó un archivo dañado dentro del ZIP: "
                    f"{archivo_danado}"
                )

            # Obtenemos la lista de archivos incluidos.
            nombres_archivos = zip_respaldo.namelist()

            if not nombres_archivos:
                raise RuntimeError(
                    "El ZIP no contiene archivos."
                )

            # Comprobamos que no se hayan incluido archivos .env.
            archivos_env = [
                nombre
                for nombre in nombres_archivos
                if Path(nombre).name.startswith(".env")
            ]

            if archivos_env:
                raise RuntimeError(
                    "El respaldo contiene archivos de configuración "
                    "que no deben incluirse."
                )

        # Calculamos el tamaño del archivo en megabytes.
        tamanio_mb = round(
            archivo_zip.stat().st_size / (1024 * 1024),
            2
        )

        logger.info(
            "Respaldo de archivos generado correctamente: %s",
            archivo_zip
        )

        return archivo_zip, tamanio_mb

    except Exception:

        # Si ocurrió un error, eliminamos el ZIP incompleto.
        if archivo_zip and archivo_zip.exists():

            try:
                archivo_zip.unlink()

            except OSError:
                logger.exception(
                    "No fue posible eliminar el ZIP incompleto."
                )

        # Registramos el error y lo enviamos a la función que lo controla.
        logger.exception(
            "Ocurrió un error al generar el respaldo de archivos."
        )

        raise


# ============================================================
# REGISTRAR EL RESPALDO DE ARCHIVOS EN POSTGRESQL
# ============================================================

def registrar_respaldo_archivos(
    db: Session,
    equipo_id: int,
    servidor_id: int | None = None
) -> Respaldo:
    """
    Genera el ZIP de la aplicación y registra el resultado
    en la tabla respaldos.

    El respaldo de archivos se registra con el tipo 'Archivos'.

    Si ocurre un error, se registra como Fallido siempre que
    la base de datos permita guardar el registro.
    """

    # Inicializamos los datos del respaldo.
    resultado = "Fallido"
    ruta_destino = str(RUTA_RESPALDOS)
    tamanio_mb = None
    detalles_error = None

    try:

        # Generamos y validamos el archivo ZIP.
        archivo_zip, tamanio_mb = crear_zip_archivos()

        # Guardamos la ruta completa del archivo generado.
        ruta_destino = str(archivo_zip)

        # Si llegamos hasta aquí, el respaldo fue exitoso.
        resultado = "Exitoso"

    except Exception as error:

        # Guardamos el detalle del error para consultarlo después.
        detalles_error = str(error)

        logger.exception(
            "El respaldo de archivos terminó con errores."
        )

    # Creamos el registro que se almacenará en PostgreSQL.
    nuevo_respaldo = Respaldo(
        equipo_id=equipo_id,
        servidor_id=servidor_id,
        fecha_hora=datetime.now(),
        tipo_respaldo="Archivos",
        tamanio_mb=tamanio_mb,
        resultado=resultado,
        dispositivo_externo=NOMBRE_DISPOSITIVO,
        ruta_destino=ruta_destino,
        detalles_error=detalles_error
    )

    try:

        # Agregamos el registro a la sesión.
        db.add(nuevo_respaldo)

        # Guardamos los cambios en PostgreSQL.
        db.commit()

        # Recuperamos los datos definitivos del registro.
        db.refresh(nuevo_respaldo)

    except Exception:

        # Si falla el registro, revertimos la transacción.
        db.rollback()

        logger.exception(
            "No fue posible registrar el respaldo de archivos "
            "en la base de datos."
        )

        raise

    # Si el respaldo falló, enviamos una notificación.
    if resultado == "Fallido":

        asunto = "Error en el respaldo de archivos de la aplicación"

        mensaje = (
            "No fue posible completar el respaldo de archivos "
            "de la aplicación.\n\n"
            f"Equipo ID: {equipo_id}\n"
            f"Servidor ID: {servidor_id}\n"
            f"Destino: {ruta_destino}\n"
            f"Error: {detalles_error}"
        )

        # El envío de correo no debe interrumpir el proceso.
        try:
            enviar_correo_alerta(asunto, mensaje)

        except Exception:
            logger.exception(
                "No fue posible enviar la alerta del respaldo de archivos."
            )

    return nuevo_respaldo

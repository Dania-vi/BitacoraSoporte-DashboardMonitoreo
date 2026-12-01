# Permite construir rutas de archivos del proyecto.
from pathlib import Path
import sys

# Permite devolver archivos al navegador.
from fastapi.responses import FileResponse

# Permite publicar los archivos estáticos del frontend.
from fastapi.staticfiles import StaticFiles

# Importamos herramientas para administrar el ciclo de vida de FastAPI.
from contextlib import asynccontextmanager
import asyncio
from datetime import datetime
import logging

# Importamos FastAPI, dependencias y herramientas WebSocket.
from fastapi import FastAPI, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

# Importa el servicio que recupera las alertas pendientes de correo.
from app.services.reintentos_correos import (
    procesar_alertas_pendientes,
)

# Permite trabajar con tareas de monitoreo en segundo plano.
from app.services.deteccion_desconexiones import (
    ejecutar_revision_desconexiones,
)

# Importamos el servicio que programa los respaldos diarios
# y los valores de configuración que mostraremos en el dashboard.
from app.services.programador_respaldos import (
    ejecutar_programador_respaldos,
    HORA_RESPALDO,
    MINUTO_RESPALDO,
    MAX_INTENTOS,
    INTERVALO_REINTENTO,
)

# Importamos el administrador de conexiones WebSocket.
from app.services.websocket_manager import manager

# Permite realizar consultas a PostgreSQL.
from sqlalchemy import text, desc
from sqlalchemy.orm import Session

# Importamos la dependencia para obtener la conexión a la base de datos.
from app.database.dependencies import get_db

# Importamos el modelo que conserva el estado de cada ciclo automático.
from app.models.ciclo_respaldo import CicloRespaldo

# Importamos las rutas de los módulos del sistema.
from app.api.sucursales import router as sucursales_router
from app.api.equipos import router as equipos_router
from app.api.tecnicos import router as tecnicos_router
from app.api.servidores import router as servidores_router
from app.api.metricas_servidor import router as metricas_servidor_router
from app.api.respaldos import router as respaldos_router
from app.api.alertas import router as alertas_router
from app.api.mantenimientos import router as mantenimientos_router
from app.api.historial import router as historial_router
from app.api.estadisticas import router as estadisticas_router


# Configura el registro de eventos de este módulo.
logger = logging.getLogger(__name__)

# Guarda las tareas que se ejecutarán en segundo plano.
tarea_desconexiones = None
tarea_respaldos = None
tarea_correos = None


# Ejecuta periódicamente el reintento de correos pendientes.
async def ejecutar_reintentos_correos():

    # Informa que el servicio ha iniciado.
    print("[CORREOS] Servicio de reintentos iniciado.", flush=True)

    # Mantiene activo el proceso mientras FastAPI esté funcionando.
    while True:
        try:
            # Ejecuta el envío en un hilo independiente para no bloquear
            # el ciclo de eventos de FastAPI durante la conexión SMTP.
            resultado = await asyncio.to_thread(
                procesar_alertas_pendientes
            )

            # Muestra el resultado de la revisión en la terminal.
            print(
                "[CORREOS] Revisión finalizada:",
                resultado,
                flush=True,
            )

            # Registra el resultado de la revisión.
            logger.info(
                "Revisión de correos pendientes finalizada. "
                "Enviados: %s. Pendientes: %s.",
                resultado["correos_enviados"],
                resultado["correos_pendientes"],
            )

        except Exception:
            # Un error no debe detener permanentemente el programador.
            logger.exception(
                "Error durante el proceso periódico de correos."
            )

            print(
                "[CORREOS] Ocurrió un error durante la revisión.",
                flush=True,
            )

        # Espera cinco minutos antes de realizar otra revisión.
        await asyncio.sleep(300)


# Administra el inicio y cierre de los servicios de FastAPI.
@asynccontextmanager
async def ciclo_vida(app: FastAPI):
    global tarea_desconexiones, tarea_respaldos, tarea_correos

    # Inicia el servicio que detecta servidores desconectados.
    tarea_desconexiones = asyncio.create_task(
        ejecutar_revision_desconexiones()
    )

    # Inicia el programador de respaldos diarios.
    tarea_respaldos = asyncio.create_task(
        ejecutar_programador_respaldos()
    )

    # Inicia el servicio que reintenta enviar correos pendientes.
    tarea_correos = asyncio.create_task(
        ejecutar_reintentos_correos()
    )

    try:
        # Mantiene activa la aplicación mientras funcionan los servicios.
        yield

    finally:
        # Detiene las tareas en segundo plano al cerrar FastAPI.
        tareas = [
            tarea_desconexiones,
            tarea_respaldos,
            tarea_correos,
        ]

        for tarea in tareas:
            if tarea is not None:
                tarea.cancel()

        # Espera a que todas las tareas terminen su cancelación.
        for tarea in tareas:
            if tarea is not None:
                try:
                    await tarea
                except asyncio.CancelledError:
                    pass


# Creación de la aplicación principal de FastAPI.
app = FastAPI(
    title="Bitacora de soporte y dashboard de monitoreo",
    description="Sistema de soporte tecnico y monitoreo para Dulceria Atilano",
    version="1.0.0",
    lifespan=ciclo_vida,
)


# Determinamos la carpeta principal del proyecto.
# En modo ejecutable, subimos desde "ejecutables" hasta la raíz.
# En desarrollo usamos la ubicación relativa del código fuente.
if getattr(sys, "frozen", False):
    CARPETA_PROYECTO = Path(sys.executable).resolve().parent.parent
else:
    CARPETA_PROYECTO = Path(__file__).resolve().parents[2]

# Definimos la ubicación del frontend compilado.
CARPETA_FRONTEND = CARPETA_PROYECTO / "frontend" / "dist"

# Identificamos el archivo principal del portal.
ARCHIVO_INDEX = CARPETA_FRONTEND / "index.html"

# Identificamos la carpeta de recursos compilados.
CARPETA_ASSETS = CARPETA_FRONTEND / "assets"




# Mostramos las rutas para comprobar que el ejecutable encuentre el frontend.
print("RUTA DEL PROYECTO:", CARPETA_PROYECTO)
print("RUTA DEL FRONTEND:", CARPETA_FRONTEND)
print("INDEX EXISTE:", ARCHIVO_INDEX.exists())


# Configuramos los orígenes que tienen permiso para comunicarse.
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


# Registramos el middleware CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Registramos las rutas de todos los módulos.
app.include_router(sucursales_router)
app.include_router(equipos_router)
app.include_router(tecnicos_router)
app.include_router(servidores_router)
app.include_router(metricas_servidor_router)
app.include_router(respaldos_router)
app.include_router(alertas_router)
app.include_router(mantenimientos_router)
app.include_router(historial_router)
app.include_router(estadisticas_router)


# Ruta para comprobar que FastAPI está funcionando.
@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "message": "El sistema esta funcionando correctamente",
    }


# Ruta para comprobar la conexión con PostgreSQL.
@app.get("/api/db-test")
def database_test(db: Session = Depends(get_db)):

    # Ejecuta una consulta que no modifica información.
    result = db.execute(text("SELECT 1"))

    return {
        "status": "ok",
        "database": "bitacora_soporte",
        "result": result.scalar(),
    }


# Consulta el estado real de la tarea y el último ciclo automático.
@app.get("/api/respaldos/estado")
def obtener_estado_programador(db: Session = Depends(get_db)):

    # La tarea se considera activa solamente si fue creada
    # y todavía no ha terminado.
    programador_activo = (
        tarea_respaldos is not None
        and not tarea_respaldos.done()
    )

    # Recuperamos el ciclo más reciente almacenado en PostgreSQL.
    ultimo_ciclo = (
        db.query(CicloRespaldo)
        .order_by(desc(CicloRespaldo.fecha_ciclo))
        .first()
    )

    # Si todavía no existe ningún ciclo, devolvemos null.
    datos_ultimo_ciclo = None

    if ultimo_ciclo is not None:
        datos_ultimo_ciclo = {
            "id": ultimo_ciclo.id,
            "fecha_ciclo": ultimo_ciclo.fecha_ciclo,
            "intentos_realizados": ultimo_ciclo.intentos_realizados,
            "estado": ultimo_ciclo.estado,
            "fecha_inicio": ultimo_ciclo.fecha_inicio,
            "fecha_fin": ultimo_ciclo.fecha_fin,
            "proxima_ejecucion": ultimo_ciclo.proxima_ejecucion,
            "respaldo_id": ultimo_ciclo.respaldo_id,
            "ultimo_error": ultimo_ciclo.ultimo_error,
            "actualizado_en": ultimo_ciclo.actualizado_en,
        }

    return {
        "programador_activo": programador_activo,
        "hora_programada": (
            f"{HORA_RESPALDO:02d}:{MINUTO_RESPALDO:02d}"
        ),
        "intentos_maximos": MAX_INTENTOS,
        "intervalo_reintento_minutos": INTERVALO_REINTENTO // 60,
        "consultado_en": datetime.now(),
        "ultimo_ciclo": datos_ultimo_ciclo,
    }


# Ruta WebSocket para mantener conectado el dashboard.
@app.websocket("/ws/monitoreo")
async def websocket_monitoreo(websocket: WebSocket):

    # Registra la conexión del navegador.
    await manager.connect(websocket)

    try:
        # Mantiene abierta la conexión mientras el cliente esté conectado.
        while True:
            await websocket.receive_text()

    except WebSocketDisconnect:
        # Elimina la conexión cuando el navegador se desconecta.
        manager.disconnect(websocket)

# Comprueba que el frontend compilado exista antes de publicarlo.
if not ARCHIVO_INDEX.is_file():
    raise RuntimeError(
        "No se encontró el frontend compilado. "
        "Ejecuta npm run build desde la carpeta frontend."
    )

# Comprueba que exista la carpeta de recursos del frontend.
if not CARPETA_ASSETS.is_dir():
    raise RuntimeError(
        "No se encontró la carpeta de recursos del frontend."
    )

# Publica los archivos CSS y JavaScript generados por Vite.
app.mount(
    "/assets",
    StaticFiles(directory=str(CARPETA_ASSETS)),
    name="assets",
)


# Entrega el portal principal al abrir la dirección del servidor.
@app.get("/", include_in_schema=False)
def mostrar_portal():
    return FileResponse(ARCHIVO_INDEX)


# Permite cargar el favicon del portal.
@app.get("/favicon.ico", include_in_schema=False)
def mostrar_favicon():
    archivo_favicon = CARPETA_FRONTEND / "favicon.ico"

    if not archivo_favicon.is_file():
        return {"detail": "Favicon no disponible"}

    return FileResponse(archivo_favicon)


# Permite que Vue Router gestione las rutas internas del portal.
@app.get("/{ruta:path}", include_in_schema=False)
def mostrar_rutas_frontend(ruta: str):

    # Evitamos que las rutas inexistentes de la API
    # terminen mostrando el portal.
    # Evitamos que las rutas de API y WebSocket
# sean interpretadas como páginas del frontend.
    if (
    ruta == "api"
    or ruta.startswith("api/")
    or ruta == "ws"
    or ruta.startswith("ws/")
):
        from fastapi import HTTPException

        raise HTTPException(
        status_code=404,
        detail="Ruta no encontrada",
    )

    # Las rutas del frontend se resuelven desde Vue Router.
    return FileResponse(ARCHIVO_INDEX)
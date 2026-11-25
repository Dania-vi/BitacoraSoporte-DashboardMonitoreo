# Importamos las herramientas necesarias de FastAPI.
from fastapi import APIRouter, Depends, HTTPException

# Importamos la sesión de SQLAlchemy y el error de integridad.
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

# Importamos la dependencia para conectarnos a PostgreSQL.
from app.database.dependencies import get_db

# Importamos los modelos necesarios.
from app.models.respaldo import Respaldo
from app.models.equipo import Equipo
from app.models.servidor import Servidor

# Importamos el esquema de validación.
from app.schemas.respaldo import RespaldoCreate

# Importamos el servicio PostgreSQL, el bloqueo compartido
# y la excepción que indica que ya existe otro respaldo activo.
from app.services.respaldos_automaticos import (
    ejecutar_respaldo_postgres,
    bloqueo_respaldo,
    RespaldoEnEjecucion
)

# Importamos el servicio que genera y registra el ZIP de archivos.
from app.services.respaldos_archivos import registrar_respaldo_archivos


# ==========================================================
# CONFIGURACIÓN DEL ROUTER
# ==========================================================

router = APIRouter(
    prefix="/api/respaldos",
    tags=["Respaldos"]
)


# ==========================================================
# VALIDAR EQUIPO
# ==========================================================

def validar_equipo(equipo_id: int, db: Session):
    # Buscamos el equipo por su identificador.
    equipo = db.query(Equipo).filter(
        Equipo.id == equipo_id
    ).first()

    # Comprobamos que el equipo exista.
    if equipo is None:
        raise HTTPException(
            status_code=404,
            detail="No se encontró el equipo seleccionado."
        )

    return equipo


# ==========================================================
# VALIDAR SERVIDOR
# ==========================================================

def validar_servidor(servidor_id: int, db: Session):
    # Buscamos el servidor por su identificador.
    servidor = db.query(Servidor).filter(
        Servidor.id == servidor_id
    ).first()

    # Comprobamos que el servidor exista.
    if servidor is None:
        raise HTTPException(
            status_code=404,
            detail="No se encontró el servidor seleccionado."
        )

    return servidor


# ==========================================================
# CONSULTAR TODOS LOS RESPALDOS
# ==========================================================

@router.get("/")
def obtener_respaldos(db: Session = Depends(get_db)):

    # Consultamos todos los registros de respaldos.
    respaldos = db.query(Respaldo).all()

    # Convertimos los registros a una lista de objetos JSON.
    return [
        {
            "id": respaldo.id,
            "equipo_id": respaldo.equipo_id,
            "servidor_id": respaldo.servidor_id,
            "fecha_hora": respaldo.fecha_hora,
            "tipo_respaldo": respaldo.tipo_respaldo,
            "tamanio_mb": respaldo.tamanio_mb,
            "resultado": respaldo.resultado,
            "dispositivo_externo": respaldo.dispositivo_externo,
            "ruta_destino": respaldo.ruta_destino,
            "detalles_error": respaldo.detalles_error,
        }
        for respaldo in respaldos
    ]


# ==========================================================
# REGISTRAR UN RESPALDO MANUALMENTE
# ==========================================================

@router.post("/")
def crear_respaldo(
    datos: RespaldoCreate,
    db: Session = Depends(get_db)
):

    # Validamos que el equipo exista.
    validar_equipo(datos.equipo_id, db)

    # Validamos el servidor cuando se proporciona uno.
    if datos.servidor_id is not None:
        validar_servidor(datos.servidor_id, db)

    # Construimos el registro con los datos recibidos.
    nuevo_respaldo = Respaldo(
        equipo_id=datos.equipo_id,
        servidor_id=datos.servidor_id,
        tipo_respaldo=datos.tipo_respaldo,
        tamanio_mb=datos.tamanio_mb,
        resultado=datos.resultado,
        dispositivo_externo=datos.dispositivo_externo,
        ruta_destino=datos.ruta_destino,
        detalles_error=datos.detalles_error,
    )

    try:
        db.add(nuevo_respaldo)
        db.commit()
        db.refresh(nuevo_respaldo)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail=(
                "No se pudo registrar el respaldo. "
                "Verifica que los datos sean válidos."
            )
        )

    return {
        "id": nuevo_respaldo.id,
        "equipo_id": nuevo_respaldo.equipo_id,
        "servidor_id": nuevo_respaldo.servidor_id,
        "fecha_hora": nuevo_respaldo.fecha_hora,
        "tipo_respaldo": nuevo_respaldo.tipo_respaldo,
        "tamanio_mb": nuevo_respaldo.tamanio_mb,
        "resultado": nuevo_respaldo.resultado,
        "dispositivo_externo": nuevo_respaldo.dispositivo_externo,
        "ruta_destino": nuevo_respaldo.ruta_destino,
        "detalles_error": nuevo_respaldo.detalles_error,
    }


# ==========================================================
# EJECUTAR UN RESPALDO MANUAL COMPLETO
# ==========================================================

@router.post("/ejecutar")
def ejecutar_respaldo(
    equipo_id: int,
    servidor_id: int | None = None,
    db: Session = Depends(get_db)
):

    validar_equipo(equipo_id, db)

    if servidor_id is not None:
        validar_servidor(servidor_id, db)

    try:
        # Adquirimos el bloqueo una sola vez para proteger
        # la generación de ambos respaldos.
        with bloqueo_respaldo():

            # Primer respaldo: PostgreSQL.
            # El bloqueo ya está adquirido, por eso no se solicita
            # una segunda adquisición dentro del servicio.
            respaldo_postgres = ejecutar_respaldo_postgres(
                db=db,
                equipo_id=equipo_id,
                servidor_id=servidor_id,
                bloqueo_adquirido=True
            )

            # Segundo respaldo: archivos críticos de la aplicación.
            # Se intenta incluso si PostgreSQL devuelve Fallido.
            respaldo_archivos = registrar_respaldo_archivos(
                db=db,
                equipo_id=equipo_id,
                servidor_id=servidor_id
            )

    except RespaldoEnEjecucion as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail=(
                "Ocurrió un error al ejecutar o registrar "
                "los respaldos de la aplicación."
            )
        )

    exitoso_completo = (
        respaldo_postgres.resultado == "Exitoso"
        and respaldo_archivos.resultado == "Exitoso"
    )

    # Conservamos los campos originales del respaldo PostgreSQL
    # para no romper el consumo actual del frontend.
    return {
        "mensaje": (
            "Los dos respaldos se generaron correctamente."
            if exitoso_completo
            else "La operación terminó, pero uno o ambos respaldos fallaron."
        ),
        "exitoso_completo": exitoso_completo,

        # Campos originales: representan el respaldo PostgreSQL.
        "id": respaldo_postgres.id,
        "equipo_id": respaldo_postgres.equipo_id,
        "servidor_id": respaldo_postgres.servidor_id,
        "fecha_hora": respaldo_postgres.fecha_hora,
        "tipo_respaldo": respaldo_postgres.tipo_respaldo,
        "tamanio_mb": respaldo_postgres.tamanio_mb,
        "resultado": respaldo_postgres.resultado,
        "dispositivo_externo": respaldo_postgres.dispositivo_externo,
        "ruta_destino": respaldo_postgres.ruta_destino,
        "detalles_error": respaldo_postgres.detalles_error,

        # Información del respaldo ZIP de archivos.
        "respaldo_archivos": {
            "id": respaldo_archivos.id,
            "equipo_id": respaldo_archivos.equipo_id,
            "servidor_id": respaldo_archivos.servidor_id,
            "fecha_hora": respaldo_archivos.fecha_hora,
            "tipo_respaldo": respaldo_archivos.tipo_respaldo,
            "tamanio_mb": respaldo_archivos.tamanio_mb,
            "resultado": respaldo_archivos.resultado,
            "dispositivo_externo": respaldo_archivos.dispositivo_externo,
            "ruta_destino": respaldo_archivos.ruta_destino,
            "detalles_error": respaldo_archivos.detalles_error,
        }
    }

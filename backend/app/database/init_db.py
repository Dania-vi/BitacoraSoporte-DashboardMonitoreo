
# ============================================================
# INICIALIZACIÓN DE LA BASE DE DATOS
# ============================================================

from app.database.base import Base
from app.database.connection import engine


# ============================================================
# IMPORTACIÓN DE MODELOS
# ============================================================
# Es necesario importar los modelos antes de ejecutar
# create_all(), para que SQLAlchemy conozca las tablas
# que debe crear en PostgreSQL.

from app.models.sucursal import Sucursal
from app.models.equipo import Equipo
from app.models.tecnico import Tecnico
from app.models.mantenimiento import Mantenimiento
from app.models.servidor import Servidor
from app.models.metrica_servidor import MetricaServidor
from app.models.respaldo import Respaldo
from app.models.alerta import Alerta
from app.models.historial import Historial

# Nuevo modelo para controlar los ciclos de respaldo automático.
from app.models.ciclo_respaldo import CicloRespaldo


# ============================================================
# FUNCIÓN DE INICIALIZACIÓN
# ============================================================

def init_db():

    # SQLAlchemy revisa los modelos registrados en Base.metadata
    # y crea las tablas que todavía no existen en PostgreSQL.
    Base.metadata.create_all(bind=engine)

    print("Tablas creadas correctamente")


# ============================================================
# EJECUCIÓN DEL ARCHIVO
# ============================================================

# Ejecuta la inicialización únicamente cuando este archivo
# se ejecuta directamente como módulo o programa.
if __name__ == "__main__":
    init_db()

# Centraliza la importacion de todos los modelos del sistema.
# Esto permite que SQLAlchemy registre sus tablas y llaves foraneas.

from app.models.sucursal import Sucursal
from app.models.equipo import Equipo
from app.models.tecnico import Tecnico
from app.models.servidor import Servidor
from app.models.metrica_servidor import MetricaServidor
from app.models.respaldo import Respaldo
from app.models.alerta import Alerta
from app.models.mantenimiento import Mantenimiento
from app.models.historial import Historial

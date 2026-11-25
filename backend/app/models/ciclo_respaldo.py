
# ============================================================
# MODELO DE CICLOS DE RESPALDO AUTOMÁTICO
# ============================================================

from datetime import datetime, date

from sqlalchemy import (
    Date,
    DateTime,
    Integer,
    String,
    Text,
    ForeignKey
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


# Representa el control de cada ciclo de respaldo automático.
# La tabla permite conservar el estado de los intentos aunque
# el servidor o el programador se reinicien.
class CicloRespaldo(Base):

    # Nombre de la tabla en PostgreSQL.
    __tablename__ = "ciclos_respaldos"

    # Identificador único del registro.
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    # Fecha a la que corresponde el ciclo de respaldo.
    # Solo puede existir un ciclo por fecha.
    fecha_ciclo: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        unique=True
    )

    # Cantidad de intentos realizados durante el ciclo.
    intentos_realizados: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    # Estado actual del ciclo:
    # Pendiente, En_proceso, Exitoso o Agotado.
    estado: Mapped[str] = mapped_column(
        String(20),
        default="Pendiente",
        nullable=False
    )

    # Fecha y hora en que comenzó el último intento.
    fecha_inicio: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # Fecha y hora en que terminó el último intento.
    fecha_fin: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # Fecha y hora programadas para el siguiente intento.
    proxima_ejecucion: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # Relación con el registro del respaldo generado.
    # Puede permanecer vacío si el respaldo todavía no existe.
    respaldo_id: Mapped[int | None] = mapped_column(
        ForeignKey("respaldos.id"),
        nullable=True
    )

    # Guarda el último error ocurrido durante el ciclo.
    ultimo_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Registra cuándo se actualizó por última vez el ciclo.
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.now,
        onupdate=datetime.now,
        nullable=False
    )

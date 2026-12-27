"""Base de datos del panel: modelos de SQLAlchemy 2.0.

Tablas:
    jugadores        un jugador por nombre de Catapult
    importaciones    cada CTR subido (su huella evita importarlo dos veces)
    sesiones         una por fecha y hora, con su MD y su tipo
    metricas_sesion  una fila por jugador y sesión (la fila «Session» del CTR)

Especificación: tests/test_db.py
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Engine,
    ForeignKey,
    Index,
    UniqueConstraint,
    create_engine,
    event,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Clase de la que heredan todos los modelos. No hace falta poner nada dentro."""


class Jugador(Base):
    """Un jugador, identificado por su nombre en Catapult.

    Attributes:
        id: Clave primaria.
        nombre_catapult: Nombre tal como lo escribe Catapult (bien formateado). Único.
        alias: Nombre que se muestra en el panel.
        dorsal: Dorsal, si se conoce.
        posicion: Posición, si se conoce.
        activo: False si está dado de baja (no sale en el semáforo).
        metricas: Sus filas de metricas_sesion.
    """

    __tablename__ = "jugadores"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre_catapult: Mapped[str] = mapped_column(unique=True)
    alias: Mapped[str]
    dorsal: Mapped[int | None]
    posicion: Mapped[str | None]
    activo: Mapped[bool] = mapped_column(default=True)
    metricas: Mapped[list[MetricasSesion]] = relationship(back_populates="jugador")

class Importacion(Base):
    """Un CTR subido.

    Attributes:
        id: Clave primaria.
        archivo: Nombre del archivo.
        huella: SHA-256 del contenido. Única: evita importar dos veces el mismo archivo.
        n_filas: Filas leídas del CSV.
        importada_en: Fecha y hora de la importación (la pone la base de datos).
        sesiones: Sesiones creadas por esta importación.
    """

    __tablename__ = "importaciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    archivo: Mapped[str]
    huella: Mapped[str] = mapped_column(unique=True)
    n_filas: Mapped[int | None]
    importada_en: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    sesiones: Mapped[list[Sesion]] = relationship(back_populates="importacion")


class Sesion(Base):
    """Una sesión, identificada por su fecha y hora (únicas juntas).

    Attributes:
        id: Clave primaria.
        fecha: Día de la sesión.
        hora: Hora de inicio (``HH:MM``) o ``única`` si el CTR no la trae.
        md: Día del microciclo (p. ej. ``MD-1``), si viene.
        tipo: Tipo de sesión (``entreno``, ``partido``…).
        importacion_id: Importación que la creó.
        importacion: Esa importación.
        metricas: Sus filas de metricas_sesion.
    """

    __tablename__ = "sesiones"

    __table_args__ = (UniqueConstraint("fecha", "hora"),)
    id: Mapped[int] = mapped_column(primary_key=True)

    fecha: Mapped[date] = mapped_column(index=True)
    hora: Mapped[str]
    md: Mapped[str | None]
    tipo: Mapped[str] = mapped_column(default="entreno")
    importacion_id: Mapped[int] = mapped_column(ForeignKey("importaciones.id"))
    importacion: Mapped[Importacion] = relationship(back_populates="sesiones")
    metricas: Mapped[list[MetricasSesion]] = relationship(back_populates="sesion")

class MetricasSesion(Base):
    """Las métricas de un jugador en una sesión (la fila «Session» del CTR).

    Las unidades son las del formato interno: metros, minutos y km/h. Las métricas que no
    vienen en el CTR quedan a NULL.

    Attributes:
        id: Clave primaria.
        jugador_id: Jugador.
        sesion_id: Sesión. Junto con ``jugador_id``, única.
        participacion: Participación según Catapult, si viene.
        duracion_min: Duración en minutos.
        distancia_m: Distancia total en metros.
        player_load: Player Load (unidades arbitrarias de Catapult).
        hsr_m: Distancia a alta velocidad (HSR) en metros.
        hsr_esfuerzos: Número de esfuerzos HSR.
        hi_m: Distancia a alta intensidad en metros.
        hmld_m: High Metabolic Load Distance en metros.
        sprint_m: Distancia en sprint en metros.
        sprints: Número de sprints.
        aceleraciones: Número de aceleraciones.
        deceleraciones: Número de deceleraciones.
        impactos: Número de impactos.
        vel_max_kmh: Velocidad máxima en km/h.
        vel_max_pct: Velocidad máxima en % del perfil del jugador.
        crudo: La fila original del CTR, entera, tal como venía.
        jugador: El jugador.
        sesion: La sesión.
    """

    __tablename__ = "metricas_sesion"

    __table_args__ = (
        UniqueConstraint("jugador_id", "sesion_id"),
        Index("ix_metricas_jugador", "jugador_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    jugador_id: Mapped[int] = mapped_column(ForeignKey("jugadores.id"))
    sesion_id: Mapped[int] = mapped_column(ForeignKey("sesiones.id"))
    participacion: Mapped[str | None]

    duracion_min: Mapped[float | None]
    distancia_m: Mapped[float | None]
    player_load: Mapped[float | None]
    hsr_m: Mapped[float | None]
    hsr_esfuerzos: Mapped[float | None]
    hi_m: Mapped[float | None]
    hmld_m: Mapped[float | None]
    sprint_m: Mapped[float | None]
    sprints: Mapped[float | None]
    aceleraciones: Mapped[float | None]
    deceleraciones: Mapped[float | None]
    impactos: Mapped[float | None]
    vel_max_kmh: Mapped[float | None]
    vel_max_pct: Mapped[float | None]

    crudo: Mapped[dict | None] = mapped_column(JSON)

    jugador: Mapped[Jugador] = relationship(back_populates="metricas")
    sesion: Mapped[Sesion] = relationship(back_populates="metricas")

# ---------------------------------------------------------------------
# motor y tablas
# ---------------------------------------------------------------------
def crear_motor(url: str) -> Engine:
    """Crea el motor de SQLAlchemy. En SQLite, activa las claves foráneas en cada conexión.

    Args:
        url: URL de la base de datos, p. ej. ``'sqlite:///panel.sqlite'`` o ``'sqlite:///:memory:'``.

    Returns:
        El motor.
    """
    motor = create_engine(url)

    if url.startswith("sqlite"):
        @event.listens_for(motor, "connect")
        def activar_claves_foraneas(conexion_dbapi, registro):
            # SQLite no comprueba las claves foráneas si no se le pide en cada conexión
            conexion_dbapi.execute("PRAGMA foreign_keys=ON")

    return motor


def crear_tablas(motor: Engine) -> None:
    """Crea las tablas que falten. Si ya existen, no hace nada.

    Args:
        motor: Motor de la base de datos.
    """
    Base.metadata.create_all(motor)

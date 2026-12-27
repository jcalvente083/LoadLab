"""Consultas a la base de datos que devuelven DataFrames para los cálculos.

Ejemplo::

    sesiones = cargar_sesiones(bd)          # una fila por jugador y sesión
    estado = estado_hoy(sesiones, config)   # calculos.py

Especificación: tests/test_consultas.py
"""

from __future__ import annotations

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from panel.db import Jugador, MetricasSesion, Sesion
from panel.guardar import METRICAS

# Las columnas del DataFrame, en este orden. «jugador» es el id (los alias se pueden repetir o cambiar);
# «sesion» es la hora. Son los nombres que espera calculos.py.
COLUMNAS = ["jugador", "alias", "fecha", "sesion", "md", "tipo", *METRICAS]


def cargar_sesiones(bd: Session, solo_activos: bool = True) -> pd.DataFrame:
    """Carga todas las métricas guardadas, con su sesión y su jugador, ordenadas por fecha y hora.

    Args:
        bd: Sesión de SQLAlchemy.
        solo_activos: Si es True, deja fuera a los jugadores dados de baja.

    Returns:
        Una fila por jugador y sesión, con las columnas de COLUMNAS (aunque no haya datos).
        ``fecha`` es de tipo fecha de pandas y ``jugador`` es el id del jugador (int64).
    """
    consulta = (
        select(MetricasSesion, Sesion, Jugador)
        .join(MetricasSesion.sesion)
        .join(MetricasSesion.jugador)
        .order_by(Sesion.fecha, Sesion.hora)
    )
    if solo_activos:
        consulta = consulta.where(Jugador.activo.is_(True))

    filas = []
    for metricas, sesion, jugador in bd.execute(consulta):
        fila = {
            "jugador": jugador.id,
            "alias": jugador.alias,
            "fecha": sesion.fecha,
            "sesion": sesion.hora,
            "md": sesion.md,
            "tipo": sesion.tipo,
            **{m: getattr(metricas, m) for m in METRICAS},
        }
        filas.append(fila)

    # columns=COLUMNAS: el DataFrame tiene sus columnas aunque esté vacío
    df = pd.DataFrame(filas, columns=COLUMNAS)
    df["fecha"] = pd.to_datetime(df["fecha"])  # date de Python → fecha de pandas
    df["jugador"] = df["jugador"].astype("int64")
    return df

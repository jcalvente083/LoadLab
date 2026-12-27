"""Especificación de la tarea 5a: src/panel/consultas.py

cargar_sesiones(bd) lee la base de datos y devuelve el DataFrame que esperan los cálculos.
    uv run pytest tests/test_consultas.py -v
"""
import pandas as pd
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from panel.consultas import COLUMNAS, cargar_sesiones
from panel.db import Jugador, crear_motor, crear_tablas
from panel.guardar import METRICAS, guardar_importacion
from panel.importador import importar_csv
from test_guardar import ctr_sesion


@pytest.fixture
def bd():
    motor = crear_motor("sqlite:///:memory:")
    crear_tablas(motor)
    with Session(motor) as s:
        yield s


def guardar(bd, nombres, fecha="14/12/2026", md="MD+1"):
    guardar_importacion(bd, importar_csv(ctr_sesion(nombres, fecha=fecha, md=md), alias={}), f"{fecha}.csv")


def test_sin_datos_devuelve_un_dataframe_vacio_con_sus_columnas(bd):
    df = cargar_sesiones(bd)
    assert df.empty
    assert list(df.columns) == COLUMNAS


def test_columnas_y_tipos(bd):
    guardar(bd, ["Juan Pérez", "Ana García"])
    df = cargar_sesiones(bd)
    assert list(df.columns) == COLUMNAS
    assert COLUMNAS[:6] == ["jugador", "alias", "fecha", "sesion", "md", "tipo"]
    assert set(METRICAS) <= set(COLUMNAS)
    assert len(df) == 2
    assert pd.api.types.is_datetime64_any_dtype(df["fecha"])     # los cálculos necesitan fechas de pandas
    assert pd.api.types.is_integer_dtype(df["jugador"])           # «jugador» es el id (los alias pueden repetirse)
    assert set(df["alias"]) == {"Pérez", "García"}
    assert set(df["sesion"]) == {"08:35"}
    assert df["distancia_m"].iloc[0] == pytest.approx(4800)


def test_ordenado_por_fecha_y_hora(bd):
    guardar(bd, ["Juan Pérez"], fecha="16/12/2026")
    guardar(bd, ["Juan Pérez"], fecha="14/12/2026")
    df = cargar_sesiones(bd)
    assert list(df["fecha"].dt.day) == [14, 16]


def test_los_jugadores_inactivos_no_salen_salvo_que_se_pida(bd):
    guardar(bd, ["Juan Pérez", "Ana García"])
    bd.scalar(select(Jugador).where(Jugador.alias == "García")).activo = False
    bd.commit()
    assert set(cargar_sesiones(bd)["alias"]) == {"Pérez"}
    assert set(cargar_sesiones(bd, solo_activos=False)["alias"]) == {"Pérez", "García"}
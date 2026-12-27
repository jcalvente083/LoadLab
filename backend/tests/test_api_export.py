"""Especificación de la tarea 8: GET /export.xlsx en src/panel/api.py

    uv add openpyxl
    uv run pytest tests/test_api_export.py -v
"""
import io
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from test_api import cliente  # noqa: F401

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def cliente_con_6_semanas(cliente, carpeta_sintetica: Path):
    archivos = [("archivos", (a.name, a.read_bytes(), "text/csv")) for a in sorted(carpeta_sintetica.glob("*.csv"))]
    assert cliente.post("/importar/varios", files=archivos).status_code == 200
    return cliente


def leer_excel(respuesta) -> dict[str, pd.DataFrame]:
    """Todas las hojas del Excel descargado → {nombre de hoja: DataFrame}."""
    return pd.read_excel(io.BytesIO(respuesta.content), sheet_name=None)


def test_se_descarga_como_archivo_excel(cliente):
    r = cliente.get("/export.xlsx")
    assert r.status_code == 200
    assert r.headers["content-type"] == XLSX
    assert r.headers["content-disposition"].startswith('attachment; filename="loadlab_')
    assert r.headers["content-disposition"].endswith('.xlsx"')


def test_sin_datos_el_excel_tiene_sus_hojas_con_cabeceras(cliente):
    hojas = leer_excel(cliente.get("/export.xlsx"))
    assert list(hojas) == ["Sesiones", "Hoy", "Jugadores"]
    assert hojas["Sesiones"].empty and "Fecha" in hojas["Sesiones"].columns


def test_hoja_sesiones(cliente_con_6_semanas):
    sesiones = leer_excel(cliente_con_6_semanas.get("/export.xlsx"))["Sesiones"]
    assert len(sesiones) == 774                               # una fila por jugador y sesión
    assert list(sesiones.columns[:5]) == ["Fecha", "Hora", "MD", "Tipo", "Jugador"]
    assert {"Distancia (m)", "Player Load", "HSR (m)", "Vel. máx. (km/h)"} <= set(sesiones.columns)
    assert sesiones["Fecha"].min().date() == date(2026, 11, 2)
    assert set(sesiones["Tipo"]) == {"entreno", "partido"}


def test_hoja_hoy(cliente_con_6_semanas):
    hoy = leer_excel(cliente_con_6_semanas.get("/export.xlsx"))["Hoy"]
    assert len(hoy) == 22
    assert list(hoy.columns) == ["Jugador", "Zona", "Agudo:crónico", "Carga hoy", "Aguda (7 d)", "Crónica (28 d)", "Alertas"]
    villar = hoy[hoy["Jugador"] == "Villar"].iloc[0]
    assert villar["Zona"] == "rojo" and villar["Agudo:crónico"] > 1.5
    assert "Agudo:crónico" in villar["Alertas"]                # las alertas, como texto


def test_hoja_jugadores(cliente_con_6_semanas):
    jugadores = leer_excel(cliente_con_6_semanas.get("/export.xlsx"))["Jugadores"]
    assert len(jugadores) == 22
    assert list(jugadores.columns) == ["Jugador", "Nombre en Catapult", "Dorsal", "Posición", "Activo"]


def test_filtrar_por_fechas(cliente_con_6_semanas):
    r = cliente_con_6_semanas.get("/export.xlsx", params={"desde": "2026-12-07", "hasta": "2026-12-13"})
    sesiones = leer_excel(r)["Sesiones"]
    assert sesiones["Fecha"].min().date() >= date(2026, 12, 7)
    assert sesiones["Fecha"].max().date() == date(2026, 12, 13)
    assert len(sesiones) < 774
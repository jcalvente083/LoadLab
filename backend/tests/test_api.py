"""Especificación de la tarea 3: src/panel/api.py

    uv add fastapi python-multipart uvicorn
    uv add --dev httpx
    uv run pytest tests/test_api.py -v
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from conftest import ctr
from panel.api import app, obtener_bd
from panel.db import crear_motor, crear_tablas
from test_guardar import ctr_sesion


@pytest.fixture
def cliente(tmp_path):
    """Un cliente de la API con una base de datos nueva y vacía en cada test."""
    motor = crear_motor(f"sqlite:///{tmp_path / 'prueba.sqlite'}")
    crear_tablas(motor)

    def bd_de_prueba():
        with Session(motor) as bd:
            yield bd

    app.dependency_overrides[obtener_bd] = bd_de_prueba
    yield TestClient(app)
    app.dependency_overrides.clear()


def subir(cliente, contenido: bytes, nombre="ctr-report.csv"):
    return cliente.post("/importar", files={"archivo": (nombre, contenido, "text/csv")})


# --- 0. Calentamiento ------------------------------------------------------------

def test_salud(cliente):
    r = cliente.get("/salud")
    assert r.status_code == 200
    assert r.json() == {"estado": "ok"}


def test_la_documentacion_automatica_existe(cliente):
    assert cliente.get("/docs").status_code == 200


# --- 1. POST /importar -------------------------------------------------------------

def test_importar_un_ctr(cliente):
    r = subir(cliente, ctr_sesion(["Juan Pérez", "Ana García"]), "ctr-report-sesin-9.csv")
    assert r.status_code == 200
    datos = r.json()
    assert datos["archivo"] == "ctr-report-sesin-9.csv"
    assert datos["nueva"] is True
    assert (datos["sesiones_nuevas"], datos["jugadores_nuevos"], datos["filas_guardadas"]) == (1, 2, 2)
    assert isinstance(datos["importacion_id"], int)
    assert isinstance(datos["avisos"], list)


def test_importar_el_mismo_archivo_dos_veces(cliente):
    contenido = ctr_sesion(["Juan Pérez"])
    subir(cliente, contenido)
    r = subir(cliente, contenido)
    assert r.status_code == 200
    assert r.json()["nueva"] is False
    assert r.json()["filas_guardadas"] == 0


def test_los_avisos_del_importador_llegan_al_usuario(cliente):
    sin_velocidad = ["Player Name", "Period Name", "Period Number", "Duration", "Distance"]
    r = subir(cliente, ctr([["Juan Pérez", "Session", 0, "01:00:00", "4000"]], columnas=sin_velocidad))
    assert r.status_code == 200
    assert any("Max Velocity" in a for a in r.json()["avisos"])


def test_un_archivo_que_no_es_un_ctr_da_422_con_explicacion(cliente):
    r = subir(cliente, b"esto,no,es,un,ctr\n1,2,3,4,5\n", "lista_compra.csv")
    assert r.status_code == 422
    assert "Faltan columnas obligatorias" in r.json()["detail"]


# --- 2. GET /sesiones --------------------------------------------------------------

def test_sin_sesiones_devuelve_lista_vacia(cliente):
    r = cliente.get("/sesiones")
    assert r.status_code == 200
    assert r.json() == []


def test_listar_sesiones_de_la_mas_reciente_a_la_mas_antigua(cliente):
    subir(cliente, ctr_sesion(["Juan Pérez", "Ana García"], fecha="14/12/2026", md="MD+1"), "a.csv")
    subir(cliente, ctr_sesion(["Juan Pérez"], fecha="13/12/2026", hora="12:00:00", md="MD"), "b.csv")
    sesiones = cliente.get("/sesiones").json()

    assert [s["fecha"] for s in sesiones] == ["2026-12-14", "2026-12-13"]
    primera = sesiones[0]
    assert set(primera) == {"id", "fecha", "hora", "md", "tipo", "jugadores"}
    assert (primera["hora"], primera["md"], primera["tipo"], primera["jugadores"]) == ("08:35", "MD+1", "entreno", 2)
    assert (sesiones[1]["md"], sesiones[1]["tipo"], sesiones[1]["jugadores"]) == ("MD", "partido", 1)

def test_cors_permite_el_frontend_de_desarrollo(cliente):
    r = cliente.options(
        "/hoy",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_no_permite_otras_webs(cliente):
    r = cliente.options(
        "/hoy",
        headers={"Origin": "https://web-cualquiera.com", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in r.headers

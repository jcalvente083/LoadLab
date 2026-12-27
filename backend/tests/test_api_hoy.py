"""Especificación de la tarea 5b: GET /hoy en src/panel/api.py

    uv run pytest tests/test_api_hoy.py -v
"""
import math
from pathlib import Path

import pytest

from test_api import cliente, subir  # noqa: F401
from test_guardar import ctr_sesion


@pytest.fixture
def cliente_con_6_semanas(cliente, carpeta_sintetica: Path):
    for archivo in sorted(carpeta_sintetica.glob("*.csv")):
        assert subir(cliente, archivo.read_bytes(), archivo.name).status_code == 200
    return cliente


def por_alias(hoy):
    return {j["alias"]: j for j in hoy["jugadores"]}


def test_sin_datos(cliente):
    r = cliente.get("/hoy")
    assert r.status_code == 200
    assert r.json() == {"fecha": None, "jugadores": []}


def test_semaforo_con_seis_semanas(cliente_con_6_semanas):
    hoy = cliente_con_6_semanas.get("/hoy").json()
    assert hoy["fecha"] == "2026-12-13"                       # el último día con datos
    assert len(hoy["jugadores"]) == 22
    primero = hoy["jugadores"][0]
    assert set(primero) == {"jugador_id", "alias", "zona", "acwr", "carga_hoy", "aguda", "cronica", "alertas"}
    assert primero["zona"] == "rojo"                          # los rojos, arriba

    j = por_alias(hoy)
    assert j["Villar"]["zona"] == "rojo" and j["Villar"]["acwr"] > 1.5
    assert j["Carmona"]["zona"] == "ambar" and j["Carmona"]["acwr"] < 0.8


def test_las_alertas_llevan_su_origen(cliente_con_6_semanas):
    j = por_alias(cliente_con_6_semanas.get("/hoy").json())
    alerta_villar = j["Villar"]["alertas"][0]
    assert set(alerta_villar) == {"origen", "tipo", "nivel", "texto"}
    assert (alerta_villar["origen"], alerta_villar["nivel"]) == ("regla", "alta")
    assert any(a["tipo"] == "pico" and "HSR" in a["texto"] for a in j["Aranda"]["alertas"])
    assert j["Lagos"]["alertas"] == [] or all(a["origen"] == "regla" for a in j["Lagos"]["alertas"])


def test_los_numeros_vienen_redondeados_y_sin_nan(cliente_con_6_semanas):
    for jugador in cliente_con_6_semanas.get("/hoy").json()["jugadores"]:
        for campo in ("acwr", "carga_hoy", "aguda", "cronica"):
            v = jugador[campo]
            assert v is None or (isinstance(v, float | int) and not math.isnan(v) and round(v, 2) == v)


def test_sin_historico_suficiente_sale_sin_datos(cliente):
    subir(cliente, ctr_sesion(["Juan Pérez"]))
    jugador = cliente.get("/hoy").json()["jugadores"][0]
    assert (jugador["zona"], jugador["acwr"], jugador["alias"]) == ("sin_datos", None, "Pérez")


def test_el_alias_y_la_baja_se_reflejan(cliente_con_6_semanas):
    c = cliente_con_6_semanas
    aranda = next(j for j in c.get("/jugadores").json() if j["alias"] == "Aranda")
    villar = next(j for j in c.get("/jugadores").json() if j["alias"] == "Villar")
    c.put(f"/jugadores/{aranda['id']}", json={"alias": "Samu"})
    c.put(f"/jugadores/{villar['id']}", json={"activo": False})
    j = por_alias(c.get("/hoy").json())
    assert "Samu" in j and "Aranda" not in j
    assert "Villar" not in j
"""Especificación de la tarea 7: GET /jugadores/{id}/evolucion en src/panel/api.py

    uv run pytest tests/test_api_evolucion.py -v
"""
import math
from datetime import date, timedelta
from pathlib import Path

import pytest

from test_api import cliente, subir  # noqa: F401


@pytest.fixture
def cliente_con_6_semanas(cliente, carpeta_sintetica: Path):
    archivos = [("archivos", (a.name, a.read_bytes(), "text/csv")) for a in sorted(carpeta_sintetica.glob("*.csv"))]
    assert cliente.post("/importar/varios", files=archivos).status_code == 200
    return cliente


def id_de(cliente, alias):
    return next(j["id"] for j in cliente.get("/jugadores").json() if j["alias"] == alias)


def test_jugador_que_no_existe_da_404(cliente):
    r = cliente.get("/jugadores/999/evolucion")
    assert r.status_code == 404
    assert r.json()["detail"] == "Jugador no encontrado"


def test_estructura_y_ultimos_42_dias_por_defecto(cliente_con_6_semanas):
    c = cliente_con_6_semanas
    r = c.get(f"/jugadores/{id_de(c, 'Villar')}/evolucion")
    assert r.status_code == 200
    datos = r.json()
    assert set(datos) == {"jugador_id", "alias", "metrica", "dias"}
    assert (datos["alias"], datos["metrica"]) == ("Villar", "player_load")
    dias = datos["dias"]
    assert len(dias) == 42
    assert set(dias[0]) == {"fecha", "carga", "aguda", "cronica", "acwr", "zona", "md"}
    # días seguidos, del más antiguo al más reciente, terminando en el último día con datos
    fechas = [date.fromisoformat(d["fecha"]) for d in dias]
    assert fechas[-1] == date(2026, 12, 13)
    assert all(b - a == timedelta(days=1) for a, b in zip(fechas, fechas[1:]))


def test_el_ultimo_dia_coincide_con_el_semaforo(cliente_con_6_semanas):
    c = cliente_con_6_semanas
    villar = next(j for j in c.get("/hoy").json()["jugadores"] if j["alias"] == "Villar")
    ultimo = c.get(f"/jugadores/{villar['jugador_id']}/evolucion").json()["dias"][-1]
    assert (ultimo["acwr"], ultimo["zona"], ultimo["carga"]) == (villar["acwr"], "rojo", villar["carga_hoy"])


def test_dias_sin_sesion_y_dias_de_partido(cliente_con_6_semanas):
    c = cliente_con_6_semanas
    dias = {d["fecha"]: d for d in c.get(f"/jugadores/{id_de(c, 'Aranda')}/evolucion").json()["dias"]}
    assert dias["2026-12-13"]["md"] == "MD"                   # domingo: partido
    assert (dias["2026-12-08"]["carga"], dias["2026-12-08"]["md"]) == (0, None)   # martes: libre


def test_al_principio_no_hay_agudo_cronico(cliente_con_6_semanas):
    """Sin 21 días de histórico (minimo_dias_cronica) no se calcula: null y «sin_datos»."""
    c = cliente_con_6_semanas
    dias = c.get(f"/jugadores/{id_de(c, 'Aranda')}/evolucion").json()["dias"]
    assert (dias[0]["acwr"], dias[0]["zona"]) == (None, "sin_datos")
    assert dias[-1]["acwr"] is not None


def test_numeros_redondeados_y_sin_nan(cliente_con_6_semanas):
    c = cliente_con_6_semanas
    for d in c.get(f"/jugadores/{id_de(c, 'Carmona')}/evolucion").json()["dias"]:
        for campo in ("carga", "aguda", "cronica", "acwr"):
            v = d[campo]
            assert v is None or (not math.isnan(v) and round(v, 2) == v)


def test_parametro_dias(cliente_con_6_semanas):
    c = cliente_con_6_semanas
    url = f"/jugadores/{id_de(c, 'Aranda')}/evolucion"
    assert len(c.get(url, params={"dias": 14}).json()["dias"]) == 14
    assert c.get(url, params={"dias": 3}).status_code == 422       # mínimo 7
    assert c.get(url, params={"dias": 1000}).status_code == 422    # máximo 365
    assert len(c.get(url, params={"dias": 365}).json()["dias"]) == 42   # no hay más días que los que hay


def test_un_jugador_dado_de_baja_conserva_su_evolucion(cliente_con_6_semanas):
    c = cliente_con_6_semanas
    villar = id_de(c, "Villar")
    c.put(f"/jugadores/{villar}", json={"activo": False})
    assert len(c.get(f"/jugadores/{villar}/evolucion").json()["dias"]) == 42
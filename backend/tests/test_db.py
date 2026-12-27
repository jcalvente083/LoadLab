"""Especificación de la tarea 1: src/panel/db.py

Estos tests describen lo que tiene que hacer db.py. Escribe el código hasta que pasen:
    uv add sqlalchemy
    uv run pytest tests/test_db.py -v
"""
from datetime import date

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from panel.db import Importacion, Jugador, MetricasSesion, Sesion, crear_motor, crear_tablas

METRICAS = {"duracion_min", "distancia_m", "player_load", "hsr_m", "hsr_esfuerzos", "hi_m", "hmld_m",
            "sprint_m", "sprints", "aceleraciones", "deceleraciones", "impactos", "vel_max_kmh", "vel_max_pct"}


@pytest.fixture
def motor():
    m = crear_motor("sqlite:///:memory:")
    crear_tablas(m)
    return m


@pytest.fixture
def bd(motor):
    with Session(motor) as s:
        yield s


def una_importacion(bd, huella="abc123"):
    imp = Importacion(archivo="ctr-report.csv", huella=huella, n_filas=27)
    bd.add(imp)
    bd.flush()
    return imp


def una_sesion(bd, imp, fecha=date(2026, 12, 14), hora="08:35", md="MD+1"):
    s = Sesion(fecha=fecha, hora=hora, md=md, importacion_id=imp.id)
    bd.add(s)
    bd.flush()
    return s


def un_jugador(bd, nombre="Juan Pérez", alias="Pérez"):
    j = Jugador(nombre_catapult=nombre, alias=alias)
    bd.add(j)
    bd.flush()
    return j


# --- 1. Estructura ----------------------------------------------------------

def test_crea_las_cuatro_tablas(motor):
    assert set(inspect(motor).get_table_names()) >= {"jugadores", "sesiones", "metricas_sesion", "importaciones"}


def test_metricas_sesion_tiene_una_columna_por_metrica_y_el_crudo(motor):
    columnas = {c["name"] for c in inspect(motor).get_columns("metricas_sesion")}
    assert METRICAS <= columnas
    assert {"id", "jugador_id", "sesion_id", "participacion", "crudo"} <= columnas


def test_hay_indice_por_fecha_en_sesiones(motor):
    indices = inspect(motor).get_indexes("sesiones")
    assert any(i["column_names"] == ["fecha"] for i in indices)


def test_hay_indice_por_jugador_en_metricas(motor):
    indices = inspect(motor).get_indexes("metricas_sesion")
    assert any(i["column_names"][0] == "jugador_id" for i in indices)


# --- 2. Valores por defecto ----------------------------------------------------

def test_valores_por_defecto(bd):
    imp = una_importacion(bd)
    j = un_jugador(bd)
    s = una_sesion(bd, imp)
    assert j.activo is True
    assert s.tipo == "entreno"
    assert imp.importada_en is not None          # fecha y hora de la importación


# --- 3. Integridad: nada duplicado -------------------------------------------

def test_no_puede_haber_dos_jugadores_con_el_mismo_nombre_de_catapult(bd):
    un_jugador(bd)
    with pytest.raises(IntegrityError):
        un_jugador(bd, alias="Otro")


def test_no_se_puede_importar_dos_veces_el_mismo_archivo(bd):
    una_importacion(bd, "abc123")
    with pytest.raises(IntegrityError):
        una_importacion(bd, "abc123")


def test_no_puede_haber_dos_sesiones_el_mismo_dia_a_la_misma_hora(bd):
    imp = una_importacion(bd)
    una_sesion(bd, imp)
    with pytest.raises(IntegrityError):
        una_sesion(bd, imp, md="MD+2")


def test_dos_sesiones_el_mismo_dia_a_distinta_hora_si(bd):
    imp = una_importacion(bd)
    una_sesion(bd, imp, hora="08:35")
    una_sesion(bd, imp, hora="18:00")
    assert bd.scalar(select(Sesion).where(Sesion.hora == "18:00")) is not None


def test_un_jugador_solo_tiene_una_fila_de_metricas_por_sesion(bd):
    imp = una_importacion(bd)
    j, s = un_jugador(bd), una_sesion(bd, imp)
    bd.add(MetricasSesion(jugador_id=j.id, sesion_id=s.id, distancia_m=4550.7))
    bd.flush()
    bd.add(MetricasSesion(jugador_id=j.id, sesion_id=s.id, distancia_m=1.0))
    with pytest.raises(IntegrityError):
        bd.flush()


def test_las_claves_foraneas_se_respetan(bd):
    """En SQLite hay que activarlas a mano (PRAGMA foreign_keys=ON) al conectar."""
    bd.add(MetricasSesion(jugador_id=999, sesion_id=999, distancia_m=1.0))
    with pytest.raises(IntegrityError):
        bd.flush()


# --- 4. Datos y relaciones -------------------------------------------------------

def test_el_crudo_guarda_la_fila_original_del_ctr(bd):
    imp = una_importacion(bd)
    j, s = un_jugador(bd), una_sesion(bd, imp)
    fila = {"Player Name": "Juan Pérez", "Period Name": "Session", "Impacts": "12", "Work/Rest Ratio": "0.85"}
    bd.add(MetricasSesion(jugador_id=j.id, sesion_id=s.id, crudo=fila))
    bd.commit()
    bd.expire_all()
    guardado = bd.scalar(select(MetricasSesion))
    assert guardado.crudo == fila                 # se recupera como diccionario, con tildes


def test_relaciones_entre_tablas(bd):
    imp = una_importacion(bd)
    j, s = un_jugador(bd), una_sesion(bd, imp)
    bd.add(MetricasSesion(jugador_id=j.id, sesion_id=s.id, distancia_m=4550.7, player_load=480.2))
    bd.commit()
    assert j.metricas[0].sesion.md == "MD+1"
    assert s.metricas[0].jugador.alias == "Pérez"
    assert s.importacion.archivo == "ctr-report.csv"
    assert imp.sesiones[0].fecha == date(2026, 12, 14)


def test_crear_tablas_dos_veces_no_falla(motor):
    crear_tablas(motor)                           # p. ej. al reiniciar la API
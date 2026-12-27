"""Especificación de la tarea 2: src/panel/guardar.py

guardar_importacion(bd, resultado, archivo) pasa lo que devuelve el importador a la base de datos.
    uv run pytest tests/test_guardar.py -v
"""
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from conftest import INFO, ctr
from panel.db import Importacion, Jugador, MetricasSesion, Sesion, crear_motor, crear_tablas
from panel.guardar import ResumenGuardado, guardar_importacion
from panel.importador import importar_csv
from panel.nombres import clave_nombre


@pytest.fixture
def bd():
    motor = crear_motor("sqlite:///:memory:")
    crear_tablas(motor)
    with Session(motor) as s:
        yield s


def contar(bd, modelo) -> int:
    return bd.scalar(select(func.count()).select_from(modelo))


def fila(nombre, periodo="Session", n=0, dur="01:11:00", dist="4800", md="MD+1"):
    return [nombre, periodo, n, dur, dist, "480.2", "29.5", "310", "45", "3", "12", "14", md, "Full"]


def ctr_sesion(nombres, fecha="14/12/2026", hora="08:35:00", md="MD+1", extra=""):
    """Un CTR como el real: por jugador, la fila «Session» y un periodo."""
    info = [(k, fecha if k == "Date:" else hora if k == "Start Time:" else v) for k, v in INFO]
    filas = []
    for n in nombres:
        filas += [fila(n, md=md), fila(n, "Auto Created Period", 1, md=md)]
    return ctr(filas, info=info) + extra.encode()


def importar(contenido, alias=None):
    return importar_csv(contenido, alias=alias or {})


# --- 1. Lo básico --------------------------------------------------------------

def test_guarda_importacion_sesion_jugadores_y_metricas(bd):
    res = importar(ctr_sesion(["Juan Pérez", "Ana García"]))
    resumen = guardar_importacion(bd, res, "ctr-report-sesin-9.csv")

    assert isinstance(resumen, ResumenGuardado)
    assert resumen.nueva is True
    assert (resumen.sesiones_nuevas, resumen.jugadores_nuevos, resumen.filas_guardadas) == (1, 2, 2)
    assert (contar(bd, Importacion), contar(bd, Sesion), contar(bd, Jugador), contar(bd, MetricasSesion)) == (1, 1, 2, 2)

    imp = bd.scalar(select(Importacion))
    assert (imp.archivo, imp.huella, imp.n_filas) == ("ctr-report-sesin-9.csv", res.huella, 4)
    assert resumen.importacion_id == imp.id


def test_la_sesion_lleva_fecha_hora_md_y_tipo(bd):
    guardar_importacion(bd, importar(ctr_sesion(["Juan Pérez"], md="MD")), "a.csv")
    s = bd.scalar(select(Sesion))
    assert (s.fecha, s.hora, s.md, s.tipo) == (date(2026, 12, 14), "08:35", "MD", "partido")


def test_las_metricas_son_las_de_la_fila_session(bd):
    guardar_importacion(bd, importar(ctr_sesion(["Juan Pérez"])), "a.csv")
    m = bd.scalar(select(MetricasSesion))
    assert m.duracion_min == pytest.approx(71)
    assert m.distancia_m == pytest.approx(4800)
    assert m.player_load == pytest.approx(480.2)
    assert m.participacion == "Full"
    assert m.crudo["Period Name"] == "Session"          # la fila original, entera
    assert m.crudo["Player Name"] == "Juan Pérez"


def test_un_valor_vacio_se_guarda_como_nulo_no_como_nan(bd):
    filas = [fila("Juan Pérez")]
    filas[0][6] = ""                                       # Max Velocity vacía
    guardar_importacion(bd, importar(ctr(filas)), "a.csv")
    assert bd.scalar(select(MetricasSesion)).vel_max_kmh is None


# --- 2. Nada duplicado --------------------------------------------------------

def test_el_mismo_archivo_dos_veces_no_duplica_nada(bd):
    contenido = ctr_sesion(["Juan Pérez", "Ana García"])
    guardar_importacion(bd, importar(contenido), "a.csv")
    otra_vez = guardar_importacion(bd, importar(contenido), "a (copia).csv")

    assert otra_vez.nueva is False
    assert (otra_vez.sesiones_nuevas, otra_vez.jugadores_nuevos, otra_vez.filas_guardadas) == (0, 0, 0)
    assert otra_vez.importacion_id == bd.scalar(select(Importacion.id))
    assert (contar(bd, Importacion), contar(bd, Sesion), contar(bd, MetricasSesion)) == (1, 1, 2)


def test_la_misma_sesion_en_otro_archivo_no_se_duplica(bd):
    """Otro archivo (otra huella) con la misma fecha y hora: la sesión ya existe y se salta."""
    guardar_importacion(bd, importar(ctr_sesion(["Juan Pérez"])), "a.csv")
    r = guardar_importacion(bd, importar(ctr_sesion(["Juan Pérez"], extra="\n")), "b.csv")
    assert r.nueva is True                               # el archivo sí es nuevo…
    assert (r.sesiones_nuevas, r.sesiones_ya_existentes, r.filas_guardadas) == (0, 1, 0)   # …la sesión no
    assert (contar(bd, Sesion), contar(bd, MetricasSesion)) == (1, 1)


def test_el_jugador_se_reutiliza_aunque_catapult_lo_escriba_distinto(bd):
    guardar_importacion(bd, importar(ctr_sesion(["Juan Pérez"], fecha="14/12/2026")), "a.csv")
    r = guardar_importacion(bd, importar(ctr_sesion(["JUAN PEREZ"], fecha="16/12/2026")), "b.csv")
    assert r.jugadores_nuevos == 0
    assert contar(bd, Jugador) == 1
    assert len(bd.scalar(select(Jugador)).metricas) == 2


# --- 3. Alias ------------------------------------------------------------------

def test_jugador_nuevo_sin_alias_recibe_su_apellido(bd):
    guardar_importacion(bd, importar(ctr_sesion(["JOSÉ DE LA TORRE"])), "a.csv")
    j = bd.scalar(select(Jugador))
    assert (j.nombre_catapult, j.alias) == ("José de la Torre", "de la Torre")   # bien escrito


def test_jugador_nuevo_con_alias_del_archivo_de_jugadores(bd):
    res = importar(ctr_sesion(["Juan Pérez"]), alias={clave_nombre("Juan Pérez"): "Juanito"})
    guardar_importacion(bd, res, "a.csv")
    assert bd.scalar(select(Jugador)).alias == "Juanito"


def test_el_alias_de_un_jugador_existente_no_se_pisa(bd):
    """La base de datos manda: si alguien cambió el alias en la app, una importación no lo deshace."""
    guardar_importacion(bd, importar(ctr_sesion(["Juan Pérez"], fecha="14/12/2026")), "a.csv")
    bd.scalar(select(Jugador)).alias = "El Capi"
    bd.commit()
    guardar_importacion(bd, importar(ctr_sesion(["Juan Pérez"], fecha="16/12/2026")), "b.csv")
    assert bd.scalar(select(Jugador)).alias == "El Capi"


# --- 4. Todo o nada ----------------------------------------------------------------

def test_si_algo_falla_no_se_guarda_nada(bd):
    res = importar(ctr_sesion(["Juan Pérez", "Ana García"]))
    res.sesiones.loc[1, "jugador"] = None                  # provocamos un fallo en la segunda fila
    res.sesiones.loc[1, "nombre_catapult"] = None
    with pytest.raises(Exception):
        guardar_importacion(bd, res, "a.csv")
    assert (contar(bd, Importacion), contar(bd, Sesion), contar(bd, Jugador), contar(bd, MetricasSesion)) == (0, 0, 0, 0)


# --- 5. Con los datos sintéticos completos ---------------------------------------

def test_seis_semanas_sinteticas(bd, carpeta_sintetica: Path):
    total_filas = 0
    for archivo in sorted(carpeta_sintetica.glob("*.csv")):
        r = guardar_importacion(bd, importar_csv(archivo), archivo.name)
        total_filas += r.filas_guardadas
    assert (contar(bd, Importacion), contar(bd, Sesion), contar(bd, Jugador)) == (36, 36, 22)
    assert contar(bd, MetricasSesion) == total_filas
    partidos = bd.scalars(select(Sesion).where(Sesion.tipo == "partido")).all()
    assert len(partidos) == 6 and all(s.md == "MD" for s in partidos)
"""Un CTR raro no puede dar números falsos ni perderse sin avisar.

    uv run pytest tests/test_datos_fiables.py -v
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

import panel.api
from conftest import COLUMNAS, INFO, ctr
from panel.calculos import ConfigCalculos, agudo_cronico, carga_diaria
from panel.importador import ErrorImportacion, importar_csv
from test_api import cliente  # noqa: F401
from test_api_varios import subir_varios
from test_guardar import ctr_sesion, fila


def distancia(contenido: bytes) -> float:
    return importar_csv(contenido, alias={}).sesiones["distancia_m"].iloc[0]


# --- 1. Separador decimal ----------------------------------------------------------

@pytest.mark.parametrize("sep,dist,esperado", [
    (",", "4800.50", 4800.5),
    (";", "4800.50", 4800.5),            # «;» con punto decimal
    (",", '"4,800.50"', 4800.5),         # coma de miles
    (";", "4800.500", 4800.5),           # más de 3 cifras delante: no pueden ser miles
])
def test_punto_decimal_con_cualquier_separador(sep, dist, esperado):
    assert distancia(ctr([fila("Ana Gil", dist=dist)], sep=sep)) == pytest.approx(esperado)


@pytest.mark.parametrize("sep,dist", [(",", '"4800,50"'), (";", "4800,50"), (";", "4.800,50")])
def test_coma_decimal_con_cualquier_separador(sep, dist):
    f = fila("Ana Gil", dist=dist)
    f[5], f[6] = '"480,2"', '"29,5"'
    s = importar_csv(ctr([f], sep=sep), alias={}).sesiones.iloc[0]
    assert (s["distancia_m"], s["player_load"], s["vel_max_kmh"]) == pytest.approx((4800.5, 480.2, 29.5))


def test_mezclar_punto_y_coma_decimal_es_un_error():
    with pytest.raises(ErrorImportacion, match="decimal"):
        importar_csv(ctr([fila("Ana Gil", dist='"4800,50"')]), alias={})      # las demás columnas llevan punto


def test_si_no_se_puede_saber_si_son_miles_o_decimales_avisa():
    f = fila("Ana Gil", dist="4.800")
    f[5], f[6] = "480", "29"
    res = importar_csv(ctr([f], sep=";"), alias={})
    assert res.sesiones["distancia_m"].iloc[0] == pytest.approx(4800)
    assert any("decimal" in a for a in res.avisos)


# --- 2. La ficha y el semáforo dicen lo mismo -----------------------------------------

def test_la_ficha_de_quien_lleva_dias_sin_entrenar_coincide_con_el_semaforo(cliente):
    archivos = []
    for i in range(40):
        dia = date(2026, 11, 1) + timedelta(days=i)
        nombres = ["Juan Pérez", "Ana García"] if i < 36 else ["Juan Pérez"]    # Ana, 4 días parada
        archivos.append((f"{i}.csv", ctr_sesion(nombres, fecha=f"{dia:%d/%m/%Y}")))
    subir_varios(cliente, archivos)
    hoy = cliente.get("/hoy").json()
    ana = next(j for j in hoy["jugadores"] if j["alias"] == "García")
    url = f"/jugadores/{ana['jugador_id']}"
    ultimo = cliente.get(f"{url}/evolucion").json()["dias"][-1]
    assert ultimo["fecha"] == hoy["fecha"] == "2026-12-10"
    assert ultimo["carga"] == ana["carga_hoy"] == 0
    for campo in ("aguda", "cronica", "acwr", "zona"):
        assert ultimo[campo] == ana[campo]

    # de baja ya no está en el semáforo: su historia acaba en su última sesión
    cliente.put(url, json={"activo": False})
    assert cliente.get(f"{url}/evolucion").json()["dias"][-1]["fecha"] == "2026-12-06"


# --- 3. Sin la métrica no hay carga (y no es un 0) --------------------------------------

def sesiones_de(cargas: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"jugador": "Ana", "fecha": pd.date_range("2026-11-01", periods=len(cargas)),
                         "player_load": cargas})


def test_una_sesion_sin_metrica_no_cuenta_como_cero():
    diaria = carga_diaria(sesiones_de([100.0] * 29 + [np.nan]), "player_load")
    assert np.isnan(diaria["Ana"].iloc[-1])
    assert np.isnan(agudo_cronico(diaria, ConfigCalculos())["acwr"]["Ana"].iloc[-1])


def test_si_falta_la_metrica_en_una_de_las_dos_sesiones_del_dia_no_se_da_media_carga():
    s = pd.concat([sesiones_de([100.0, 100.0]), sesiones_de([50.0, np.nan])])
    diaria = carga_diaria(s, "player_load")["Ana"]
    assert diaria.iloc[0] == 150 and np.isnan(diaria.iloc[1])


def test_un_jugador_sin_ningun_valor_no_rompe_el_calculo():
    assert carga_diaria(sesiones_de([np.nan] * 3), "player_load")["Ana"].isna().all()


def test_ctr_sin_player_load_sale_sin_datos_en_el_semaforo(cliente):
    n = COLUMNAS.index("Player Load")
    archivos = []
    for i in range(30):
        dia = date(2026, 11, 1) + timedelta(days=i)
        info = [(k, f"{dia:%d/%m/%Y}" if k == "Date:" else v) for k, v in INFO]
        f, columnas = fila("Juan Pérez"), COLUMNAS
        if i == 29:
            f, columnas = f[:n] + f[n + 1:], COLUMNAS[:n] + COLUMNAS[n + 1:]
        archivos.append((f"{i}.csv", ctr([f], info=info, columnas=columnas)))
    assert subir_varios(cliente, archivos).json()["con_error"] == 0
    jugador = cliente.get("/hoy").json()["jugadores"][0]
    assert (jugador["zona"], jugador["carga_hoy"], jugador["acwr"]) == ("sin_datos", None, None)


# --- 4. Un archivo del que no sale nada es un error --------------------------------------

def test_fecha_ilegible_es_un_error_y_no_deja_el_archivo_como_importado(cliente, monkeypatch):
    contenido = ctr_sesion(["Juan Pérez"], fecha="2026_12_14")
    for _ in range(2):                                       # la segunda vez tampoco «ya estaba»
        archivo = subir_varios(cliente, [("a.csv", contenido)]).json()["archivos"][0]
        assert archivo["ok"] is False and "fecha" in archivo["error"]

    # corregida la configuración, el mismo archivo entra
    from dataclasses import replace

    import panel.importador as importador
    mapeo = importador.cargar_mapeo(importador.MAPEO_POR_DEFECTO)
    mapeo = replace(mapeo, formato=replace(mapeo.formato, formato_fecha="%Y_%m_%d"))
    monkeypatch.setattr(importador, "cargar_mapeo", lambda ruta: mapeo)
    datos = subir_varios(cliente, [("a.csv", contenido)]).json()
    assert datos["sesiones_nuevas"] == 1


def test_sin_ningun_nombre_de_jugador_es_un_error():
    with pytest.raises(ErrorImportacion, match="ninguna sesión"):
        importar_csv(ctr([fila("")]), alias={})


# --- 5. Un archivo roto no frena el lote --------------------------------------------------

@pytest.mark.parametrize("filas", [
    [fila("Ana Gil"), fila("Bea Gil") + ["x", "y"]],
    [fila("Ana Gil") + ["x", "y"], fila("Bea Gil") + ["x", "y"]],      # todas corridas: pandas no se queja
])
def test_un_csv_con_columnas_de_mas_no_frena_el_lote(cliente, filas):
    datos = subir_varios(cliente, [
        ("bueno1.csv", ctr_sesion(["Juan Pérez"], fecha="14/12/2026")),
        ("roto.csv", ctr(filas)),
        ("bueno2.csv", ctr_sesion(["Juan Pérez"], fecha="16/12/2026")),
    ]).json()
    assert [a["ok"] for a in datos["archivos"]] == [True, False, True]
    assert "columnas" in datos["archivos"][1]["error"]
    assert len(cliente.get("/sesiones").json()) == 2


def test_una_coma_final_solo_en_las_filas_no_molesta():
    lineas = ctr([fila("Ana Gil")]).decode().splitlines()
    lineas = [li.rstrip(",") if li.startswith("Player Name") else li for li in lineas]
    s = importar_csv("\n".join(lineas).encode(), alias={}).sesiones.iloc[0]
    assert (s["jugador"], s["distancia_m"]) == ("Ana Gil", 4800)


def test_un_fallo_inesperado_no_frena_el_lote(cliente, monkeypatch):
    original = panel.api.importar_csv

    def con_fallo(contenido, alias):
        if contenido == b"fallo":
            raise RuntimeError("detalle interno")
        return original(contenido, alias=alias)

    monkeypatch.setattr(panel.api, "importar_csv", con_fallo)
    datos = subir_varios(cliente, [("fallo.csv", b"fallo"), ("bueno.csv", ctr_sesion(["Juan Pérez"]))]).json()
    assert [a["ok"] for a in datos["archivos"]] == [False, True]
    assert "detalle interno" not in datos["archivos"][0]["error"]

from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest

from conftest import COLUMNAS, INFO, RAIZ, ctr
from panel.importador import ErrorImportacion, cargar_alias, importar_csv, importar_varios
from panel.mapeo import TipoSesion, cargar_mapeo

MAPEO = cargar_mapeo(RAIZ / "config" / "mapeo_catapult.yaml")
ANA_1 = ["Ana Pérez", "Calentamiento", 1, "00:15:00", "1000.50", "10.5", "20.10", "10.0", "0", "0", "2", "3", "MD-4", "Full"]
ANA_2 = ["Ana Pérez", "Tarea 1", 2, "00:30:00", "3000.00", "30.25", "31.40", "250.5", "80", "3", "10", "12", "MD-4", "Full"]


def test_salta_el_bloque_de_informacion_y_lee_la_tabla():
    res = importar_csv(ctr([ANA_1, ANA_2]), MAPEO, alias={})
    assert res.info_sesion["date"] == "14/12/2026"
    assert res.info_sesion["start time"] == "10:00:00"
    assert res.filas_leidas == 2


def test_fecha_y_sesion_salen_del_bloque_de_informacion():
    s = importar_csv(ctr([ANA_1, ANA_2]), MAPEO, alias={}).sesiones.iloc[0]
    assert s["fecha"] == pd.Timestamp("2026-12-14")
    assert s["sesion"] == "10:00"


def test_agrega_periodos_por_jugador_y_sesion():
    s = importar_csv(ctr([ANA_1, ANA_2]), MAPEO, alias={}).sesiones
    assert len(s) == 1
    f = s.iloc[0]
    assert f["duracion_min"] == pytest.approx(45)
    assert f["distancia_m"] == pytest.approx(4000.5)
    assert f["hsr_m"] == pytest.approx(260.5)
    assert f["vel_max_kmh"] == pytest.approx(31.4)      # máximo, no suma
    assert f["player_load"] == pytest.approx(40.75)
    assert f["n_periodos"] == 2


def test_md_y_tipo_de_sesion():
    partido = [r[:12] + ["MD", "Full"] for r in (ANA_1, ANA_2)]
    assert importar_csv(ctr([ANA_1, ANA_2]), MAPEO, alias={}).sesiones.iloc[0]["tipo"] == "entreno"
    s = importar_csv(ctr(partido), MAPEO, alias={}).sesiones.iloc[0]
    assert (s["md"], s["tipo"]) == ("MD", "partido")
    md1 = [r[:12] + ["MD+1", "Full"] for r in (ANA_1, ANA_2)]
    assert importar_csv(ctr(md1), MAPEO, alias={}).sesiones.iloc[0]["tipo"] == "entreno"


def test_tercer_tipo_se_anade_solo_con_config():
    mapeo = replace(MAPEO, tipos_sesion=(TipoSesion("readaptacion", patrones=("readap",)),) + MAPEO.tipos_sesion)
    filas = [r[:12] + ["Readaptación", "Full"] for r in (ANA_1, ANA_2)]
    assert importar_csv(ctr(filas), mapeo, alias={}).sesiones.iloc[0]["tipo"] == "readaptacion"


def test_excel_espanol_punto_y_coma_y_coma_decimal():
    fila = [x.replace(".", ",") if isinstance(x, str) and x[:1].isdigit() and ":" not in x else x for x in ANA_2]
    fila[4] = "3.000,50"
    s = importar_csv(ctr([fila], sep=";"), MAPEO, alias={}).sesiones.iloc[0]
    assert s["distancia_m"] == pytest.approx(3000.5)
    assert s["player_load"] == pytest.approx(30.25)


def test_falta_columna_obligatoria_explica_que_cambiar():
    cols = [c if c != "Distance" else "Total Distance" for c in COLUMNAS]
    with pytest.raises(ErrorImportacion) as e:
        importar_csv(ctr([ANA_1], columnas=cols), MAPEO, alias={})
    assert "'Distance'" in str(e.value) and "Total Distance" in str(e.value)


def test_falta_la_fecha_en_el_bloque_de_informacion():
    info = [(k, v) for k, v in INFO if k != "Date:"]
    with pytest.raises(ErrorImportacion, match="Date:"):
        importar_csv(ctr([ANA_1], info=info), MAPEO, alias={})


def test_columna_opcional_ausente_es_aviso_no_error():
    i = COLUMNAS.index("Max Velocity")
    cols = COLUMNAS[:i] + COLUMNAS[i + 1:]
    res = importar_csv(ctr([ANA_1[:i] + ANA_1[i + 1:]], columnas=cols), MAPEO, alias={})
    assert "vel_max_kmh" not in res.sesiones.columns
    assert any("Max Velocity" in a for a in res.avisos)


SIN_TOTAL = replace(MAPEO, solo_fila_total=None)


def test_detecta_una_fila_total_y_avisa():
    total = ["Ana Pérez", "Entire Session", 0, "00:45:00", "4000.50", "40.75", "31.40", "260.5", "80", "3", "12", "15", "MD-4", "Full"]
    res = importar_csv(ctr([total, ANA_1, ANA_2]), SIN_TOTAL, alias={})
    assert any("Entire Session" in a and "TOTAL" in a for a in res.avisos)


def test_como_el_ctr_real_fila_session_y_jugadores_con_2_o_3_filas():
    """CTR del 14/12: periodo 0 «Session» = total; unos jugadores con 1 periodo y otros con 2."""
    def fila(nombre, periodo, n, dur, dist):
        return [nombre, periodo, n, dur, dist, "50", "25", "100", "10", "1", "5", "5", "MD+1", "Full"]
    filas = []
    for i in range(9):   # 9 jugadores: Session + 1 periodo
        filas += [fila(f"J{i}", "Session", 0, "01:08:00", "4300"), fila(f"J{i}", "Auto Created Period", 1, "01:08:00", "4300")]
    for i in range(9, 12):  # 3 jugadores: Session + 2 periodos
        filas += [fila(f"J{i}", "Session", 0, "01:11:00", "4800"), fila(f"J{i}", "Auto Created Period", 1, "01:08:00", "4316"),
                  fila(f"J{i}", "Carrera post session", 2, "00:03:00", "484")]
    # sin configurar la fila total: avisa
    assert any("'Session'" in a for a in importar_csv(ctr(filas), SIN_TOTAL, alias={}).avisos)
    # con la configuración por defecto: usa solo «Session» y no duplica
    s = importar_csv(ctr(filas), MAPEO, alias={}).sesiones.set_index("jugador")
    assert s.at["J0", "duracion_min"] == pytest.approx(68)
    assert s.at["J10", "distancia_m"] == pytest.approx(4800)


def test_solo_fila_total_usa_solo_esa_fila():
    total = ["Ana Pérez", "Entire Session", 0, "00:45:00", "4000.50", "40.75", "31.40", "260.5", "80", "3", "12", "15", "MD-4", "Full"]
    mapeo = replace(MAPEO, solo_fila_total="entire session")
    res = importar_csv(ctr([total, ANA_1, ANA_2]), mapeo, alias={})
    assert res.sesiones.iloc[0]["distancia_m"] == pytest.approx(4000.5)
    assert res.filas_excluidas == 2


def test_excluye_periodos_configurados():
    mapeo = replace(SIN_TOTAL, excluir_periodos=("calentamiento",))
    res = importar_csv(ctr([ANA_1, ANA_2]), mapeo, alias={})
    assert res.filas_excluidas == 1
    assert res.sesiones.iloc[0]["distancia_m"] == pytest.approx(3000)


def test_alias_y_jugadores_sin_alias():
    luis = ["Luis Gómez"] + ANA_2[1:]
    res = importar_csv(ctr([ANA_2, luis]), MAPEO, alias={"ana pérez": "Pérez"})
    assert set(res.sesiones["jugador"]) == {"Pérez", "Luis Gómez"}
    assert res.jugadores_sin_alias == ["Luis Gómez"]


def test_el_resumen_no_muestra_nombres():
    res = importar_csv(ctr([ANA_1, ANA_2]), MAPEO, alias={})
    assert "Ana" not in res.resumen() and "Pérez" not in res.resumen()


def test_misma_huella_para_el_mismo_archivo():
    contenido = ctr([ANA_1])
    assert importar_csv(contenido, MAPEO, alias={}).huella == importar_csv(contenido, MAPEO, alias={}).huella


def test_carpeta_sintetica_completa(carpeta_sintetica: Path):
    res = importar_varios(list(carpeta_sintetica.glob("*.csv")), MAPEO,
                          alias=cargar_alias(RAIZ / "config" / "jugadores.yaml"))
    s = res.sesiones
    assert res.jugadores_sin_alias == []
    assert s["jugador"].nunique() == 22
    assert s.groupby(["fecha", "sesion"]).ngroups == 36
    assert set(s["tipo"]) == {"entreno", "partido"}
    assert s.loc[s["tipo"] == "partido", "md"].eq("MD").all()
    assert not any("TOTAL" in a for a in res.avisos)


def test_archivo_repetido_se_ignora(carpeta_sintetica: Path):
    uno = sorted(carpeta_sintetica.glob("*.csv"))[0]
    res = importar_varios([uno, uno], MAPEO, alias={})
    assert any("repetido" in a for a in res.avisos)


@pytest.mark.parametrize("etiqueta,tipo", [("MD", "partido"), ("md", "partido"), ("MD+1", "entreno"),
                                           ("MD-4", "entreno"), ("MD+1, Pretemporada", "entreno"),
                                           ("Pretemporada, MD", "partido"), ("", "entreno")])
def test_etiquetas_md(etiqueta, tipo):
    filas = [r[:12] + [f'"{etiqueta}"', "Full"] for r in (ANA_1, ANA_2)]
    assert importar_csv(ctr(filas), MAPEO, alias={}).sesiones.iloc[0]["tipo"] == tipo

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from panel.calculos import (ConfigCalculos, agudo_cronico, alertas_pico, cargar_config, carga_diaria,
                            estado_hoy, zona)
from panel.importador import cargar_alias, importar_varios
from panel.mapeo import cargar_mapeo

RAIZ = Path(__file__).resolve().parents[1]


def sesiones_constantes(dias: int, carga: float = 100.0) -> pd.DataFrame:
    fechas = pd.date_range("2026-11-01", periods=dias, freq="D")
    return pd.DataFrame({"jugador": "Ana", "fecha": fechas, "sesion": "E", "player_load": carga})


def test_carga_constante_da_acwr_uno():
    cfg = ConfigCalculos(minimo_dias_cronica=28)
    ac = agudo_cronico(carga_diaria(sesiones_constantes(35), "player_load"), cfg)
    assert ac["acwr"]["Ana"].iloc[-1] == pytest.approx(1.0)
    assert ac["acwr"]["Ana"].iloc[:27].isna().all()   # sin histórico suficiente no hay valor


def test_dias_sin_sesion_cuentan_como_cero():
    s = sesiones_constantes(28)
    s = s[s["fecha"].dt.day_of_week != 1]               # quitamos los martes
    diaria = carga_diaria(s, "player_load", "cero")
    assert (diaria["Ana"] == 0).sum() == 4


def test_media_movil_acoplada_a_mano():
    cargas = np.arange(1, 29, dtype=float)            # 1..28
    s = pd.DataFrame({"jugador": "Ana", "fecha": pd.date_range("2026-11-01", periods=28),
                      "sesion": "E", "player_load": cargas})
    ac = agudo_cronico(carga_diaria(s, "player_load"), ConfigCalculos())
    aguda = cargas[-7:].mean()                        # 25
    cronica = cargas.mean()                           # 14.5
    assert ac["acwr"]["Ana"].iloc[-1] == pytest.approx(aguda / cronica)


def test_ewma_responde_a_un_pico():
    s = sesiones_constantes(35)
    s.loc[s.index[-3:], "player_load"] = 250
    ac = agudo_cronico(carga_diaria(s, "player_load"), ConfigCalculos(metodo="ewma"))
    assert ac["acwr"]["Ana"].iloc[-1] > 1.3


@pytest.mark.parametrize("valor,esperado", [(0.7, "ambar"), (1.0, "verde"), (1.4, "ambar"),
                                            (1.6, "rojo"), (np.nan, "sin_datos")])
def test_zonas(valor, esperado):
    assert zona(valor, ConfigCalculos()) == esperado


def test_casos_de_demo_en_datos_sinteticos(carpeta_sintetica):
    """Aranda: alerta de pico de HSR · Villar: rojo (vuelve de lesión) · Carmona: ámbar por abajo."""
    res = importar_varios(list(carpeta_sintetica.glob("*.csv")),
                          cargar_mapeo(RAIZ / "config" / "mapeo_catapult.yaml"),
                          alias=cargar_alias(RAIZ / "config" / "jugadores.yaml"))
    cfg = cargar_config(RAIZ / "config" / "calculos.yaml")
    picos = alertas_pico(res.sesiones, cfg)
    assert ((picos["jugador"] == "Aranda") & (picos["metrica"] == "hsr_m")).any()
    hoy = estado_hoy(res.sesiones, cfg).set_index("jugador")
    assert len(hoy) == 22
    assert hoy.at["Villar", "zona"] == "rojo"
    assert hoy.at["Carmona", "zona"] == "ambar" and hoy.at["Carmona", "acwr"] < 0.8
    # alertas con su origen: de momento, todas son reglas
    villar = hoy.at["Villar", "alertas"]
    assert villar[0]["origen"] == "regla" and villar[0]["nivel"] == "alta" and villar[0]["tipo"] == "acwr"
    assert any(a["tipo"] == "pico" and "HSR" in a["texto"] for a in hoy.at["Aranda", "alertas"])
    assert "Aranda" not in hoy.at["Aranda", "alertas"][0]["texto"]     # el nombre lo pone el frontend
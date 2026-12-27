"""Horas, codificaciones, filas que faltan, sesiones corregidas y alias repetidos.

    uv run pytest tests/test_casos_raros.py -v
"""
import numpy as np
import pandas as pd
import pytest

from conftest import INFO, ctr
from panel.calculos import ConfigCalculos, agudo_cronico, carga_diaria
from panel.importador import ErrorImportacion, importar_csv
from test_api import cliente, subir  # noqa: F401
from test_guardar import ctr_sesion, fila


# --- 1. dias_sin_sesion: ignorar, con media móvil -------------------------------------

def con_martes_libres(dias: int) -> pd.DataFrame:
    fechas = pd.date_range("2026-11-02", periods=dias)
    s = pd.DataFrame({"jugador": "Ana", "fecha": fechas, "player_load": 100.0})
    return s[s["fecha"].dt.day_of_week != 1]


@pytest.mark.parametrize("acoplado", [True, False])
def test_ignorar_los_dias_libres_calcula_la_media_de_los_dias_con_sesion(acoplado):
    cfg = ConfigCalculos(dias_sin_sesion="ignorar", acoplado=acoplado)
    ac = agudo_cronico(carga_diaria(con_martes_libres(42), "player_load", "ignorar"), cfg)
    assert ac["aguda"]["Ana"].iloc[-1] == ac["cronica"]["Ana"].iloc[-1] == pytest.approx(100)
    assert ac["acwr"]["Ana"].iloc[:20].isna().all()                  # sigue haciendo falta histórico
    assert ac["acwr"]["Ana"].iloc[20:].notna().all()


def test_ignorar_sin_ninguna_sesion_en_la_semana_no_da_valor():
    s = con_martes_libres(42)
    diaria = carga_diaria(s, "player_load", "ignorar", hasta=s["fecha"].max() + pd.Timedelta(days=7))
    ac = agudo_cronico(diaria, ConfigCalculos(dias_sin_sesion="ignorar"))
    assert np.isnan(ac["acwr"]["Ana"].iloc[-1])


# --- 2. Horas ---------------------------------------------------------------------------

@pytest.mark.parametrize("hora,esperada", [
    ("09:05:00", "09:05"), ("9:05:00", "09:05"), ("9:05", "09:05"), ("18:00:00", "18:00"),
    ("06:00:00 PM", "18:00"), ("6:00 pm", "18:00"), ("06:00:00 p. m.", "18:00"), ("06:00:00 AM", "06:00"),
    ("12:15:00 AM", "00:15"), ("12:15:00 PM", "12:15"), ("Tarde", "Tarde"), ("", "única"),
])
def test_la_hora_se_guarda_siempre_igual(hora, esperada):
    info = [(k, hora if k == "Start Time:" else v) for k, v in INFO]
    assert importar_csv(ctr([fila("Ana Gil")], info=info), alias={}).sesiones["sesion"].iloc[0] == esperada


# --- 3. Codificación ----------------------------------------------------------------------

@pytest.mark.parametrize("codificacion", ["utf-8", "utf-8-sig", "latin-1", "cp1252"])
def test_los_nombres_con_tildes_se_leen_en_cualquier_codificacion(codificacion):
    contenido = ctr_sesion(["Íñigo Muñoz"]).decode().encode(codificacion)
    res = importar_csv(contenido, alias={})
    assert res.sesiones["nombre_catapult"].tolist() == ["Íñigo Muñoz"]
    assert any("codificación" in a for a in res.avisos) == (not codificacion.startswith("utf"))


def test_un_utf8_con_bytes_rotos_es_un_error():
    contenido = ctr_sesion(["Juan Pérez", "Ana Gil"]).replace(b"Ana", b"An\xe1")
    with pytest.raises(ErrorImportacion, match="codificación"):
        importar_csv(contenido, alias={})


# --- 4. Jugador sin fila «Session» ------------------------------------------------------------

def test_un_jugador_sin_fila_total_se_calcula_con_sus_periodos_y_se_avisa():
    res = importar_csv(ctr([
        fila("Ana Gil", dist="5000"), fila("Ana Gil", "Tarea", 1, dist="4000"),
        fila("Bea Paz", "Tarea 1", 1, dist="1000"), fila("Bea Paz", "Tarea 2", 2, dist="2000"),
    ]), alias={})
    assert res.sesiones.set_index("jugador")["distancia_m"].to_dict() == {"Ana Gil": 5000, "Bea Paz": 3000}
    assert res.filas_excluidas == 1
    aviso = next(a for a in res.avisos if "session" in a.lower())
    assert "1 jugador" in aviso and "Bea" not in aviso                    # los avisos no llevan nombres


# --- 5. Corregir una sesión: borrarla y volver a subirla -----------------------------------------

def test_borrar_una_sesion_y_subir_el_ctr_corregido(cliente):
    corregido = ctr_sesion(["Juan Pérez", "Ana García"])
    subir(cliente, ctr_sesion(["Juan Pérez"]))
    assert subir(cliente, corregido).json()["sesiones_ya_existentes"] == 1      # aún no la sustituye

    sesion = cliente.get("/sesiones").json()[0]
    assert cliente.delete(f"/sesiones/{sesion['id']}").status_code == 204
    assert cliente.get("/sesiones").json() == []
    assert cliente.get("/hoy").json()["jugadores"] == []

    datos = subir(cliente, corregido).json()                       # ya se había subido, pero no aportó nada
    assert (datos["nueva"], datos["sesiones_nuevas"], datos["filas_guardadas"]) == (True, 1, 2)
    assert subir(cliente, corregido).json()["nueva"] is False


def test_el_mismo_archivo_se_puede_volver_a_subir_si_se_borro_su_sesion(cliente):
    contenido = ctr_sesion(["Juan Pérez"])
    subir(cliente, contenido)
    subir(cliente, ctr_sesion(["Juan Pérez"], fecha="16/12/2026"))
    vieja = cliente.get("/sesiones").json()[-1]
    cliente.delete(f"/sesiones/{vieja['id']}")
    assert [s["fecha"] for s in cliente.get("/sesiones").json()] == ["2026-12-16"]      # la otra sigue
    assert subir(cliente, contenido).json()["sesiones_nuevas"] == 1
    assert len(cliente.get("/jugadores").json()) == 1


def test_borrar_una_sesion_que_no_existe_da_404(cliente):
    assert cliente.delete("/sesiones/999").status_code == 404


# --- 6. PUT /jugadores ------------------------------------------------------------------------------

@pytest.mark.parametrize("cambios", [{"alias": None}, {"activo": None}, {"alias": "   "}])
def test_cambios_no_validos_dan_422(cliente, cambios):
    subir(cliente, ctr_sesion(["Juan Pérez"]))
    jugador = cliente.get("/jugadores").json()[0]
    assert cliente.put(f"/jugadores/{jugador['id']}", json=cambios).status_code == 422
    assert cliente.get("/jugadores").json()[0] == jugador


def test_el_alias_se_guarda_sin_espacios_y_dorsal_y_posicion_se_pueden_vaciar(cliente):
    subir(cliente, ctr_sesion(["Juan Pérez"]))
    url = f"/jugadores/{cliente.get('/jugadores').json()[0]['id']}"
    cliente.put(url, json={"alias": "  Capi ", "dorsal": 5, "posicion": "EXT"})
    datos = cliente.put(url, json={"dorsal": None, "posicion": None}).json()
    assert (datos["alias"], datos["dorsal"], datos["posicion"]) == ("Capi", None, None)


# --- 7. Alias repetidos ---------------------------------------------------------------------------------

def test_dos_jugadores_con_el_mismo_apellido_tienen_alias_distintos(cliente):
    subir(cliente, ctr_sesion(["Juan Pérez"]))
    subir(cliente, ctr_sesion(["Juan Pérez", "Luis Pérez", "Lola Pérez"], fecha="16/12/2026"))
    alias = {j["nombre_catapult"]: j["alias"] for j in cliente.get("/jugadores").json()}
    assert alias["Juan Pérez"] == "Pérez"                             # el que ya estaba no cambia
    assert sorted([alias["Luis Pérez"], alias["Lola Pérez"]]) == ["Lola Pérez", "Pérez L."] or \
        sorted([alias["Luis Pérez"], alias["Lola Pérez"]]) == ["Luis Pérez", "Pérez L."]

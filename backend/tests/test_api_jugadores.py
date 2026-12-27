"""Especificación de la tarea 4: GET /jugadores y PUT /jugadores/{id} en src/panel/api.py

    uv run pytest tests/test_api_jugadores.py -v
"""
from test_api import cliente, subir  # noqa: F401  (reutilizamos el cliente de prueba)
from test_guardar import ctr_sesion


def importar_jugadores(cliente, nombres, fecha="14/12/2026"):
    r = subir(cliente, ctr_sesion(nombres, fecha=fecha), f"ctr-{fecha.replace('/', '-')}.csv")
    assert r.status_code == 200


def jugador_por_alias(cliente, alias):
    return next(j for j in cliente.get("/jugadores").json() if j["alias"] == alias)


# --- GET /jugadores --------------------------------------------------------------

def test_sin_jugadores_lista_vacia(cliente):
    assert cliente.get("/jugadores").json() == []


def test_lista_de_jugadores_ordenada_por_alias(cliente):
    importar_jugadores(cliente, ["Juan Pérez", "Ana García", "José de la Torre"])
    jugadores = cliente.get("/jugadores").json()
    assert [j["alias"] for j in jugadores] == ["de la Torre", "García", "Pérez"]
    assert set(jugadores[0]) == {"id", "nombre_catapult", "alias", "dorsal", "posicion", "activo"}
    assert jugadores[0]["nombre_catapult"] == "José de la Torre"
    assert jugadores[0]["activo"] is True and jugadores[0]["dorsal"] is None


# --- PUT /jugadores/{id} ---------------------------------------------------------

def test_cambiar_alias_dorsal_y_posicion(cliente):
    importar_jugadores(cliente, ["Juan Pérez"])
    j = jugador_por_alias(cliente, "Pérez")
    r = cliente.put(f"/jugadores/{j['id']}", json={"alias": "El Capi", "dorsal": 18, "posicion": "EXT"})
    assert r.status_code == 200
    assert (r.json()["alias"], r.json()["dorsal"], r.json()["posicion"]) == ("El Capi", 18, "EXT")
    # y queda guardado
    assert jugador_por_alias(cliente, "El Capi")["dorsal"] == 18


def test_solo_cambia_lo_que_se_envia(cliente):
    importar_jugadores(cliente, ["Juan Pérez"])
    j = jugador_por_alias(cliente, "Pérez")
    cliente.put(f"/jugadores/{j['id']}", json={"dorsal": 18})
    r = cliente.put(f"/jugadores/{j['id']}", json={"posicion": "EXT"})
    assert (r.json()["alias"], r.json()["dorsal"], r.json()["posicion"]) == ("Pérez", 18, "EXT")


def test_dar_de_baja_a_un_jugador(cliente):
    importar_jugadores(cliente, ["Juan Pérez"])
    j = jugador_por_alias(cliente, "Pérez")
    assert cliente.put(f"/jugadores/{j['id']}", json={"activo": False}).json()["activo"] is False


def test_jugador_que_no_existe_da_404(cliente):
    r = cliente.put("/jugadores/999", json={"alias": "Nadie"})
    assert r.status_code == 404
    assert r.json()["detail"] == "Jugador no encontrado"


def test_validaciones_dan_422(cliente):
    importar_jugadores(cliente, ["Juan Pérez"])
    url = f"/jugadores/{jugador_por_alias(cliente, 'Pérez')['id']}"
    assert cliente.put(url, json={"alias": ""}).status_code == 422          # alias vacío
    assert cliente.put(url, json={"dorsal": 0}).status_code == 422          # dorsal entre 1 y 99
    assert cliente.put(url, json={"dorsal": 100}).status_code == 422
    assert cliente.put(url, json={"nombre_catapult": "Otro"}).status_code == 422   # no se puede cambiar
    assert jugador_por_alias(cliente, "Pérez")["nombre_catapult"] == "Juan Pérez"


def test_el_alias_cambiado_sobrevive_a_una_nueva_importacion(cliente):
    importar_jugadores(cliente, ["Juan Pérez"], fecha="14/12/2026")
    j = jugador_por_alias(cliente, "Pérez")
    cliente.put(f"/jugadores/{j['id']}", json={"alias": "El Capi"})
    importar_jugadores(cliente, ["JUAN PEREZ"], fecha="16/12/2026")
    jugadores = cliente.get("/jugadores").json()
    assert [j["alias"] for j in jugadores] == ["El Capi"]
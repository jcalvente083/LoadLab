import subprocess
import sys

import pytest
import yaml

from conftest import RAIZ, ctr
from panel.importador import importar_csv
from panel.mapeo import cargar_mapeo
from panel.nombres import alias_por_defecto, clave_nombre, formatear_nombre

MAPEO = cargar_mapeo(RAIZ / "config" / "mapeo_catapult.yaml")


@pytest.mark.parametrize("entrada,salida", [
    ("JUAN PÉREZ", "Juan Pérez"), ("juan  pérez", "Juan Pérez"), ("JOSÉ DE LA TORRE", "José de la Torre"),
    ("ana garcía-lópez", "Ana García-López"), ("  Íñigo   Muñoz ", "Íñigo Muñoz"), ("De Paul", "De Paul"),
])
def test_formatear_nombre(entrada, salida):
    assert formatear_nombre(entrada) == salida


def test_variantes_del_mismo_nombre_tienen_la_misma_clave():
    assert len({clave_nombre(n) for n in ["JUAN PÉREZ", "juan perez", " Juan  Pérez ", "Juan Perez"]}) == 1


@pytest.mark.parametrize("nombre,alias", [("Juan Pérez", "Pérez"), ("José de la Torre Ruiz", "de la Torre"),
                                          ("Pelé", "Pelé"), ("SAMUEL ARANDA", "Aranda")])
def test_alias_por_defecto(nombre, alias):
    assert alias_por_defecto(nombre) == alias


def fila(nombre):
    return [nombre, "Session", 0, "01:00:00", "4000", "50", "25", "100", "10", "1", "5", "5", "MD+1", "Full"]


def test_el_alias_encaja_aunque_cambien_mayusculas_y_tildes():
    res = importar_csv(ctr([fila("JUAN PEREZ"), fila("ana garcía")]), MAPEO, alias={clave_nombre("Juan Pérez"): "Pérez"})
    assert set(res.sesiones["jugador"]) == {"Pérez", "Ana García"}     # sin alias: bien escrito
    assert res.jugadores_sin_alias == ["Ana García"]


def test_crear_alias_respeta_lo_editado_y_resuelve_repetidos(tmp_path):
    (tmp_path / "s1.csv").write_bytes(ctr([fila("JUAN PÉREZ"), fila("luis pérez"), fila("Ana  GARCÍA")]))
    salida = tmp_path / "jugadores.yaml"
    script = RAIZ / "scripts" / "crear_alias.py"
    subprocess.run([sys.executable, str(script), str(tmp_path), "--salida", str(salida)], check=True,
                   capture_output=True, env={"PYTHONPATH": str(RAIZ / "src")})
    jug = yaml.safe_load(salida.read_text(encoding="utf-8"))["jugadores"]
    assert {j["nombre_catapult"] for j in jug} == {"Juan Pérez", "Luis Pérez", "Ana García"}
    assert {j["alias"] for j in jug} == {"Pérez J.", "Pérez L.", "García"}

    # edito un alias a mano y aparece un jugador nuevo con otra forma de escribir a uno existente
    for j in jug:
        if j["nombre_catapult"] == "Ana García":
            j["alias"] = "Anita"
    salida.write_text(yaml.safe_dump({"jugadores": jug}, allow_unicode=True), encoding="utf-8")
    (tmp_path / "s2.csv").write_bytes(ctr([fila("ana garcia"), fila("PEDRO RUIZ")]))
    subprocess.run([sys.executable, str(script), str(tmp_path), "--salida", str(salida)], check=True,
                   capture_output=True, env={"PYTHONPATH": str(RAIZ / "src")})
    jug = yaml.safe_load(salida.read_text(encoding="utf-8"))["jugadores"]
    assert len(jug) == 4
    assert {j["nombre_catapult"]: j["alias"] for j in jug}["Ana García"] == "Anita"
    assert {j["nombre_catapult"]: j["alias"] for j in jug}["Pedro Ruiz"] == "Ruiz"

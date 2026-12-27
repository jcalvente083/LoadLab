"""Especificación de la tarea 6: POST /importar/varios en src/panel/api.py

    uv run pytest tests/test_api_varios.py -v
"""
from pathlib import Path

from test_api import cliente  # noqa: F401
from test_guardar import ctr_sesion


def subir_varios(cliente, archivos: list[tuple[str, bytes]]):
    """archivos: [(nombre, contenido), …] → una sola petición con todos."""
    return cliente.post("/importar/varios",
                        files=[("archivos", (nombre, contenido, "text/csv")) for nombre, contenido in archivos])


def test_tres_ctr_en_una_peticion(cliente):
    r = subir_varios(cliente, [
        ("lunes.csv", ctr_sesion(["Juan Pérez", "Ana García"], fecha="14/12/2026")),
        ("miercoles.csv", ctr_sesion(["Juan Pérez", "Ana García"], fecha="16/12/2026", md="MD-4")),
        ("jueves.csv", ctr_sesion(["Juan Pérez"], fecha="17/12/2026", md="MD-3")),
    ])
    assert r.status_code == 200
    datos = r.json()
    assert (datos["importados"], datos["con_error"]) == (3, 0)
    assert (datos["sesiones_nuevas"], datos["filas_guardadas"]) == (3, 5)
    assert [a["archivo"] for a in datos["archivos"]] == ["lunes.csv", "miercoles.csv", "jueves.csv"]
    primero = datos["archivos"][0]
    assert set(primero) == {"archivo", "ok", "error", "importacion"}
    assert primero["ok"] is True and primero["error"] is None
    assert primero["importacion"]["filas_guardadas"] == 2       # el mismo resumen que POST /importar
    assert len(cliente.get("/sesiones").json()) == 3


def test_un_archivo_malo_no_impide_importar_los_demas(cliente):
    r = subir_varios(cliente, [
        ("bueno1.csv", ctr_sesion(["Juan Pérez"], fecha="14/12/2026")),
        ("lista_compra.csv", b"esto,no,es,un,ctr\n1,2,3,4,5\n"),
        ("bueno2.csv", ctr_sesion(["Juan Pérez"], fecha="16/12/2026")),
    ])
    assert r.status_code == 200
    datos = r.json()
    assert (datos["importados"], datos["con_error"]) == (2, 1)
    malo = datos["archivos"][1]
    assert malo["ok"] is False and malo["importacion"] is None
    assert "Faltan columnas obligatorias" in malo["error"]
    assert len(cliente.get("/sesiones").json()) == 2


def test_el_mismo_archivo_repetido_en_el_lote(cliente):
    contenido = ctr_sesion(["Juan Pérez"])
    datos = subir_varios(cliente, [("a.csv", contenido), ("a (copia).csv", contenido)]).json()
    assert [a["importacion"]["nueva"] for a in datos["archivos"]] == [True, False]
    assert datos["sesiones_nuevas"] == 1


def test_sin_archivos_da_422(cliente):
    assert cliente.post("/importar/varios").status_code == 422


def test_seis_semanas_de_golpe_y_el_semaforo_funciona(cliente, carpeta_sintetica: Path):
    archivos = [(a.name, a.read_bytes()) for a in sorted(carpeta_sintetica.glob("*.csv"))]
    datos = subir_varios(cliente, archivos).json()
    assert (datos["importados"], datos["sesiones_nuevas"]) == (36, 36)
    hoy = cliente.get("/hoy").json()
    assert len(hoy["jugadores"]) == 22 and hoy["jugadores"][0]["zona"] == "rojo"
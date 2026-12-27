"""Utilidades comunes: construir CTR de prueba con el mismo formato que el real."""
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]

INFO = [("Date:", "14/12/2026"), ("Start Time:", "10:00:00"), ("Unix Start Time:", "1797242400"),
        ("Duration:", "5400"), ("Num Players:", "2"), ("Num Periods:", "2"), ("Num Parameters:", "41"),
        ("Logo Path:", "https://ejemplo.invalid/logo.png")]

COLUMNAS = ["Player Name", "Period Name", "Period Number", "Duration", "Distance", "Player Load",
            "Max Velocity", "High Speed Distance", "Sprint Distance", "Sprint Efforts",
            "Acceleration Efforts", "Deceleration Efforts", "Activity Tags", "Athlete Participation Tags"]


def ctr(filas: list[list], info=INFO, columnas=COLUMNAS, sep=",") -> bytes:
    """filas: listas en el orden de `columnas`."""
    lineas = [f'"{k}"{sep}{v}' for k, v in info] + [""]
    lineas.append(sep.join(columnas) + sep)
    lineas += [sep.join(str(x) for x in f) + sep for f in filas]
    return ("\n".join(lineas) + "\n").encode("utf-8")


@pytest.fixture(scope="session")
def carpeta_sintetica(tmp_path_factory) -> Path:
    destino = tmp_path_factory.mktemp("sinteticos")
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "generar_csv_catapult.py"),
                    "--salida", str(destino), "--sin-alias"], check=True, capture_output=True)
    return destino

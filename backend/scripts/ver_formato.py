"""Muestra la estructura de un CSV de Catapult SIN enseñar los datos.

Cifras → 9, letras → a. Los nombres de las columnas sí salen tal cual.
Uso: uv run python scripts/ver_formato.py datos/reales/ARCHIVO.csv
"""
import csv
import io
import re
import sys

import pandas as pd


def forma(v):
    return re.sub(r"[A-Za-zÀ-ÿ]", "a", re.sub(r"\d", "9", str(v)))


ruta = sys.argv[1]
for codificacion in ("utf-8-sig", "latin-1"):
    try:
        with open(ruta, encoding=codificacion) as f:
            lineas = f.read().splitlines()
        break
    except UnicodeDecodeError:
        continue

campos = [len(next(csv.reader([l]))) if l.strip() else 0 for l in lineas]
cabecera = next(i for i, n in enumerate(campos) if n >= 5)

print(f"Codificación: {codificacion} · líneas: {len(lineas)} · la tabla empieza en la línea {cabecera}\n")
print("== Bloque de información (clave tal cual, valor enmascarado) ==")
for l in lineas[:cabecera]:
    if l.strip():
        partes = next(csv.reader([l]))
        print(f"  {partes[0]!r:28} -> {forma(','.join(partes[1:]))[:60]}")

df = pd.read_csv(io.StringIO("\n".join(lineas[cabecera:])), dtype=str)
print(f"\n== Tabla: {len(df)} filas · {len(df.columns)} columnas ==")
for c in df.columns:
    valores = df[c].dropna()
    ejemplo = forma(valores.iloc[0]) if len(valores) else "(vacía)"
    print(f"{c!r:45} -> {ejemplo:22} · {valores.nunique()} distintos")

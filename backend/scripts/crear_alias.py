"""Crea o actualiza el archivo de alias a partir de uno o varios CTR.

- Los nombres se guardan bien escritos («JUAN PÉREZ» → «Juan Pérez»).
- El alias provisional es el primer apellido. Si dos jugadores lo comparten, se añade la inicial.
- Si el archivo ya existe, NO toca los alias que hayas cambiado: solo añade los jugadores nuevos.
- Las variantes de un mismo nombre (mayúsculas, tildes, espacios) cuentan como el mismo jugador.

Uso:
    uv run python scripts/crear_alias.py datos/reales/                     # carpeta con CTR
    uv run python scripts/crear_alias.py datos/reales/ctr-report-sesin-9.csv
    uv run python scripts/crear_alias.py datos/reales/ --salida datos/reales/jugadores.yaml
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import yaml

from panel.importador import importar_csv
from panel.nombres import alias_por_defecto, clave_nombre, formatear_nombre

RAIZ = Path(__file__).resolve().parents[1]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ruta", type=Path, help="un CTR o una carpeta con varios")
    p.add_argument("--salida", type=Path, default=RAIZ / "datos" / "reales" / "jugadores.yaml")
    args = p.parse_args()

    archivos = sorted(args.ruta.glob("*.csv")) if args.ruta.is_dir() else [args.ruta]
    nombres: dict[str, str] = {}
    for a in archivos:
        for n in importar_csv(a, alias={}).sesiones["nombre_catapult"].unique():
            nombres.setdefault(clave_nombre(n), formatear_nombre(n))

    existentes: list[dict] = []
    if args.salida.exists():
        existentes = (yaml.safe_load(args.salida.read_text(encoding="utf-8")) or {}).get("jugadores") or []
    ya = {clave_nombre(j["nombre_catapult"]) for j in existentes}
    nuevos = [{"nombre_catapult": n, "alias": alias_por_defecto(n)}
              for k, n in sorted(nombres.items(), key=lambda kv: kv[1]) if k not in ya]

    # Alias repetidos → añadir la inicial del nombre («Pérez» → «Pérez J.»)
    todos = existentes + nuevos
    repetidos = {a for a, c in Counter(j["alias"] for j in todos).items() if c > 1}
    for j in nuevos:
        if j["alias"] in repetidos:
            j["alias"] = f"{j['alias']} {j['nombre_catapult'][0]}."

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    cabecera = ("# Alias de los jugadores. Cambia los alias que quieras: al volver a ejecutar\n"
                "# scripts/crear_alias.py se respetan y solo se añaden jugadores nuevos.\n"
                "# Mayúsculas, tildes y espacios no importan al comparar con Catapult.\n")
    args.salida.write_text(cabecera + yaml.safe_dump({"jugadores": todos}, allow_unicode=True, sort_keys=False),
                           encoding="utf-8")
    print(f"{len(existentes)} jugadores que ya estaban · {len(nuevos)} nuevos → {args.salida}")
    if repetidos:
        print(f"Alias repetidos resueltos con la inicial: {len(repetidos)}. Revísalos en el archivo.")


if __name__ == "__main__":
    main()

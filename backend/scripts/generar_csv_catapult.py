"""Genera CTR SINTÉTICOS con el mismo formato que la exportación real de Catapult OpenField.

Mismo formato que el «ctr-report-…csv» del preparador físico: bloque de información arriba
(Date:, Start Time:, Duration:…) y tabla de 49 columnas, una fila por jugador y periodo.
Los jugadores y los valores son INVENTADOS.

Ejemplos:
    python scripts/generar_csv_catapult.py                 # 6 semanas, un CTR por sesión
    python scripts/generar_csv_catapult.py --semanas 8
    python scripts/generar_csv_catapult.py --excel-es      # ';' y coma decimal
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import yaml

RAIZ = Path(__file__).resolve().parents[1]
SEMILLA = 1802

# Las 48 columnas del CTR real, en su orden (la 49ª es la coma final, vacía)
COLUMNAS = [
    "Player Name", "Period Name", "Period Number", "Max Acceleration", "Max Deceleration",
    "Acceleration Efforts", "Deceleration Efforts", "Accel + Decel Efforts", "Accel + Decel Efforts Per Minute",
    "Duration", "Distance", "Player Load", "Max Velocity", "Max Vel (% Max)", "Meterage Per Minute",
    "Player Load Per Minute", "Work/Rest Ratio", "Max Heart Rate", "Avg Heart Rate", "Max HR (% Max)",
    "Avg HR (% Max)", "HR Exertion", "Red Zone", "Heart Rate Band 1 Duration", "Heart Rate Band 2 Duration",
    "Heart Rate Band 3 Duration", "Heart Rate Band 4 Duration", "Heart Rate Band 5 Duration",
    "Heart Rate Band 6 Duration", "Energy", "High Metabolic Load Distance", "Standing Distance",
    "Walking Distance", "Jogging Distance", "Running Distance", "HI Distance", "Sprint Distance",
    "Sprint Efforts", "Sprint Dist Per Min", "High Speed Distance", "High Speed Efforts",
    "High Speed Distance Per Minute", "Impacts", "Athlete Tags", "Activity Tags", "Game Tags",
    "Athlete Participation Tags", "Period Tags",
]

# (nombre, dorsal, posición) — INVENTADOS
PLANTILLA = [
    ("Álvaro Montes", 1, "POR"), ("Rubén Salas", 13, "POR"),
    ("Iván Robles", 2, "LAT"), ("Marcos Peña", 3, "LAT"), ("Hugo Carmona", 22, "LAT"),
    ("Sergio Lagos", 4, "CEN"), ("Pablo Ferrer", 5, "CEN"), ("Adrián Toledo", 15, "CEN"),
    ("Daniel Rubio", 6, "MED"), ("Javier Ortega", 8, "MED"), ("Luis Navas", 10, "MED"),
    ("Mario Esteban", 14, "MED"), ("Óscar Vidal", 16, "MED"),
    ("Samuel Aranda", 18, "EXT"), ("Tomás Villar", 21, "EXT"), ("Diego Barrera", 7, "EXT"),
    ("Raúl Cuevas", 11, "EXT"),
    ("Carlos Duarte", 9, "DEL"), ("Nicolás Pardo", 19, "DEL"), ("Andrés Molina", 17, "DEL"),
    ("Jorge Lozano", 20, "MED"), ("Víctor Ramos", 23, "CEN"),
]

# Por minuto de "tarea intensa": distancia, HSR, sprint, acel, decel, player load, vel. máx (km/h)
PERFIL = {
    "POR": (55, 0.4, 0.05, 0.15, 0.15, 0.55, 24),
    "LAT": (105, 7.0, 1.8, 0.55, 0.60, 1.05, 32),
    "CEN": (95, 4.0, 0.8, 0.45, 0.55, 0.95, 30),
    "MED": (112, 6.0, 1.0, 0.60, 0.65, 1.10, 30),
    "EXT": (108, 9.0, 2.6, 0.60, 0.55, 1.05, 33),
    "DEL": (100, 7.0, 2.0, 0.55, 0.60, 1.00, 32),
}

# Microciclo con partido en domingo: (etiqueta MD, hora, periodos [(nombre, minutos, intensidad 0-1)])
MICROCICLO = {
    0: ("MD+1", "10:30", [("Calentamiento", 15, 0.30), ("Regenerativo", 25, 0.35)]),
    1: None,                                                                                    # martes libre
    2: ("MD-4", "10:00", [("Calentamiento", 15, 0.40), ("Fuerza y prevención", 15, 0.45),
                          ("Juego reducido 4v4", 20, 0.95), ("Posesión 8v8", 20, 0.85)]),
    3: ("MD-3", "10:00", [("Calentamiento", 15, 0.40), ("Ataque-defensa", 25, 0.80),
                          ("Partido 11v11", 30, 0.90)]),
    4: ("MD-2", "10:00", [("Calentamiento", 15, 0.40), ("Velocidad", 10, 0.75), ("Táctica", 30, 0.55)]),
    5: ("MD-1", "11:00", [("Calentamiento", 15, 0.35), ("Balón parado", 25, 0.40)]),
    6: ("MD", "12:00", [("Calentamiento", 20, 0.45), ("1ª parte", 47, 1.00), ("2ª parte", 48, 0.97)]),
}


@dataclass
class Jugador:
    nombre: str
    dorsal: int
    posicion: str
    forma: float
    titular: bool
    vmax_perfil: float


def _hhmmss(minutos: float) -> str:
    s = int(round(minutos * 60))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def generar(semanas: int, fin: date, rng: np.random.Generator) -> list[dict]:
    """Devuelve una lista de sesiones: {fecha, hora, md, filas: [fila CTR]}."""
    jugadores = [
        Jugador(n, d, p, float(rng.normal(1.0, 0.07)), titular=i % 2 == 0 or p == "EXT",
                vmax_perfil=PERFIL[p][6] * float(rng.normal(1.05, 0.02)))
        for i, (n, d, p) in enumerate(PLANTILLA)
    ]
    ultimo_domingo = fin - timedelta(days=(fin.weekday() - 6) % 7)
    inicio = ultimo_domingo - timedelta(days=7 * semanas - 1)
    sesiones = []

    for i in range((ultimo_domingo - inicio).days + 1):
        dia = inicio + timedelta(days=i)
        plan = MICROCICLO[dia.weekday()]
        if plan is None:
            continue
        md, hora, periodos = plan
        es_partido = md == "MD"
        semana_carga = 1.0 + 0.12 * np.sin(dia.toordinal() / 9)
        dias_al_final = (ultimo_domingo - dia).days
        filas = []
        for j in jugadores:
            if j.nombre == "Álvaro Montes" and not es_partido and rng.random() < 0.1:
                continue  # algún día suelto sin GPS
            # Demo: Villar vuelve de lesión → crónica baja, agudo:crónico alto (rojo)
            if j.nombre == "Tomás Villar" and 9 <= dias_al_final <= 24:
                continue
            if md == "MD+1" and not j.titular:
                periodos_j = [("Calentamiento", 15, 0.40), ("Compensatorio", 35, 0.80)]
            elif es_partido and not j.titular:
                entra = int(rng.integers(0, 35)) if rng.random() < 0.6 else 0
                periodos_j = [("Calentamiento", 20, 0.45)] + ([("2ª parte", entra, 0.97)] if entra else [])
            else:
                periodos_j = periodos
            dist, hsr, spr, acc, dec, pl, _ = PERFIL[j.posicion]
            # Demo: Carmona con molestias la última semana → carga reducida (ámbar por abajo)
            reduccion = 0.45 if j.nombre == "Hugo Carmona" and dias_al_final <= 6 else 1.0
            # Demo: Aranda con pico de HSR en los tres últimos días con sesión
            pico = j.nombre == "Samuel Aranda" and dias_al_final <= 2

            for n_periodo, (nombre_p, minutos, intensidad) in enumerate(periodos_j, start=1):
                mins = max(1.0, minutos * reduccion + rng.normal(0, 1.5))
                f = j.forma * semana_carga * intensidad * rng.normal(1.0, 0.08)
                alta = max(0.0, intensidad - 0.45) ** 1.6 * 2.2
                distancia = dist * mins * f
                hs = hsr * mins * alta * j.forma * rng.lognormal(0, 0.25)
                sp = spr * mins * alta * j.forma * rng.lognormal(0, 0.35)
                carga = pl * mins * f
                if pico and nombre_p != "Calentamiento":
                    hs, sp, carga = hs * 2.2, sp * 1.9, carga * 1.35
                hi = hs * 0.35
                aceleraciones = int(rng.poisson(acc * mins * f * 0.6))
                deceleraciones = int(rng.poisson(dec * mins * f * 0.6))
                vmax = min(36.5, j.vmax_perfil * (0.62 + 0.38 * intensidad) * rng.normal(1.0, 0.03))
                sprints = int(rng.poisson(max(0.01, spr * mins * alta / 18)))
                hs_esf = int(rng.poisson(max(0.01, hs / 25)))
                andando = distancia * rng.uniform(0.18, 0.25)
                parado = distancia * 0.01
                trote = distancia * rng.uniform(0.35, 0.45)
                corriendo = max(0.0, distancia - andando - parado - trote - hs - sp)
                filas.append({
                    "Player Name": j.nombre, "Period Name": nombre_p, "Period Number": n_periodo,
                    "Max Acceleration": rng.uniform(2.5, 4.2), "Max Deceleration": -rng.uniform(3.0, 5.5),
                    "Acceleration Efforts": aceleraciones, "Deceleration Efforts": deceleraciones,
                    "Accel + Decel Efforts": aceleraciones + deceleraciones,
                    "Accel + Decel Efforts Per Minute": (aceleraciones + deceleraciones) / mins,
                    "Duration": _hhmmss(mins), "Distance": distancia, "Player Load": carga,
                    "Max Velocity": vmax, "Max Vel (% Max)": 100 * vmax / j.vmax_perfil,
                    "Meterage Per Minute": distancia / mins, "Player Load Per Minute": carga / mins,
                    "Work/Rest Ratio": rng.uniform(0.3, 1.2),
                    **{c: 0 for c in ("Max Heart Rate", "Avg Heart Rate", "Max HR (% Max)", "Avg HR (% Max)",
                                      "HR Exertion", "Red Zone")},
                    **{f"Heart Rate Band {b} Duration": "00:00:00" for b in range(1, 7)},
                    "Energy": distancia * 0.075, "High Metabolic Load Distance": hs * 1.6 + aceleraciones * 4,
                    "Standing Distance": parado, "Walking Distance": andando, "Jogging Distance": trote,
                    "Running Distance": corriendo, "HI Distance": hi, "Sprint Distance": sp,
                    "Sprint Efforts": sprints, "Sprint Dist Per Min": sp / mins,
                    "High Speed Distance": hs, "High Speed Efforts": hs_esf,
                    "High Speed Distance Per Minute": hs / mins, "Impacts": int(rng.poisson(mins * 0.3)),
                    "Athlete Tags": "", "Activity Tags": md, "Game Tags": "",
                    "Athlete Participation Tags": "Full", "Period Tags": "",
                })
        filas = _con_fila_session(filas)
        sesiones.append({"fecha": dia, "hora": hora, "md": md, "filas": filas,
                         "n_periodos": max(len(periodos), 1)})
    return sesiones


SUMAN = ["Acceleration Efforts", "Deceleration Efforts", "Accel + Decel Efforts", "Distance", "Player Load",
         "Energy", "High Metabolic Load Distance", "Standing Distance", "Walking Distance", "Jogging Distance",
         "Running Distance", "HI Distance", "Sprint Distance", "Sprint Efforts", "High Speed Distance",
         "High Speed Efforts", "Impacts"]
MAXIMOS = ["Max Acceleration", "Max Velocity", "Max Vel (% Max)", "Work/Rest Ratio"]


def _con_fila_session(filas: list[dict]) -> list[dict]:
    """Como el CTR real: por cada jugador, una fila «Session» (periodo 0) con el total de sus periodos."""
    salida = []
    for nombre in dict.fromkeys(f["Player Name"] for f in filas):
        propias = [f for f in filas if f["Player Name"] == nombre]
        total = dict(propias[0])
        total.update({"Period Name": "Session", "Period Number": 0})
        for c in SUMAN:
            total[c] = sum(f[c] for f in propias)
        for c in MAXIMOS:
            total[c] = max(f[c] for f in propias)
        total["Max Deceleration"] = min(f["Max Deceleration"] for f in propias)
        mins = sum(_seg(f["Duration"]) for f in propias) / 60
        total["Duration"] = _hhmmss(mins)
        for c, base in [("Accel + Decel Efforts Per Minute", "Accel + Decel Efforts"),
                        ("Meterage Per Minute", "Distance"), ("Player Load Per Minute", "Player Load"),
                        ("Sprint Dist Per Min", "Sprint Distance"),
                        ("High Speed Distance Per Minute", "High Speed Distance")]:
            total[c] = total[base] / mins
        salida += [total] + propias
    return salida


def _fmt(v, excel_es: bool) -> str:
    if isinstance(v, float):
        v = f"{v:.2f}"
        return v.replace(".", ",") if excel_es else v
    return str(v)


def escribir_ctr(sesion: dict, ruta: Path, excel_es: bool) -> None:
    sep = ";" if excel_es else ","
    inicio = datetime.combine(sesion["fecha"], datetime.strptime(sesion["hora"], "%H:%M").time())
    duracion_s = int(max(sum(_seg(f["Duration"]) for f in sesion["filas"] if f["Period Number"] == 0) /
                         max(1, sum(1 for f in sesion["filas"] if f["Period Number"] == 0)), 1) * 2.5)
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=sep)
        w.writerow(["Date:", sesion["fecha"].strftime("%d/%m/%Y")])
        w.writerow(["Start Time:", inicio.strftime("%H:%M:%S")])
        w.writerow(["Unix Start Time:", int(inicio.timestamp())])
        w.writerow(["Duration:", duracion_s])
        w.writerow(["Num Players:", len({r["Player Name"] for r in sesion["filas"]})])
        w.writerow(["Num Periods:", sesion["n_periodos"]])
        w.writerow(["Num Parameters:", len(COLUMNAS) - 7])
        w.writerow(["Logo Path:", "https://ejemplo.invalid/logo.png"])
        w.writerow([])
        w.writerow(COLUMNAS + [""])
        for fila in sesion["filas"]:
            w.writerow([_fmt(fila[c], excel_es) for c in COLUMNAS] + [""])


def _seg(hhmmss: str) -> int:
    h, m, s = (int(x) for x in hhmmss.split(":"))
    return h * 3600 + m * 60 + s


def escribir_alias(ruta: Path) -> None:
    datos = {"jugadores": [{"nombre_catapult": n, "alias": n.split()[-1], "dorsal": d, "posicion": p}
                           for n, d, p in PLANTILLA]}
    cabecera = ("# Correspondencia entre el nombre en Catapult y el alias que se usa en el panel.\n"
                "# Jugadores INVENTADOS (datos sintéticos). El de los datos reales va en datos/reales/jugadores.yaml\n")
    ruta.write_text(cabecera + yaml.safe_dump(datos, allow_unicode=True, sort_keys=False), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--semanas", type=int, default=6)
    p.add_argument("--fin", type=date.fromisoformat, default=date(2026, 12, 13), help="último día (AAAA-MM-DD)")
    p.add_argument("--salida", type=Path, default=RAIZ / "datos" / "sinteticos")
    p.add_argument("--excel-es", action="store_true", help="separador ';' y coma decimal")
    p.add_argument("--semilla", type=int, default=SEMILLA)
    p.add_argument("--sin-alias", action="store_true", help="no reescribir config/jugadores.yaml")
    args = p.parse_args()

    sesiones = generar(args.semanas, args.fin, np.random.default_rng(args.semilla))
    args.salida.mkdir(parents=True, exist_ok=True)
    for s in sesiones:
        escribir_ctr(s, args.salida / f"ctr-report-{s['fecha']:%Y-%m-%d}.csv", args.excel_es)
    filas = sum(len(s["filas"]) for s in sesiones)
    print(f"{len(sesiones)} sesiones en {args.salida} · {filas} filas")
    if not args.sin_alias:
        escribir_alias(RAIZ / "config" / "jugadores.yaml")


if __name__ == "__main__":
    main()

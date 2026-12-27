<div align="center">

<a href="readme.md"><img src="docs/bandera-es.svg" alt="Español" title="Español" width="36"></a>
&nbsp;
<a href="readme.en.md"><img src="docs/bandera-uk.svg" alt="English" title="English" width="36"></a>

<table>
  <tr>
    <td align="center" width="220" height="160">
      <img src="frontend/public/icono.png" alt="LoadLab" width="180">
    </td>
  </tr>
</table>

# LoadLab

**Load and alert dashboard for the coaching staff**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy%202-003B57?logo=sqlite&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-calculations-150458?logo=pandas&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)
![uv](https://img.shields.io/badge/uv-package%20manager-DE5FE9?logo=uv&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-lint-D7FF64?logo=ruff&logoColor=black)
![pytest](https://img.shields.io/badge/pytest-tests-0A9EDC?logo=pytest&logoColor=white)

</div>

---

LoadLab imports the CTR reports exported by **Catapult OpenField**, stores the sessions in a database,
calculates **load**, the **acute:chronic workload ratio (ACWR)** and **spike alerts**, and shows it all on a website:
a daily traffic light, each player's progress and an Excel export. The idea is to no longer need the
"transformer" spreadsheet.

The app's interface, the code and the detailed documentation are in Spanish.

## What it does

1. **Imports** one or many CTRs (CSV). It detects the separator, the decimal mark and where the table starts, converts
   the units (m, min, km/h) and reads the date, time and session type (MD) from the file itself.
2. **Stores** each session in SQLite without duplicates: the same file is not imported twice, and a session that already
   exists is skipped. A player is the same player even if Catapult writes the name in different case or without accents.
3. **Calculates** the daily load, the acute and chronic loads (moving average or EWMA) and the acute:chronic ratio, with
   its zones (green, amber, red).
4. **Warns** about spikes: it compares the last few days with *the same point of the microcycle* in previous weeks,
   so that a match is not compared with recovery days.
5. **Displays** it on a website and **exports** it to Excel (sessions, traffic light and players).

Everything that depends on the club lives in YAML files: the CTR columns, the formulas, the windows and the thresholds
are changed there, without touching the code.

## Structure

```
LoadLab/
├── backend/                 API, importer and calculations (Python)
│   ├── config/
│   │   ├── mapeo_catapult.yaml   what each CTR column means
│   │   ├── calculos.yaml         load, acute:chronic, zones and alerts
│   │   └── jugadores.yaml        aliases of the synthetic players
│   ├── datos/
│   │   ├── sinteticos/           made-up CTRs, in the real format
│   │   └── reales/               club data (in .gitignore: never uploaded)
│   ├── src/panel/
│   │   ├── importador.py         CTR → one row per player and session
│   │   ├── mapeo.py              reads and validates mapeo_catapult.yaml
│   │   ├── nombres.py            compares and formats player names
│   │   ├── db.py                 SQLAlchemy models
│   │   ├── guardar.py            import → database
│   │   ├── consultas.py          database → DataFrames
│   │   ├── calculos.py           load, acute:chronic, zones and alerts
│   │   └── api.py                FastAPI endpoints
│   ├── scripts/                  generate synthetic CTRs, inspect a format, create aliases
│   └── tests/
└── frontend/                React + Vite
    └── src/
        ├── pantallas/            screens: Today, Player, Import, Sessions, Players
        └── componentes/          shared components: zones, alerts, states and charts
```

More detail (in Spanish) in [`backend/README.md`](backend/README.md) and [`frontend/README.md`](frontend/README.md).

## Getting started

You need [uv](https://docs.astral.sh/uv/) and Node.js.

```bash
# Terminal 1: the API (http://127.0.0.1:8000/docs)
cd backend
uv sync --extra dev
uv run uvicorn panel.api:app --reload

# Terminal 2: the website
cd frontend
npm install        # first time only
npm run dev
```

Open http://localhost:5173. In development, Vite forwards `/api/...` to the API, so there is no need to configure CORS.

The database is `backend/datos/panel.sqlite`; you can change it with the `PANEL_BD` environment variable.

### Try it with made-up data

```bash
cd backend
uv run python scripts/generar_csv_catapult.py         # 6 weeks of synthetic CTRs
uv run python -m panel.importador datos/sinteticos/   # reads the folder and prints a summary (stores nothing)
```

To store them in the database, upload them from the **Importar** (Import) screen of the website.

## API

| Method | Path | What it does |
|---|---|---|
| `GET` | `/salud` | Checks that the API responds |
| `POST` | `/importar` | Uploads one CTR |
| `POST` | `/importar/varios` | Uploads several CTRs; a bad one does not stop the others |
| `GET` | `/sesiones` | Sessions, from newest to oldest |
| `DELETE` | `/sesiones/{id}` | Deletes a session so that its corrected CTR can be uploaded |
| `GET` | `/jugadores` | Players |
| `PUT` | `/jugadores/{id}` | Changes alias, shirt number, position or active status |
| `GET` | `/hoy` | Traffic light for the last day with data, with its alerts |
| `GET` | `/jugadores/{id}/evolucion?dias=42` | A player's day-by-day progress |
| `GET` | `/export.xlsx?desde=…&hasta=…` | Excel file with sessions, traffic light and players |

The interactive documentation is at `/docs` while the API is running.

## Development

```bash
cd backend
uv run pytest            # tests
uv run ruff check src    # lint (includes Google-style docstrings)

cd ../frontend
npm test                 # frontend tests
```

## Real data

The club's CTRs and its `jugadores.yaml` go in `backend/datos/reales/`, which is in `.gitignore`, as are the
`.sqlite` files. **They are never uploaded to the repository.** The importer's summary does not show names; the
`--tabla` option does, so do not paste its output anywhere.

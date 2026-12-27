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

**Panel de carga y alertas para el cuerpo técnico**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy%202-003B57?logo=sqlite&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-c%C3%A1lculos-150458?logo=pandas&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)
![uv](https://img.shields.io/badge/uv-gestor-DE5FE9?logo=uv&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-lint-D7FF64?logo=ruff&logoColor=black)
![pytest](https://img.shields.io/badge/pytest-tests-0A9EDC?logo=pytest&logoColor=white)

</div>

---

LoadLab importa los informes CTR que exporta **Catapult OpenField**, guarda las sesiones en una base de datos,
calcula la **carga**, el **agudo:crónico (ACWR)** y las **alertas de pico**, y lo enseña todo en una web:
un semáforo diario, la evolución de cada jugador y un Excel exportable. La idea es que ya no haga falta
pasar por el Excel «transformador».

## Qué hace

1. **Importa** uno o muchos CTR (CSV). Detecta solo el separador, el decimal y dónde empieza la tabla, convierte
   las unidades (m, min, km/h) y saca la fecha, la hora y el tipo de sesión (MD) del propio archivo.
2. **Guarda** cada sesión en SQLite sin duplicados: el mismo archivo no se importa dos veces y una sesión que ya
   existe se salta. Un jugador es el mismo aunque Catapult lo escriba con otras mayúsculas o sin tildes.
3. **Calcula** la carga diaria, la carga aguda y la crónica (media móvil o EWMA) y el agudo:crónico, con sus zonas
   (verde, ámbar, rojo).
4. **Avisa** de los picos: compara los últimos días con *el mismo punto del microciclo* de las semanas anteriores,
   para que un partido no se compare con días de recuperación.
5. **Lo enseña** en una web y lo **exporta** a Excel (sesiones, semáforo y jugadores).

Todo lo que depende del club está en archivos YAML: las columnas del CTR, las fórmulas, las ventanas y los umbrales
se cambian ahí, sin tocar el código.

## Estructura

```
LoadLab/
├── backend/                 API, importador y cálculos (Python)
│   ├── config/
│   │   ├── mapeo_catapult.yaml   qué significa cada columna del CTR
│   │   ├── calculos.yaml         carga, agudo:crónico, zonas y alertas
│   │   └── jugadores.yaml        alias de los jugadores sintéticos
│   ├── datos/
│   │   ├── sinteticos/           CTR inventados, con el formato real
│   │   └── reales/               datos del club (en .gitignore: nunca se suben)
│   ├── src/panel/
│   │   ├── importador.py         CTR → una fila por jugador y sesión
│   │   ├── mapeo.py              lee y valida mapeo_catapult.yaml
│   │   ├── nombres.py            comparar y formatear nombres de jugadores
│   │   ├── db.py                 modelos de SQLAlchemy
│   │   ├── guardar.py            importación → base de datos
│   │   ├── consultas.py          base de datos → DataFrames
│   │   ├── calculos.py           carga, agudo:crónico, zonas y alertas
│   │   └── api.py                endpoints de FastAPI
│   ├── scripts/                  generar CTR sintéticos, ver un formato, crear alias
│   └── tests/
└── frontend/                React + Vite
    └── src/
        ├── pantallas/            Hoy, Jugador, Importar, Sesiones, Jugadores
        └── componentes/          Zona, Alertas, Estado, GraficaEvolucion
```

Más detalle en [`backend/README.md`](backend/README.md) y [`frontend/README.md`](frontend/README.md).

## Puesta en marcha

Hace falta [uv](https://docs.astral.sh/uv/) y Node.js.

```bash
# Terminal 1: la API (http://127.0.0.1:8000/docs)
cd backend
uv sync --extra dev
uv run uvicorn panel.api:app --reload

# Terminal 2: la web
cd frontend
npm install        # solo la primera vez
npm run dev
```

Abre http://localhost:5173. En desarrollo, Vite reenvía `/api/...` a la API, así que no hace falta configurar CORS.

La base de datos es `backend/datos/panel.sqlite`; se puede cambiar con la variable de entorno `PANEL_BD`.

### Probar con datos inventados

```bash
cd backend
uv run python scripts/generar_csv_catapult.py         # 6 semanas de CTR sintéticos
uv run python -m panel.importador datos/sinteticos/   # importa la carpeta y muestra un resumen
```

O súbelos desde la pantalla **Importar** de la web.

## API

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/salud` | Comprueba que la API responde |
| `POST` | `/importar` | Sube un CTR |
| `POST` | `/importar/varios` | Sube varios CTR; uno malo no frena a los demás |
| `GET` | `/sesiones` | Sesiones, de la más reciente a la más antigua |
| `DELETE` | `/sesiones/{id}` | Borra una sesión para poder subir su CTR corregido |
| `GET` | `/jugadores` | Jugadores |
| `PUT` | `/jugadores/{id}` | Cambia alias, dorsal, posición o alta/baja |
| `GET` | `/hoy` | Semáforo del último día con datos, con las alertas |
| `GET` | `/jugadores/{id}/evolucion?dias=42` | Evolución diaria de un jugador |
| `GET` | `/export.xlsx?desde=…&hasta=…` | Excel con sesiones, semáforo y jugadores |

La documentación interactiva está en `/docs` con la API arrancada.

## Desarrollo

```bash
cd backend
uv run pytest            # tests
uv run ruff check src    # lint (incluye docstrings en estilo Google)

cd ../frontend
npm test                 # tests del frontend
```

## Datos reales

Los CTR del club y su `jugadores.yaml` van en `backend/datos/reales/`, que está en `.gitignore`, igual que los
archivos `.sqlite`. **Nunca se suben al repositorio.** El resumen del importador no muestra nombres; la opción
`--tabla` sí, así que no pegues su salida en ningún sitio.

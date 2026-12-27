# LoadLab · backend

API, importador y cálculos del panel: **importa los CTR de Catapult, los guarda en SQLite, calcula cargas, agudo:crónico y alertas y lo sirve con FastAPI**, sin pasar por el Excel «transformador». La web está en [`../frontend`](../frontend/README.md).

> Todo lo que hay en `datos/sinteticos/` es **inventado**. Los datos reales del club van en `datos/reales/`, que está en `.gitignore` y no se sube nunca.

## Puesta en marcha

Todo se ejecuta desde `backend/`:

```bash
uv sync --extra dev
uv run pytest                                              # 168 tests
uv run ruff check src                                      # lint, docstrings en estilo Google incluidos
uv run python scripts/generar_csv_catapult.py              # 6 semanas de CTR sintéticos
uv run python -m panel.importador datos/sinteticos/        # importa la carpeta y resume (no guarda nada)
uv run uvicorn panel.api:app --reload                      # la API → http://127.0.0.1:8000/docs
```

La base de datos se elige con la variable de entorno `PANEL_BD`. Por defecto es `sqlite:///datos/panel.sqlite`, una ruta relativa a la carpeta desde la que se arranca: por eso hay que arrancar desde `backend/`. Los `.sqlite` están en `.gitignore`.

## Estructura

```
config/
  mapeo_catapult.yaml   ← qué significa cada columna del CTR de Catapult (ajustado al real)
  calculos.yaml         ← cargas, agudo:crónico, zonas y alertas
  jugadores.yaml        ← alias de los jugadores SINTÉTICOS
datos/
  reales/               ← CTR del club + jugadores.yaml real. En .gitignore: nunca a GitHub
  sinteticos/           ← CTR inventados, mismo formato que el real
src/panel/
  importador.py   ← CTR → una fila por jugador y sesión (sin tocar la base de datos)
  mapeo.py        ← lee y valida mapeo_catapult.yaml
  nombres.py      ← comparar nombres sin mayúsculas/tildes y escribirlos bien
  db.py           ← modelos de SQLAlchemy: jugadores, importaciones, sesiones, metricas_sesion
  guardar.py      ← resultado del importador → base de datos (todo o nada, sin duplicados)
  consultas.py    ← base de datos → DataFrame para los cálculos
  calculos.py     ← carga diaria, agudo:crónico, zonas, alertas y estado de «Hoy»
  api.py          ← endpoints de FastAPI
scripts/
  generar_csv_catapult.py   ← CTR sintéticos
  ver_formato.py            ← estructura de un CSV sin enseñar datos
  crear_alias.py            ← crea/actualiza el archivo de alias desde los CTR
tests/                  ← un archivo por módulo (test_api_*.py para cada grupo de endpoints)
```

## Cómo encajan las piezas

```
CTR (CSV) ─► importador ─► guardar ─► SQLite ─► consultas ─► calculos ─► api ─► frontend
               ▲ mapeo                                         ▲ calculos.yaml
```

Reglas al guardar (detalle en `guardar.py`):

- El mismo archivo (misma huella SHA-256) no se importa dos veces, salvo que se haya borrado su sesión.
- Una sesión que ya existe (misma fecha y hora) se salta, aunque venga en otro archivo. Para corregirla, bórrala en la pantalla **Sesiones** y sube el CTR nuevo.
- Un jugador que ya existe se reutiliza aunque Catapult lo escriba con otras mayúsculas o tildes; su alias no se cambia.
- Todo o nada: si algo falla a mitad, no se guarda nada de ese archivo.

## API

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/salud` | Comprueba que la API responde |
| `POST` | `/importar` | Sube un CTR (422 si no es válido) |
| `POST` | `/importar/varios` | Sube varios CTR; uno malo no frena a los demás |
| `GET` | `/sesiones` | Sesiones, de la más reciente a la más antigua, con cuántos jugadores tienen |
| `DELETE` | `/sesiones/{id}` | Borra una sesión para poder subir su CTR corregido |
| `GET` | `/jugadores` | Jugadores, por alias |
| `PUT` | `/jugadores/{id}` | Cambia alias, dorsal, posición o `activo`; solo lo que se envía |
| `GET` | `/hoy` | Semáforo del último día con datos (jugadores activos), rojos primero |
| `GET` | `/jugadores/{id}/evolucion?dias=42` | Carga, aguda, crónica y agudo:crónico día a día (7–365 días) |
| `GET` | `/export.xlsx?desde=…&hasta=…` | Excel con las hojas Sesiones, Hoy y Jugadores |

Los tests de la API sustituyen la base de datos por una temporal con `app.dependency_overrides` (ver `tests/test_api.py`).

## El formato del CTR de Catapult

- **Arriba, un bloque de información:** `Date:`, `Start Time:`, `Duration:`, `Num Players:`… La **fecha** y la **hora** de la sesión salen de aquí (`desde_cabecera: true` en el mapeo).
- **Después, la tabla:** una fila por jugador y periodo, 48 columnas (+1 vacía por la coma final).
- **`Activity Tags`** lleva el día respecto al partido (`MD+1`, `MD-4`… `MD`). De ahí sale el tipo de sesión (`tipos_sesion` en el mapeo).
- Las columnas «Per Minute» y los ratios **no se suman**: se recalcularán desde los totales.

## Con datos reales

```bash
uv run python -m panel.importador datos/reales/ --jugadores datos/reales/jugadores.yaml
```

Para guardarlos en la base de datos, súbelos desde la pantalla **Importar** de la web o con `POST /importar/varios`. La API no usa el archivo de jugadores: los alias se editan en la pantalla **Jugadores** (`PUT /jugadores/{id}`).

- El **resumen no muestra nombres**. `--tabla` sí los muestra: no lo pegues en ningún sitio.
- Si el importador avisa de una **fila TOTAL**, pon su nombre en `periodos.solo_fila_total`.
- Comprueba que la **fecha** sale bien (día/mes). Si no, cambia `dia_primero`.
- Ajusta `config/calculos.yaml` hasta que el agudo:crónico **coincida con el Excel del preparador físico**.

## Casos de demostración (datos sintéticos)

| Jugador | Qué le pasa | Qué muestra el panel |
|---|---|---|
| Samuel Aranda (#18, extremo) | Pico de HSR y sprint en los últimos 3 días | Verde por agudo:crónico, pero **alerta de pico de HSR** |
| Tomás Villar (#21, extremo) | Vuelve de lesión tras dos semanas sin entrenar | **Rojo**: agudo:crónico > 1,5 |
| Hugo Carmona (#22, lateral) | Carga reducida la última semana | **Ámbar** por abajo: agudo:crónico < 0,8 |

Las alertas de pico comparan los últimos 3 días con **el mismo punto del microciclo** de las 4 semanas anteriores (viernes-domingo con viernes-domingo), para que un partido no se compare con días de recuperación.

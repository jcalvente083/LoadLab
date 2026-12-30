# Frontend del panel

React + Vite + Tailwind, con el mismo estilo oscuro que AcuteLab. Habla con la API de FastAPI.

## Arrancar en local

Dos terminales:

```bash
# 1. La API (desde LoadLab/backend/)
uv run uvicorn panel.api:app --reload

# 2. El frontend (desde LoadLab/frontend/)
npm install        # solo la primera vez
npm run dev
```

Abre http://localhost:5173

En desarrollo, Vite reenvía todo lo que empieza por `/api` a la API (puerto 8000):
`/api/hoy` → `http://127.0.0.1:8000/hoy`. Ver `vite.config.js`.

## Pantallas

| Ruta | Pantalla | Endpoint |
|---|---|---|
| `#/hoy` | Semáforo con filtros por zona y alertas con su origen | `GET /hoy` |
| `#/jugador/17` | Evolución: carga diaria, aguda/crónica y agudo:crónico con las bandas de zonas | `GET /jugadores/{id}/evolucion` |
| `#/importar` | Arrastrar uno o muchos CTR | `POST /importar/varios` |
| `#/sesiones` | Lista de sesiones con su MD, y borrarlas | `GET/DELETE /sesiones` |
| `#/jugadores` | Editar alias, dorsal, posición y bajas | `GET/PUT /jugadores` |
| (cabecera) | Descargar Excel | `GET /export.xlsx` |

## Estructura

```
src/
  main.jsx            arranque
  App.jsx             cabecera, menú y navegación (con la parte # de la URL)
  api.js              todas las llamadas a la API
  cargar.js           carga de datos cancelable para las pantallas
  formato.js          números y fechas en español, zonas y umbrales
  estilos.css         el tema (las clases de Tailwind van en cada componente)
  componentes/        Zona, Alertas, Estado (cargando/error/vacío), GraficaEvolucion (recharts), ui (tarjetas, tablas, botones)
  pantallas/          Hoy, Jugador, Importar, Sesiones, Jugadores
```

## A tener en cuenta

- Los umbrales de las bandas de la gráfica (`UMBRALES_ACWR` en `formato.js`) tienen que coincidir con
  `backend/config/calculos.yaml`. Más adelante, la API podría devolverlos.
- `npm run build` genera la versión para producción en `dist/` (la servirá Docker más adelante).

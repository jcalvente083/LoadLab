"""API del panel (FastAPI).

Arrancar en local:
    uv run uvicorn panel.api:app --reload
y abrir http://127.0.0.1:8000/docs  → documentación automática, desde donde se puede probar todo.

La base de datos se elige con la variable de entorno PANEL_BD
(por defecto, el archivo datos/panel.sqlite; los .sqlite están en .gitignore).

Especificación: tests/test_api.py, tests/test_api_jugadores.py,
tests/test_api_hoy.py, tests/test_api_varios.py, tests/test_api_evolucion.py
y tests/test_api_export.py
"""

from __future__ import annotations

import io
import logging
import math
import os
from collections.abc import Iterator
from datetime import date, datetime
from typing import Annotated, Literal

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from panel.calculos import agudo_cronico, carga_diaria, cargar_config, estado_hoy, zona
from panel.consultas import cargar_sesiones
from panel.db import Jugador, MetricasSesion, Sesion, crear_motor, crear_tablas
from panel.guardar import guardar_importacion
from panel.importador import ErrorImportacion, importar_csv

URL_BD = os.environ.get("PANEL_BD", "sqlite:///datos/panel.sqlite")
motor = crear_motor(URL_BD)
logger = logging.getLogger(__name__)

app = FastAPI(title="LoadLab")
# CORS: qué webs pueden llamar a la API desde el navegador.
# En producción, la dirección del frontend (p. ej. el de Vercel), separadas por comas si son varias.
ORIGENES_PERMITIDOS = [
    origen.strip()
    for origen in os.environ.get("PANEL_CORS_ORIGENES", "http://localhost:5173").split(",")
    if origen.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENES_PERMITIDOS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)
config_calculos = cargar_config()  # config/calculos.yaml


# ---------------------------------------------------------------------
# Conexión a la base de datos (una sesión de BD por petición)
# ---------------------------------------------------------------------
def obtener_bd() -> Iterator[Session]:
    """Da una sesión de base de datos a cada petición que la pida con ``Depends(obtener_bd)``.

    Con «yield»: lo de antes del yield se ejecuta al llegar la petición, el endpoint usa la
    sesión, y al terminar la petición se cierra sola (gracias al «with»).
    Los tests la sustituyen por una base de datos de prueba (app.dependency_overrides).

    Yields:
        La sesión de SQLAlchemy. Antes, crea las tablas que falten.
    """
    crear_tablas(motor)
    with Session(motor) as bd:
        yield bd


# Atajo para pedir la sesión de BD en cada endpoint: bd: BD
BD = Annotated[Session, Depends(obtener_bd)]


# ---------------------------------------------------------------------
# Modelos de respuesta (Pydantic): qué devuelve cada endpoint, con sus tipos
# FastAPI los usa para validar la respuesta y para la documentación de /docs
# ---------------------------------------------------------------------
class ImportacionRespuesta(BaseModel):
    """Resumen de la importación de un CTR (ver ResumenGuardado).

    Attributes:
        archivo: Nombre del archivo subido.
        importacion_id: Id de la importación (la nueva o la que ya existía).
        nueva: False si el archivo ya estaba importado.
        sesiones_nuevas: Sesiones creadas.
        sesiones_ya_existentes: Sesiones que se han saltado porque ya estaban.
        jugadores_nuevos: Jugadores creados.
        filas_guardadas: Filas de metricas_sesion creadas.
        avisos: Avisos del importador.
    """

    archivo: str
    importacion_id: int
    nueva: bool
    sesiones_nuevas: int
    sesiones_ya_existentes: int
    jugadores_nuevos: int
    filas_guardadas: int
    avisos: list[str]


class ResultadoArchivo(BaseModel):
    """Qué ha pasado con UN archivo dentro de un lote.

    Attributes:
        archivo: Nombre del archivo.
        ok: True si se importó bien.
        error: El mensaje, si no era un CTR válido.
        importacion: El resumen, si se importó bien.
    """

    archivo: str
    ok: bool
    error: str | None = None
    importacion: ImportacionRespuesta | None = None


class LoteRespuesta(BaseModel):
    """Resumen de un lote de archivos.

    Attributes:
        importados: Archivos importados bien (también los que ya estaban).
        con_error: Archivos que no eran un CTR válido.
        sesiones_nuevas: Sesiones creadas entre todos.
        filas_guardadas: Filas de metricas_sesion creadas entre todos.
        archivos: Resultado de cada archivo, en el mismo orden en que llegaron.
    """

    importados: int
    con_error: int
    sesiones_nuevas: int
    filas_guardadas: int
    archivos: list[ResultadoArchivo]


class SesionRespuesta(BaseModel):
    """Una sesión del listado.

    Attributes:
        id: Id de la sesión.
        fecha: Día.
        hora: Hora de inicio o ``única``.
        md: Día del microciclo, si se conoce.
        tipo: Tipo de sesión.
        jugadores: Cuántos jugadores tienen métricas en ella.
    """

    id: int
    fecha: date
    hora: str
    md: str | None
    tipo: str
    jugadores: int


class JugadorRespuesta(BaseModel):
    """Lo que devuelve la API de cada jugador (los campos de Jugador)."""

    # Permite crear la respuesta directamente desde un objeto Jugador de SQLAlchemy:
    # así el endpoint puede devolver el Jugador tal cual y FastAPI coge sus atributos.
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre_catapult: str
    alias: str
    dorsal: int | None
    posicion: str | None
    activo: bool


class JugadorCambios(BaseModel):
    """Lo que se puede ENVIAR para cambiar un jugador. Todo opcional: solo se cambia lo que se manda.

    Attributes:
        alias: Nuevo alias (no vacío; sin espacios en los extremos).
        dorsal: Nuevo dorsal, de 1 a 99.
        posicion: Nueva posición.
        activo: Alta (True) o baja (False).
    """

    # Si llega un campo que no está aquí (p. ej. nombre_catapult), error 422 en vez de ignorarlo.
    model_config = ConfigDict(extra="forbid")

    # alias y activo se pueden omitir, pero no mandar a null: por eso no son «| None»
    alias: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] = None
    dorsal: int | None = Field(default=None, ge=1, le=99)
    posicion: str | None = None
    activo: bool = None


class Alerta(BaseModel):
    """Una alerta de un jugador (ver calculos.alerta()).

    Attributes:
        origen: «regla» (umbrales de calculos.yaml) o «modelo» (predicción, más adelante).
        tipo: Qué la ha generado (p. ej. ``acwr`` o ``pico``).
        nivel: «alta» (rojo) o «aviso» (ámbar).
        texto: Texto de la alerta, sin el nombre del jugador.
    """

    # Literal: el campo solo puede tener esos valores exactos (si no, error de validación)
    origen: Literal["regla", "modelo"]
    tipo: str
    nivel: Literal["alta", "aviso"]
    texto: str


class EstadoJugador(BaseModel):
    """Situación de un jugador en el semáforo de /hoy. Los números van redondeados a 2 decimales.

    Attributes:
        jugador_id: Id del jugador.
        alias: Alias del jugador.
        zona: Zona del semáforo.
        acwr: Agudo:crónico, o None si no hay histórico suficiente.
        carga_hoy: Carga del último día con datos.
        aguda: Carga aguda.
        cronica: Carga crónica.
        alertas: Sus alertas.
    """

    jugador_id: int
    alias: str
    zona: Literal["rojo", "ambar", "verde", "sin_datos"]
    acwr: float | None
    carga_hoy: float | None
    aguda: float | None
    cronica: float | None
    alertas: list[Alerta]


class HoyRespuesta(BaseModel):
    """Respuesta de /hoy.

    Attributes:
        fecha: Último día con datos; None si aún no hay datos.
        jugadores: Un elemento por jugador activo, los rojos primero.
    """

    fecha: date | None
    jugadores: list[EstadoJugador]


class DiaEvolucion(BaseModel):
    """Un día en la evolución de un jugador (también los días sin sesión, con carga 0).

    Attributes:
        fecha: Día.
        carga: Carga del día.
        aguda: Carga aguda.
        cronica: Carga crónica.
        acwr: Agudo:crónico.
        zona: Zona del semáforo (calculada con el agudo:crónico sin redondear).
        md: Día del microciclo, si ese día hubo sesión con MD.
    """

    fecha: date
    carga: float | None
    aguda: float | None
    cronica: float | None
    acwr: float | None
    zona: Literal["rojo", "ambar", "verde", "sin_datos"]
    md: str | None


class EvolucionRespuesta(BaseModel):
    """Respuesta de /jugadores/{jugador_id}/evolucion.

    Attributes:
        jugador_id: Id del jugador.
        alias: Alias del jugador.
        metrica: Con qué métrica se calcula la carga (config/calculos.yaml).
        dias: Los días pedidos, del más antiguo al más reciente.
    """

    jugador_id: int
    alias: str
    metrica: str
    dias: list[DiaEvolucion]


def redondear(valor) -> float | None:
    """Prepara un número para el JSON: NaN → None (en JSON no existe NaN) y el resto, a 2 decimales.

    ``redondear(1.23456)`` → 1.23 · ``redondear(float("nan"))`` → None · ``redondear(None)`` → None

    Args:
        valor: Número (de Python o de numpy), NaN o None.

    Returns:
        El número redondeado a 2 decimales, o None.
    """
    if valor is None:
        return None
    if math.isnan(valor):
        return None
    return round(float(valor), 2)


# ---------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------
@app.get("/salud")
def salud():
    """Comprueba que la API responde.

    Returns:
        ``{"estado": "ok"}``.
    """
    return {"estado": "ok"}


def procesar_csv(contenido: bytes, nombre: str, bd: Session) -> ImportacionRespuesta:
    """Importa y guarda UN CSV. Lo usan /importar y /importar/varios.

    Los alias no se leen del archivo de jugadores (``alias={}``): en la API se gestionan con
    PUT /jugadores/{jugador_id}.

    Args:
        contenido: Contenido del CSV.
        nombre: Nombre del archivo.
        bd: Sesión de base de datos.

    Returns:
        El resumen de la importación.

    Raises:
        ErrorImportacion: Si no es un CTR válido. No se captura: decide quien la llama
            (/importar responde 422; /importar/varios lo apunta y sigue con el siguiente).
    """
    # resultado: lo que devuelve el importador · resumen: lo que se ha guardado en la BD
    resultado = importar_csv(contenido, alias={})
    resumen = guardar_importacion(bd, resultado, nombre)
    return ImportacionRespuesta(archivo=nombre, avisos=resultado.avisos, **vars(resumen))


@app.post("/importar", response_model=ImportacionRespuesta)
async def importar(archivo: UploadFile, bd: BD):
    """Sube un CTR de Catapult y lo guarda en la base de datos.

    Args:
        archivo: El CSV subido.
        bd: Sesión de base de datos.

    Returns:
        El resumen de la importación.

    Raises:
        HTTPException: 422 si no es un CTR válido.
    """
    contenido = await archivo.read()
    try:
        return procesar_csv(contenido, archivo.filename, bd)
    except ErrorImportacion as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@app.post("/importar/varios", response_model=LoteRespuesta)
async def importar_varios(archivos: list[UploadFile], bd: BD):
    """Sube varios CTR a la vez (p. ej. una semana o el histórico). Un archivo malo no frena a los demás.

    Args:
        archivos: Los CSV subidos.
        bd: Sesión de base de datos.

    Returns:
        El resumen del lote, con el resultado de cada archivo.
    """
    # Cada archivo es su propia transacción (guardar_importacion hace commit al final de cada uno):
    # si el tercero falla, los dos primeros ya están guardados.
    resultados = []
    for archivo in archivos:
        contenido = await archivo.read()
        try:
            importacion = procesar_csv(contenido, archivo.filename, bd)
            resultados.append(ResultadoArchivo(archivo=archivo.filename, ok=True, importacion=importacion))
        except ErrorImportacion as e:
            resultados.append(ResultadoArchivo(archivo=archivo.filename, ok=False, error=str(e)))
        except Exception:  # un fallo nuestro tampoco puede dejar el lote a medias; el detalle, al registro
            logger.exception("Fallo inesperado al importar un archivo del lote")
            resultados.append(
                ResultadoArchivo(archivo=archivo.filename, ok=False, error="Error inesperado al importar el archivo.")
            )

    buenos = [resultado.importacion for resultado in resultados if resultado.ok]
    return LoteRespuesta(
        importados=len(buenos),
        con_error=len(resultados) - len(buenos),
        sesiones_nuevas=sum(importacion.sesiones_nuevas for importacion in buenos),
        filas_guardadas=sum(importacion.filas_guardadas for importacion in buenos),
        archivos=resultados,
    )


@app.get("/sesiones", response_model=list[SesionRespuesta])
def listar_sesiones(bd: BD):
    """Lista todas las sesiones, de la más reciente a la más antigua, con cuántos jugadores tienen.

    Args:
        bd: Sesión de base de datos.

    Returns:
        Las sesiones.
    """
    consulta = (
        select(Sesion, func.count(MetricasSesion.id))
        .outerjoin(Sesion.metricas)
        .group_by(Sesion.id)
        .order_by(Sesion.fecha.desc(), Sesion.hora.desc())
    )
    return [
        SesionRespuesta(
            id=sesion.id,
            fecha=sesion.fecha,
            hora=sesion.hora,
            md=sesion.md,
            tipo=sesion.tipo,
            jugadores=n_jugadores,
        )
        for sesion, n_jugadores in bd.execute(consulta)
    ]


@app.delete("/sesiones/{sesion_id}", status_code=204)
def borrar_sesion(sesion_id: int, bd: BD):
    """Borra una sesión y sus métricas, p. ej. para volver a subir su CTR corregido.

    Los jugadores no se borran. El archivo del que salió se puede volver a importar.

    Args:
        sesion_id: Id de la sesión.
        bd: Sesión de base de datos.

    Raises:
        HTTPException: 404 si la sesión no existe.
    """
    sesion = bd.get(Sesion, sesion_id)
    if sesion is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada")
    bd.execute(delete(MetricasSesion).where(MetricasSesion.sesion_id == sesion_id))
    bd.delete(sesion)
    bd.commit()


@app.get("/jugadores", response_model=list[JugadorRespuesta])
def listar_jugadores(bd: BD):
    """Lista todos los jugadores (también los dados de baja), por alias sin distinguir mayúsculas.

    Args:
        bd: Sesión de base de datos.

    Returns:
        Los objetos Jugador; FastAPI los convierte en JugadorRespuesta.
    """
    jugadores = bd.scalars(select(Jugador).order_by(func.lower(Jugador.alias))).all()
    return jugadores


@app.put("/jugadores/{jugador_id}", response_model=JugadorRespuesta)
def cambiar_jugador(jugador_id: int, cambios: JugadorCambios, bd: BD):
    """Cambia alias, dorsal, posición o activo. Solo se cambia lo que se envía.

    Args:
        jugador_id: Id del jugador.
        cambios: Los campos que se cambian.
        bd: Sesión de base de datos.

    Returns:
        El jugador ya cambiado.

    Raises:
        HTTPException: 404 si el jugador no existe.
    """
    jugador = bd.get(Jugador, jugador_id)
    if jugador is None:
        raise HTTPException(status_code=404, detail="Jugador no encontrado")

    # exclude_unset: solo los campos que venían en el JSON
    for campo, valor in cambios.model_dump(exclude_unset=True).items():
        setattr(jugador, campo, valor)
    bd.commit()
    return jugador


@app.get("/hoy", response_model=HoyRespuesta)
def hoy(bd: BD):
    """Devuelve el semáforo: situación de cada jugador activo el último día con datos, con sus alertas.

    Args:
        bd: Sesión de base de datos.

    Returns:
        La fecha y los jugadores, los rojos primero. Sin datos: fecha None y lista vacía.
    """
    sesiones = cargar_sesiones(bd)
    if sesiones.empty:
        return HoyRespuesta(fecha=None, jugadores=[])

    # estado_hoy() trabaja con los ids; el alias se pone al construir la respuesta
    alias_por_id = dict(zip(sesiones["jugador"], sesiones["alias"]))
    estado = estado_hoy(sesiones, config_calculos)  # ya viene ordenado: rojos primero

    jugadores = []
    for _, fila in estado.iterrows():
        jugador_id = int(fila["jugador"])  # int(): pandas da enteros de numpy
        jugadores.append(
            EstadoJugador(
                jugador_id=jugador_id,
                alias=alias_por_id[jugador_id],
                zona=fila["zona"],
                acwr=redondear(fila["acwr"]),
                carga_hoy=redondear(fila["carga_hoy"]),
                aguda=redondear(fila["aguda"]),
                cronica=redondear(fila["cronica"]),
                alertas=fila["alertas"],
            )
        )

    return HoyRespuesta(fecha=sesiones["fecha"].max().date(), jugadores=jugadores)


@app.get("/jugadores/{jugador_id}/evolucion", response_model=EvolucionRespuesta)
def evolucion(jugador_id: int, bd: BD, dias: Annotated[int, Query(ge=7, le=365)] = 42):
    """Devuelve la evolución día a día de un jugador: carga, aguda, crónica y agudo:crónico.

    «dias» es un PARÁMETRO DE CONSULTA: va en la URL después de «?»  →  /jugadores/17/evolucion?dias=28
    Query(ge=7, le=365) lo valida como el Field de JugadorCambios: fuera de rango, error 422.

    Args:
        jugador_id: Id del jugador. También vale uno dado de baja.
        bd: Sesión de base de datos.
        dias: Cuántos días, contando hacia atrás desde el último con datos del equipo, como en /hoy (o
            desde la última sesión del jugador, si está de baja). Si no se pone, vale 42
            (seis semanas).

    Returns:
        La evolución. Sin sesiones del jugador: lista de días vacía.

    Raises:
        HTTPException: 404 si el jugador no existe.
    """
    jugador = bd.get(Jugador, jugador_id)
    if jugador is None:
        raise HTTPException(status_code=404, detail="Jugador no encontrado")

    # Un jugador activo: hasta el mismo día que el semáforo, aunque lleve días sin entrenar.
    # Uno dado de baja también puede consultar su historia, que acaba en su última sesión.
    sesiones = cargar_sesiones(bd, solo_activos=jugador.activo)
    ultimo_dia = sesiones["fecha"].max() if jugador.activo and not sesiones.empty else None
    sesiones = sesiones[sesiones["jugador"] == jugador_id]
    if sesiones.empty:
        return EvolucionRespuesta(
            jugador_id=jugador_id,
            alias=jugador.alias,
            metrica=config_calculos.metrica,
            dias=[],
        )

    # Lo mismo que hace estado_hoy por dentro, pero para todos los días (tablas días × jugadores)
    diaria = carga_diaria(sesiones, config_calculos.metrica, config_calculos.dias_sin_sesion, ultimo_dia)
    ac = agudo_cronico(diaria, config_calculos)
    md_por_dia = sesiones.groupby("fecha")["md"].first()

    # diaria.index[-dias:] → los últimos «dias» días (o todos, si hay menos)
    ultimos_dias = []
    for fecha in diaria.index[-dias:]:
        acwr_crudo = ac["acwr"].at[fecha, jugador_id]  # sin redondear: la zona se calcula con este
        md = md_por_dia.get(fecha)
        md = md if isinstance(md, str) else None  # pandas puede dar NaN en vez de None
        ultimos_dias.append(
            DiaEvolucion(
                fecha=fecha.date(),
                carga=redondear(diaria.at[fecha, jugador_id]),
                aguda=redondear(ac["aguda"].at[fecha, jugador_id]),
                cronica=redondear(ac["cronica"].at[fecha, jugador_id]),
                acwr=redondear(acwr_crudo),
                zona=zona(acwr_crudo, config_calculos),
                md=md,
            )
        )

    return EvolucionRespuesta(
        jugador_id=jugador_id,
        alias=jugador.alias,
        metrica=config_calculos.metrica,
        dias=ultimos_dias,
    )


# ---------------------------------------------------------------------
# Exportar a Excel
# ---------------------------------------------------------------------
# Columnas del DataFrame de cargar_sesiones → cabeceras legibles en el Excel (en este orden)
COLUMNAS_EXCEL = {
    "fecha": "Fecha",
    "sesion": "Hora",
    "md": "MD",
    "tipo": "Tipo",
    "alias": "Jugador",
    "duracion_min": "Duración (min)",
    "distancia_m": "Distancia (m)",
    "player_load": "Player Load",
    "hsr_m": "HSR (m)",
    "hsr_esfuerzos": "Esfuerzos HSR",
    "hi_m": "Alta intensidad (m)",
    "hmld_m": "HMLD (m)",
    "sprint_m": "Sprint (m)",
    "sprints": "Sprints",
    "aceleraciones": "Aceleraciones",
    "deceleraciones": "Deceleraciones",
    "impactos": "Impactos",
    "vel_max_kmh": "Vel. máx. (km/h)",
    "vel_max_pct": "Vel. máx. (% perfil)",
}
COLUMNAS_HOY = ["Jugador", "Zona", "Agudo:crónico", "Carga hoy", "Aguda (7 d)", "Crónica (28 d)", "Alertas"]
COLUMNAS_JUGADORES = ["Jugador", "Nombre en Catapult", "Dorsal", "Posición", "Activo"]
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@app.get("/export.xlsx")
def exportar_excel(bd: BD, desde: date | None = None, hasta: date | None = None):
    """Descarga un Excel con tres hojas: Sesiones, Hoy y Jugadores.

    Es lo que el preparador físico podrá abrir en Excel o conectar a Tableau, como hace ahora con su BBDD.
    La hoja Sesiones solo incluye jugadores activos y es la única que filtran las fechas; las hojas
    Hoy y Jugadores son siempre las actuales.

    Args:
        bd: Sesión de base de datos.
        desde: Primer día incluido, p. ej. ``?desde=2026-12-07``. Opcional.
        hasta: Último día incluido, p. ej. ``&hasta=2026-12-13``. Opcional.

    Returns:
        El archivo .xlsx como descarga (``Content-Disposition: attachment``).
    """
    # Hoja «Sesiones»: una fila por jugador y sesión, con cabeceras legibles
    sesiones = cargar_sesiones(bd)
    if desde:
        sesiones = sesiones[sesiones["fecha"] >= pd.Timestamp(desde)]
    if hasta:
        sesiones = sesiones[sesiones["fecha"] <= pd.Timestamp(hasta)]
    hoja_sesiones = sesiones[list(COLUMNAS_EXCEL)].rename(columns=COLUMNAS_EXCEL)

    # Hoja «Hoy»: se llama al endpoint hoy(), así el Excel dice lo mismo que el semáforo.
    # Ojo: el resultado NO se puede llamar «hoy» (taparía la función y daría UnboundLocalError)
    semaforo = hoy(bd)
    filas_hoy = []
    for jugador in semaforo.jugadores:
        filas_hoy.append(
            {
                "Jugador": jugador.alias,
                "Zona": jugador.zona,
                "Agudo:crónico": jugador.acwr,
                "Carga hoy": jugador.carga_hoy,
                "Aguda (7 d)": jugador.aguda,
                "Crónica (28 d)": jugador.cronica,
                "Alertas": "; ".join(alerta.texto for alerta in jugador.alertas),
            }
        )
    hoja_hoy = pd.DataFrame(filas_hoy, columns=COLUMNAS_HOY)  # columns: cabeceras aunque esté vacía

    # Hoja «Jugadores»
    filas_jugadores = []
    for jugador in listar_jugadores(bd):
        filas_jugadores.append(
            {
                "Jugador": jugador.alias,
                "Nombre en Catapult": jugador.nombre_catapult,
                "Dorsal": jugador.dorsal,
                "Posición": jugador.posicion,
                "Activo": jugador.activo,
            }
        )
    hoja_jugadores = pd.DataFrame(filas_jugadores, columns=COLUMNAS_JUGADORES)

    # El Excel se escribe en memoria: no se crea ningún archivo en el disco
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as excel:
        hoja_sesiones.to_excel(excel, sheet_name="Sesiones", index=False)
        hoja_hoy.to_excel(excel, sheet_name="Hoy", index=False)
        hoja_jugadores.to_excel(excel, sheet_name="Jugadores", index=False)

    # Content-Disposition: attachment → el navegador lo descarga con ese nombre
    nombre = f"loadlab_{datetime.now():%Y-%m-%d}.xlsx"
    return Response(
        content=buffer.getvalue(),
        media_type=XLSX,
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )

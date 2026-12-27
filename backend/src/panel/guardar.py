"""Pasa lo que devuelve el importador a la base de datos.

    resultado = importar_csv("datos/reales/ctr-report-sesin-9.csv")
    with Session(motor) as bd:
        resumen = guardar_importacion(bd, resultado, "ctr-report-sesin-9.csv")

Reglas:
    · El mismo archivo (misma huella) no se importa dos veces, salvo que ya no quede ninguna sesión suya
      (p. ej. porque se ha borrado para corregirla).
    · Una sesión que ya existe (misma fecha y hora) se salta, aunque venga en otro archivo.
    · Un jugador que ya existe se reutiliza, aunque Catapult lo escriba con otras mayúsculas o tildes.
    · Un jugador nuevo recibe el alias del archivo de jugadores o, si no tiene, su apellido (con la
      inicial, o el nombre entero, si ese alias ya lo lleva otro).
    · El alias de un jugador que ya existe NO se cambia (lo que diga la base de datos manda).
    · Todo o nada: si algo falla a mitad, no se guarda nada.

Especificación: tests/test_guardar.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from panel.db import Importacion, Jugador, MetricasSesion, Sesion
from panel.importador import ResultadoImportacion
from panel.nombres import alias_por_defecto, clave_nombre, formatear_nombre

# Las columnas de MetricasSesion que vienen del importador con el mismo nombre
METRICAS = ["duracion_min", "distancia_m", "player_load", "hsr_m", "hsr_esfuerzos", "hi_m", "hmld_m",
            "sprint_m", "sprints", "aceleraciones", "deceleraciones", "impactos", "vel_max_kmh", "vel_max_pct"]


def alias_libre(nombre: str, usados: set[str]) -> str:
    """Elige el alias de un jugador nuevo sin repetir el de otro.

    ``Pérez`` → si ya lo lleva otro, ``Pérez L.`` → si también, ``Luis Pérez``.

    Args:
        nombre: Nombre completo, bien escrito.
        usados: Claves (ver clave_nombre()) de los alias que ya existen.

    Returns:
        El alias.
    """
    apellido = alias_por_defecto(nombre)
    for alias in (apellido, f"{apellido} {nombre[0]}."):
        if clave_nombre(alias) not in usados:
            return alias
    return nombre


@dataclass
class ResumenGuardado:
    """Lo que ha pasado al guardar. La API se lo enseñará al usuario.

    Attributes:
        importacion_id: Id de la importación (la nueva o la que ya existía).
        nueva: False si el archivo ya estaba importado.
        sesiones_nuevas: Sesiones creadas.
        sesiones_ya_existentes: Sesiones que se han saltado porque ya estaban.
        jugadores_nuevos: Jugadores creados.
        filas_guardadas: Filas de metricas_sesion creadas.
    """

    importacion_id: int
    nueva: bool
    sesiones_nuevas: int = 0
    sesiones_ya_existentes: int = 0
    jugadores_nuevos: int = 0
    filas_guardadas: int = 0


def a_nulo(valor):
    """Convierte NaN en None.

    pandas marca los vacíos como NaN («not a number»). En la base de datos queremos NULL (None).

    ``a_nulo(3.5)`` → 3.5 · ``a_nulo(float("nan"))`` → None · ``a_nulo(None)`` → None ·
    ``a_nulo("MD")`` → ``"MD"``

    Args:
        valor: Cualquier valor.

    Returns:
        None si el valor es un float NaN; si no, el mismo valor.
    """
    if isinstance(valor, float) and math.isnan(valor):
        return None
    return valor


def guardar_importacion(bd: Session, resultado: ResultadoImportacion, archivo: str) -> ResumenGuardado:
    """Guarda en la base de datos lo que devuelve el importador, siguiendo las reglas del módulo.

    Hace commit al terminar. Si algo falla, hace rollback y no queda nada de esta importación.

    Args:
        bd: Sesión de SQLAlchemy.
        resultado: Lo que devuelve importar_csv().
        archivo: Nombre del archivo, para guardarlo en la importación.

    Returns:
        El resumen de lo guardado. Si el archivo ya estaba importado, ``nueva`` es False y no se
        guarda nada.

    Raises:
        Exception: Cualquier error al guardar se vuelve a lanzar después del rollback.
    """
    # 1. ¿Ya se importó este archivo?
    existente = bd.scalar(select(Importacion).where(Importacion.huella == resultado.huella))
    if existente and existente.sesiones:
        return ResumenGuardado(importacion_id=existente.id, nueva=False)

    try:
        # 2. La importación (flush: ya tiene id, pero el rollback la puede deshacer)
        imp = existente  # se importó, pero no queda ninguna sesión suya: se vuelve a usar
        if imp is None:
            imp = Importacion(archivo=archivo, huella=resultado.huella, n_filas=resultado.filas_leidas)
            bd.add(imp)
            bd.flush()
        resumen = ResumenGuardado(importacion_id=imp.id, nueva=True)

        # 3. Jugadores que ya existen, por su clave («JUAN PEREZ» encuentra a «Juan Pérez»)
        jugadores = {clave_nombre(jugador.nombre_catapult): jugador for jugador in bd.scalars(select(Jugador))}
        alias_usados = {clave_nombre(jugador.alias) for jugador in jugadores.values()}

        # 4. Sesiones del archivo
        for (fecha, hora), grupo in resultado.sesiones.groupby(["fecha", "sesion"]):
            sesion_existente = bd.scalar(
                select(Sesion).where(Sesion.fecha == fecha.date(), Sesion.hora == hora)
            )
            if sesion_existente:
                resumen.sesiones_ya_existentes += 1
                continue

            primera_fila = grupo.iloc[0]
            sesion = Sesion(
                fecha=fecha.date(),
                hora=hora,
                md=a_nulo(primera_fila.get("md")),
                tipo=primera_fila["tipo"],
                importacion=imp,
            )
            bd.add(sesion)
            resumen.sesiones_nuevas += 1

            # 5. Una fila por jugador
            for _, fila in grupo.iterrows():
                clave = clave_nombre(fila["nombre_catapult"])
                jugador = jugadores.get(clave)
                if jugador is None:
                    nombre_catapult = formatear_nombre(fila["nombre_catapult"])
                    if fila["jugador"] != nombre_catapult:
                        alias = fila["jugador"]  # alias del archivo de jugadores
                    else:
                        alias = alias_libre(nombre_catapult, alias_usados)
                    alias_usados.add(clave_nombre(alias))
                    jugador = Jugador(nombre_catapult=nombre_catapult, alias=alias)
                    bd.add(jugador)
                    jugadores[clave] = jugador
                    resumen.jugadores_nuevos += 1

                metricas = {m: a_nulo(fila[m]) for m in METRICAS if m in fila}
                metricas_sesion = MetricasSesion(
                    jugador=jugador,
                    sesion=sesion,
                    participacion=a_nulo(fila.get("participacion")),
                    crudo=fila["crudo"],
                    **metricas,
                )
                bd.add(metricas_sesion)
                resumen.filas_guardadas += 1

        bd.commit()
        return resumen

    except Exception:
        # Todo o nada: se deshace todo lo de esta importación
        bd.rollback()
        raise

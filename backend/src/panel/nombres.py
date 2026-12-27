"""Nombres de jugadores: comparar sin que importen mayúsculas, tildes ni espacios, y mostrarlos bien.

En Catapult los nombres pueden venir como «JUAN PÉREZ», «juan perez» o «Juan  Pérez».
- clave_nombre():     la forma de compararlos (todas esas variantes son el mismo jugador)
- formatear_nombre(): la forma de mostrarlos («Juan Pérez», «José de la Torre»)
"""

from __future__ import annotations

import re
import unicodedata

# Palabras que van en minúscula dentro de un nombre (salvo al principio)
PARTICULAS = {"de", "del", "la", "las", "los", "y", "da", "das", "do", "dos", "van", "von", "di"}


def clave_nombre(nombre: str) -> str:
    """Devuelve la forma de comparar un nombre: sin tildes, en minúsculas y con espacios normalizados.

    Ejemplo: ``'  JOSÉ   de la Torre '`` → ``'jose de la torre'``.

    Args:
        nombre: Nombre tal como viene de Catapult o del archivo de jugadores.

    Returns:
        La clave del nombre. Dos variantes del mismo jugador dan la misma clave.
    """
    sin_tildes = unicodedata.normalize("NFKD", str(nombre))
    sin_tildes = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sin_tildes).strip().lower()


def _capitalizar(palabra: str) -> str:
    """Pone en mayúscula la primera letra de cada tramo de letras de la palabra."""
    # Respeta guiones y apóstrofos: «garcía-lópez» → «García-López», «o'neill» → «O'Neill»
    return re.sub(r"[^\W\d_]+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:], palabra.lower())


def formatear_nombre(nombre: str) -> str:
    """Escribe un nombre para mostrarlo: cada palabra capitalizada y las partículas en minúscula.

    Ejemplos: ``'JOSÉ DE LA TORRE'`` → ``'José de la Torre'`` · ``'juan  pérez'`` → ``'Juan Pérez'``.

    Args:
        nombre: Nombre en cualquier combinación de mayúsculas y espacios.

    Returns:
        El nombre bien escrito. Las partículas (PARTICULAS) solo van en mayúscula al principio.
    """
    palabras = re.sub(r"\s+", " ", str(nombre)).strip().split(" ")
    salida = []
    for i, p in enumerate(palabras):
        if not p:
            continue
        salida.append(p.lower() if i > 0 and p.lower() in PARTICULAS else _capitalizar(p))
    return " ".join(salida)


def alias_por_defecto(nombre: str) -> str:
    """Calcula un alias provisional: el primer apellido, con sus partículas.

    Ejemplo: ``'José de la Torre Ruiz'`` → ``'de la Torre'``.

    Args:
        nombre: Nombre completo del jugador.

    Returns:
        El primer apellido (con las partículas que lo preceden) o, si el nombre tiene una sola
        palabra, esa palabra.
    """
    palabras = formatear_nombre(nombre).split(" ")
    if len(palabras) == 1:
        return palabras[0]
    resto = palabras[1:]
    i = 0
    while i < len(resto) - 1 and resto[i].lower() in PARTICULAS:
        i += 1
    return " ".join(resto[: i + 1])

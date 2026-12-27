"""Carga y valida el archivo de mapeo (config/mapeo_catapult.yaml).

El mapeo dice cómo leer el CTR de Catapult: formato del CSV, qué columna de origen corresponde a
cada columna interna, qué periodos se excluyen y cómo se clasifica el tipo de sesión.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

AGREGACIONES = {"suma", "maximo", "primero"}

# Columnas internas que el resto del panel da por existentes.
CLAVE_SESION = ("jugador", "fecha")


class ErrorMapeo(ValueError):
    """El archivo de mapeo está mal escrito."""


@dataclass(frozen=True)
class Columna:
    """Correspondencia entre una columna interna y su origen en el CTR.

    Attributes:
        interna: Nombre de la columna en el formato interno (p. ej. ``distancia_m``).
        origen: Nombre de la columna en el CSV, o de la clave del bloque de información si
            ``desde_cabecera`` es True.
        obligatoria: Si falta en el CSV, la importación falla.
        unidad: Unidad en que viene el valor (``km``, ``m``, ``m/s``, ``km/h``, ``s``, ``min``,
            ``hh:mm:ss``…). None: sin conversión.
        agregacion: Cómo se juntan los periodos de una sesión: ``suma``, ``maximo`` o ``primero``.
        descripcion: Texto libre para las personas.
        desde_cabecera: True si el valor viene del bloque de información (``Date:``…) y no de la tabla.
    """

    interna: str
    origen: str
    obligatoria: bool = False
    unidad: str | None = None
    agregacion: str = "suma"
    descripcion: str = ""
    desde_cabecera: bool = False


@dataclass(frozen=True)
class Formato:
    """Formato del CSV. ``auto`` significa que el importador lo detecta.

    Attributes:
        separador: Separador de campos (``,``, ``;``, tabulador) o ``auto``.
        decimal: Separador decimal (``.`` o ``,``) o ``auto``.
        codificacion: Codificación del archivo.
        inicio_tabla: Índice de la línea de cabecera de la tabla, o ``auto``.
        formato_fecha: Formato de ``strptime`` para las fechas, o ``auto``.
        dia_primero: En fechas ambiguas, si el día va antes que el mes.
    """

    separador: str = "auto"
    decimal: str = "auto"
    codificacion: str = "utf-8-sig"
    inicio_tabla: str | int = "auto"
    formato_fecha: str = "auto"
    dia_primero: bool = True


@dataclass(frozen=True)
class TipoSesion:
    """Un tipo de sesión (partido, entreno…) y cómo reconocerlo.

    Attributes:
        nombre: Nombre del tipo.
        valores: Valores exactos (en minúsculas) que lo identifican.
        patrones: Expresiones regulares que lo identifican.
    """

    nombre: str
    valores: tuple[str, ...] = ()
    patrones: tuple[str, ...] = ()

    def encaja(self, valor: str) -> bool:
        """Indica si un texto corresponde a este tipo de sesión.

        Args:
            valor: Texto a comprobar (p. ej. el MD o el título de la sesión). No importan las
                mayúsculas ni los espacios de los extremos.

        Returns:
            True si coincide con alguno de los valores o encaja con alguno de los patrones.
        """
        v = valor.strip().lower()
        if not v:
            return False
        return v in self.valores or any(re.search(p, v) for p in self.patrones)


@dataclass(frozen=True)
class Mapeo:
    """El archivo de mapeo ya validado.

    Attributes:
        formato: Formato del CSV.
        columnas: Columnas por nombre interno.
        excluir_periodos: Periodos (en minúsculas) que no se tienen en cuenta.
        solo_fila_total: Si se indica, el periodo (en minúsculas) que ya es el total de la sesión:
            se usa solo esa fila.
        tipos_sesion: Tipos de sesión, en orden de prioridad.
        tipo_desde: Columna interna con la que se clasifica el tipo (p. ej. ``md``).
        tipo_por_defecto: Tipo cuando ninguno encaja.
    """

    formato: Formato
    columnas: dict[str, Columna]
    excluir_periodos: tuple[str, ...] = field(default_factory=tuple)
    solo_fila_total: str | None = None
    tipos_sesion: tuple[TipoSesion, ...] = field(default_factory=tuple)
    tipo_desde: str = "md"
    tipo_por_defecto: str = "entreno"

    @property
    def obligatorias(self) -> list[Columna]:
        """Columnas marcadas como obligatorias."""
        return [c for c in self.columnas.values() if c.obligatoria]

    @property
    def de_tabla(self) -> dict[str, Columna]:
        """Columnas que vienen de la tabla del CSV, por nombre interno."""
        return {k: c for k, c in self.columnas.items() if not c.desde_cabecera}

    @property
    def de_cabecera(self) -> dict[str, Columna]:
        """Columnas que vienen del bloque de información, por nombre interno."""
        return {k: c for k, c in self.columnas.items() if c.desde_cabecera}


def normalizar_clave(clave: str) -> str:
    """Normaliza una clave del bloque de información para poder casarla.

    Ejemplo: ``'Date:'`` → ``'date'``.

    Args:
        clave: Clave tal como viene en el CTR o en el mapeo.

    Returns:
        La clave sin espacios en los extremos, sin los dos puntos finales y en minúsculas.
    """
    return str(clave).strip().rstrip(":").strip().lower()


def cargar_mapeo(ruta: str | Path) -> Mapeo:
    """Lee y valida un archivo de mapeo.

    Args:
        ruta: Ruta del YAML.

    Returns:
        El mapeo validado.

    Raises:
        ErrorMapeo: Si a una columna le falta ``origen``, tiene una agregación desconocida, falta
            alguna columna de CLAVE_SESION, hay columnas de origen asignadas dos veces o un patrón
            de ``tipos_sesion`` no es una expresión regular válida.
        OSError: Si no se puede abrir el archivo.
    """
    with open(ruta, encoding="utf-8") as f:
        datos = yaml.safe_load(f) or {}

    conf_formato = dict(datos.get("formato") or {})
    if "filas_a_saltar" in conf_formato:  # compatibilidad con la primera versión
        conf_formato.setdefault("inicio_tabla", conf_formato.pop("filas_a_saltar"))
    formato = Formato(**conf_formato)

    columnas: dict[str, Columna] = {}
    for interna, conf in (datos.get("columnas") or {}).items():
        if not isinstance(conf, dict) or "origen" not in conf:
            raise ErrorMapeo(f"La columna '{interna}' necesita un campo 'origen'.")
        agregacion = conf.get("agregacion", "suma")
        if agregacion not in AGREGACIONES:
            raise ErrorMapeo(
                f"La columna '{interna}' tiene agregacion='{agregacion}'. "
                f"Valores válidos: {', '.join(sorted(AGREGACIONES))}."
            )
        columnas[interna] = Columna(
            interna=interna,
            origen=str(conf["origen"]),
            obligatoria=bool(conf.get("obligatoria", False)),
            unidad=conf.get("unidad"),
            agregacion=agregacion,
            descripcion=str(conf.get("descripcion", "")).strip(),
            desde_cabecera=bool(conf.get("desde_cabecera", False)),
        )

    for clave in CLAVE_SESION:
        if clave not in columnas:
            raise ErrorMapeo(f"Falta la columna interna obligatoria '{clave}' en el mapeo.")

    origenes = [(c.desde_cabecera, c.origen) for c in columnas.values()]
    repetidos = {o for o in origenes if origenes.count(o) > 1}
    if repetidos:
        raise ErrorMapeo(f"Estas columnas de origen están asignadas dos veces: {sorted(o for _, o in repetidos)}")

    conf_periodos = datos.get("periodos") or {}
    excluir = tuple(str(p).strip().lower() for p in conf_periodos.get("excluir") or [])
    total = conf_periodos.get("solo_fila_total")
    total = str(total).strip().lower() if total else None

    conf_tipos = dict(datos.get("tipos_sesion") or {})
    por_defecto = str(conf_tipos.pop("por_defecto", "entreno"))
    desde = str(conf_tipos.pop("desde", "md"))
    tipos = []
    for nombre, conf in conf_tipos.items():
        conf = conf or {}
        patrones = tuple(str(p) for p in conf.get("patrones") or [])
        for p in patrones:
            try:
                re.compile(p)
            except re.error as e:
                raise ErrorMapeo(f"Patrón no válido en tipos_sesion.{nombre}: {p!r} ({e})") from e
        palabras = tuple(rf"\b{re.escape(str(w).lower())}\b" for w in conf.get("palabras_en_titulo") or [])
        tipos.append(TipoSesion(
            nombre=str(nombre),
            valores=tuple(str(v).strip().lower() for v in conf.get("valores") or []),
            patrones=patrones + palabras,
        ))

    return Mapeo(formato=formato, columnas=columnas, excluir_periodos=excluir, solo_fila_total=total,
                 tipos_sesion=tuple(tipos), tipo_desde=desde, tipo_por_defecto=por_defecto)

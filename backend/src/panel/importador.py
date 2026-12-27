"""Importa el CTR (CSV) que exporta Catapult OpenField y lo convierte al formato interno.

Flujo:
    CTR de Catapult ──► bloque de información (Date:, Start Time:…) + tabla
                     ──► columnas renombradas según el mapeo (YAML)
                     ──► unidades convertidas (m, min, km/h)
                     ──► periodos excluidos / fila total
                     ──► tipo de sesión (MD) y alias
                     ──► una fila por jugador y sesión

Uso desde la terminal:
    python -m panel.importador datos/reales/ctr-report-sesin-9.csv --jugadores datos/reales/jugadores.yaml
    python -m panel.importador datos/sinteticos/          # una carpeta entera
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from panel.mapeo import Columna, Mapeo, cargar_mapeo, normalizar_clave
from panel.nombres import clave_nombre, formatear_nombre

RAIZ = Path(__file__).resolve().parents[2]
MAPEO_POR_DEFECTO = RAIZ / "config" / "mapeo_catapult.yaml"
JUGADORES_POR_DEFECTO = RAIZ / "config" / "jugadores.yaml"

COLUMNAS_TEXTO = {"jugador", "fecha", "sesion", "periodo", "md", "participacion", "tipo"}
CLAVES = ["jugador", "fecha", "sesion"]
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


class ErrorImportacion(ValueError):
    """El CSV no se puede importar (p. ej. falta una columna obligatoria)."""


@dataclass
class ResultadoImportacion:
    """Lo que devuelve el importador.

    Attributes:
        sesiones: Una fila por jugador y sesión, en el formato interno. Además de las columnas del
            mapeo lleva ``tipo``, ``nombre_catapult``, ``crudo`` y ``n_periodos``.
        huella: SHA-256 del archivo: detecta importaciones repetidas.
        filas_leidas: Filas de datos del CSV.
        filas_excluidas: Filas descartadas por su periodo.
        avisos: Problemas que no impiden importar.
        jugadores_sin_alias: Jugadores que no están en el archivo de jugadores.
        info_sesion: Bloque de información del CTR (claves normalizadas).
    """

    sesiones: pd.DataFrame
    huella: str
    filas_leidas: int
    filas_excluidas: int = 0
    avisos: list[str] = field(default_factory=list)
    jugadores_sin_alias: list[str] = field(default_factory=list)
    info_sesion: dict[str, str] = field(default_factory=dict)

    def resumen(self) -> str:
        """Resume la importación para leerla en la terminal, sin nombres de jugadores.

        Returns:
            Texto de varias líneas: totales, una línea por sesión, jugadores sin alias y avisos.
        """
        s = self.sesiones
        n_jug = s["jugador"].nunique() if not s.empty else 0
        lineas = [f"Filas leídas: {self.filas_leidas} · excluidas: {self.filas_excluidas} · jugadores: {n_jug}"]
        if not s.empty:
            por_sesion = s.groupby(["fecha", "sesion"], as_index=False).agg(
                jugadores=("jugador", "nunique"), tipo=("tipo", "first"),
                md=("md", "first") if "md" in s.columns else ("tipo", "first"),
                min_medios=("duracion_min", "mean"), dist_media=("distancia_m", "mean"),
            )
            for _, r in por_sesion.iterrows():
                lineas.append(
                    f"  {DIAS[r['fecha'].weekday()]} {r['fecha']:%d/%m/%Y} · sesión {r['sesion']} · {r['tipo']}"
                    f"{' (' + str(r['md']) + ')' if 'md' in s.columns and r['md'] else ''}"
                    f" · {r['jugadores']} jugadores · {r['min_medios']:.0f} min y {r['dist_media']:.0f} m de media"
                )
        if self.jugadores_sin_alias:
            lineas.append(f"Jugadores sin alias: {len(self.jugadores_sin_alias)} (añádelos al archivo de jugadores)")
        lineas += [f"Aviso: {a}" for a in self.avisos]
        return "\n".join(lineas)


# ---------------------------------------------------------------------
# Lectura: bloque de información + tabla
# ---------------------------------------------------------------------
def _campos(linea: str, sep: str) -> list[str]:
    """Separa una línea del CSV en campos (respetando comillas). Línea vacía → lista vacía."""
    return next(csv.reader([linea], delimiter=sep)) if linea.strip() else []


def _comprobar_columnas(tabla: str, sep: str, inicio: int) -> None:
    """Comprueba que ninguna fila tiene más valores que columnas la cabecera (estarían corridos).

    Raises:
        ErrorImportacion: Si alguna fila tiene valores de más. Los campos vacíos del final no cuentan.
    """
    lector = csv.reader(io.StringIO(tabla), delimiter=sep)
    try:
        n_columnas = len(next(lector, []))
        for campos in lector:
            if any(c.strip() for c in campos[n_columnas:]):
                raise ErrorImportacion(
                    f"La tabla del CSV está mal formada: la línea {inicio + lector.line_num} tiene "
                    f"{len(campos)} columnas y la cabecera, {n_columnas}."
                )
    except csv.Error as e:
        raise ErrorImportacion(f"La tabla del CSV está mal formada: {e}") from e


def _decodificar(contenido: bytes, codificacion: str) -> tuple[str, str | None]:
    """Pasa el archivo a texto. Si no está en la codificación del mapeo, prueba con las de Windows.

    Returns:
        El texto y un aviso, si ha habido que usar otra codificación (si no, None).

    Raises:
        ErrorImportacion: Si es UTF-8 con bytes rotos: leerlo de otra forma estropearía los nombres.
    """
    try:
        return contenido.decode(codificacion), None
    except UnicodeDecodeError:
        pass
    if codificacion.lower().startswith("utf"):
        leido = contenido.decode(codificacion, errors="replace")
        if any(ord(c) > 127 and c != "\ufffd" for c in leido):
            raise ErrorImportacion("El CSV mezcla caracteres de más de una codificación. Vuelve a exportarlo.")
    for otra in ("cp1252", "latin-1"):  # latin-1 no falla nunca
        try:
            texto = contenido.decode(otra)
            break
        except UnicodeDecodeError:
            continue
    return texto, (f"El archivo no está en la codificación '{codificacion}'; se ha leído como '{otra}'. "
                   "Comprueba las tildes de los nombres.")


def _leer_csv(texto: str, mapeo: Mapeo) -> tuple[pd.DataFrame, str, dict[str, str]]:
    """Separa el bloque de información de la tabla y lee la tabla como texto.

    Con separador o inicio de tabla en ``auto``, se queda con la combinación cuya cabecera tiene
    más columnas y, a igualdad, la que empieza antes. La cabecera es la primera línea con 5 o más campos.

    Returns:
        La tabla (todo como texto), el separador y el bloque de información con las claves normalizadas.

    Raises:
        ErrorImportacion: Si ninguna línea parece la cabecera de una tabla o la tabla está mal formada.
    """
    fmt = mapeo.formato
    lineas = texto.splitlines()

    candidatos = [fmt.separador.replace("\\t", "\t")] if fmt.separador != "auto" else [",", ";", "\t"]
    mejor: tuple[int, int, str] | None = None  # (n_campos, -indice, sep)
    for sep in candidatos:
        if isinstance(fmt.inicio_tabla, int):
            idx = fmt.inicio_tabla
        else:
            idx = next((i for i, linea in enumerate(lineas[:200]) if len(_campos(linea, sep)) >= 5), None)
            if idx is None:
                continue
        n = len(_campos(lineas[idx], sep)) if idx < len(lineas) else 0
        if mejor is None or (n, -idx) > (mejor[0], mejor[1]):
            mejor = (n, -idx, sep)
    if mejor is None:
        raise ErrorImportacion("No encuentro la tabla en el CSV (ninguna línea tiene 5 o más columnas).")
    _, menos_idx, sep = mejor
    inicio = -menos_idx

    info = {}
    for linea in lineas[:inicio]:
        partes = _campos(linea, sep)
        if partes and partes[0].strip():
            info[normalizar_clave(partes[0])] = sep.join(partes[1:]).strip()

    tabla = "\n".join(lineas[inicio:])
    _comprobar_columnas(tabla, sep, inicio)
    try:
        # index_col=False: si las filas acaban en una coma de más, pandas no corre las columnas
        df = pd.read_csv(io.StringIO(tabla), sep=sep, dtype=str, keep_default_na=False,
                         skip_blank_lines=True, index_col=False)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
        raise ErrorImportacion(f"La tabla del CSV está mal formada: {e}") from e
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if c and not c.startswith("Unnamed")]]
    return df, sep, info


# ---------------------------------------------------------------------
# Conversión de valores
# ---------------------------------------------------------------------
def _decimal_de(valor: str) -> str | None:
    """Dice qué separador decimal usa un número: ``.``, ``,``, ``?`` (ambiguo, como 1.234) o None (no se sabe)."""
    v = re.sub(r"\s", "", valor).lstrip("+-")
    if not re.fullmatch(r"[\d.,]+", v):
        return None
    puntos, comas = v.count("."), v.count(",")
    if puntos and comas:
        return max(".,", key=v.rfind)  # «1.234,5»: el decimal es el último
    if puntos + comas == 0:
        return None
    signo = "." if puntos else ","
    if puntos + comas > 1:  # «1.234.567»: son miles, así que el decimal es el otro
        return "," if puntos else "."
    entero, decimales = v.split(signo)
    if len(decimales) == 3 and 1 <= len(entero) <= 3 and entero != "0":
        return "?"
    return signo


def _detectar_decimal(tabla: pd.DataFrame, sep: str) -> tuple[str, str | None]:
    """Deduce el separador decimal de los propios números y, si no se puede, del separador del CSV.

    Args:
        tabla: Las columnas numéricas, como texto.
        sep: Separador del CSV. Sin otra pista, «;» → coma decimal y los demás → punto.

    Returns:
        El separador decimal y un aviso, si hay números ambiguos y no hay ninguna pista (si no, None).

    Raises:
        ErrorImportacion: Si unos números llevan punto decimal y otros coma.
    """
    vistos = {_decimal_de(v) for c in tabla.columns for v in tabla[c] if isinstance(v, str)}
    if {".", ","} <= vistos:
        raise ErrorImportacion(
            "En el CSV hay números con punto decimal y otros con coma decimal: no se pueden leer con seguridad. "
            "Vuelve a exportarlo o indica 'decimal' en config/mapeo_catapult.yaml."
        )
    for signo in (".", ","):
        if signo in vistos:
            return signo, None
    decimal = "," if sep == ";" else "."
    if "?" not in vistos:
        return decimal, None
    return decimal, (f"No se puede saber si números como 1.234 o 1,234 llevan miles o decimales; se ha supuesto que "
                     f"el decimal es '{decimal}'. Si no es así, indica 'decimal' en config/mapeo_catapult.yaml.")


def _a_numero(serie: pd.Series, decimal: str) -> pd.Series:
    """Texto → número. decimal='.' acepta '1,234.5'; decimal=',' acepta '1.234,5'."""
    def convertir(valor):
        if not isinstance(valor, str) or valor.strip() in ("", "-", "nan"):
            return np.nan
        v = valor.strip().replace(" ", "").replace("\u00a0", "")
        v = v.replace(".", "").replace(",", ".") if decimal == "," else v.replace(",", "")
        try:
            return float(v)
        except ValueError:
            return np.nan

    return serie.astype(str).map(convertir).astype(float)


def _a_minutos(serie: pd.Series, unidad: str | None, decimal: str) -> pd.Series:
    """Duración → minutos. Acepta ``hh:mm:ss``, ``mm:ss``, segundos o minutos (``auto``: lo detecta)."""
    texto = serie.astype(str).str.strip()
    if unidad in (None, "auto"):
        unidad = "hh:mm:ss" if texto.str.contains(":").any() else "min"
    if unidad == "hh:mm:ss":
        def convertir(v: str) -> float:
            try:
                nums = [float(p.replace(",", ".")) for p in v.split(":")]
            except ValueError:
                return np.nan
            if len(nums) == 3:
                return nums[0] * 60 + nums[1] + nums[2] / 60
            if len(nums) == 2:  # mm:ss
                return nums[0] + nums[1] / 60
            return np.nan
        return texto.map(convertir).astype(float)
    numeros = _a_numero(serie, decimal)
    return numeros / 60 if unidad == "s" else numeros


# Multiplicador para pasar cada unidad a la interna: metros y km/h
FACTORES_UNIDAD = {"km": 1000.0, "m": 1.0, "m/s": 3.6, "km/h": 1.0}


def _convertir(df: pd.DataFrame, col: Columna, decimal: str) -> pd.Series:
    """Convierte una columna a número en la unidad interna (minutos, metros o km/h)."""
    if col.interna == "duracion_min":
        return _a_minutos(df[col.interna], col.unidad, decimal)
    return _a_numero(df[col.interna], decimal) * FACTORES_UNIDAD.get(col.unidad or "", 1.0)


def _a_fecha(serie: pd.Series, formato: str, dia_primero: bool) -> pd.Series:
    """Texto → fecha sin hora. Con ``auto``, las ISO (aaaa-mm-dd) se leen aparte de las demás."""
    texto = serie.astype(str).str.strip()
    if formato != "auto":
        return pd.to_datetime(texto, format=formato, errors="coerce").dt.normalize()
    iso = texto.str.match(r"^\d{4}-\d{2}-\d{2}")
    fechas = pd.Series(pd.NaT, index=texto.index, dtype="datetime64[ns]")
    if iso.any():
        fechas.loc[iso] = pd.to_datetime(texto[iso], format="ISO8601", errors="coerce")
    if (~iso).any():
        fechas.loc[~iso] = pd.to_datetime(texto[~iso], dayfirst=dia_primero, errors="coerce", format="mixed")
    return fechas.dt.normalize()


def _a_hora(valor: str) -> str:
    """Hora de inicio → ``HH:MM`` en 24 horas, para que una misma sesión tenga siempre la misma hora.

    ``9:05:00`` → ``09:05`` · ``06:00:00 PM`` → ``18:00``. Si no es una hora, se queda como viene.
    """
    texto = str(valor).strip()
    encaja = re.match(r"(\d{1,2}):(\d{2})(?!\d)", texto)
    if not encaja:
        return texto
    hora, minutos = int(encaja[1]), encaja[2]
    mitad = re.search(r"(?<![a-z])([ap])\.?\s*m(?![a-z])", texto.lower())
    if mitad and 1 <= hora <= 12:
        hora = hora % 12 + (12 if mitad[1] == "p" else 0)
    return f"{hora:02d}:{minutos}"


# ---------------------------------------------------------------------
# Tipo de sesión y alias
# ---------------------------------------------------------------------
def clasificar_tipo(valores: pd.Series | None, titulos: pd.Series, mapeo: Mapeo) -> pd.Series:
    """Clasifica el tipo de sesión de cada fila.

    Primero según la columna indicada en ``tipos_sesion.desde`` (p. ej. MD) y, si no encaja ningún
    tipo, por el título. Si tampoco, el tipo por defecto.

    Args:
        valores: Valores de la columna ``tipos_sesion.desde``, o None si no viene en el CSV.
        titulos: Título de la sesión de cada fila.
        mapeo: Mapeo con los tipos de sesión.

    Returns:
        El tipo de cada fila, con el mismo índice que ``titulos``.
    """
    def tipo_de(valor: str, titulo: str) -> str:
        for t in mapeo.tipos_sesion:
            if t.encaja(valor):
                return t.nombre
        for t in mapeo.tipos_sesion:
            if t.encaja(titulo):
                return t.nombre
        return mapeo.tipo_por_defecto

    vals = valores.astype(str) if valores is not None else pd.Series("", index=titulos.index)
    return pd.Series([tipo_de(v, t) for v, t in zip(vals, titulos.astype(str))], index=titulos.index)


def cargar_alias(ruta: str | Path | None) -> dict[str, str]:
    """Lee el archivo de jugadores.

    Args:
        ruta: Ruta del YAML de jugadores. None o un archivo que no existe: sin alias.

    Returns:
        Diccionario {clave del nombre en Catapult (ver clave_nombre()): alias}.
    """
    if ruta is None or not Path(ruta).exists():
        return {}
    with open(ruta, encoding="utf-8") as f:
        datos = yaml.safe_load(f) or {}
    return {clave_nombre(j["nombre_catapult"]): str(j["alias"]) for j in datos.get("jugadores") or []}


def _detectar_fila_total(df: pd.DataFrame) -> str | None:
    """Busca un periodo que, en los jugadores con 3 o más filas, dure lo mismo que la suma de los demás.

    Sirve para avisar de que el CTR trae una fila total que se contaría dos veces.
    """
    if "periodo" not in df.columns or "duracion_min" not in df.columns:
        return None
    candidatos, comprobables = [], 0
    for _, g in df.groupby(CLAVES):
        if len(g) < 3:
            continue
        comprobables += 1
        i_max = g["duracion_min"].idxmax()
        resto = g["duracion_min"].drop(i_max).sum()
        if resto > 0 and abs(g.at[i_max, "duracion_min"] - resto) / resto < 0.03:
            candidatos.append(g.at[i_max, "periodo"])
    if comprobables and len(candidatos) >= 0.5 * comprobables:
        return pd.Series(candidatos).mode().iloc[0]
    return None


# ---------------------------------------------------------------------
# Importación
# ---------------------------------------------------------------------
def importar_csv(
    ruta_o_bytes: str | Path | bytes,
    mapeo: Mapeo | None = None,
    alias: dict[str, str] | None = None,
) -> ResultadoImportacion:
    """Importa un CTR de Catapult y lo convierte al formato interno: una fila por jugador y sesión.

    Args:
        ruta_o_bytes: Ruta del CSV o su contenido.
        mapeo: Mapeo que se usa. Por defecto, config/mapeo_catapult.yaml.
        alias: {nombre en Catapult: alias}. No importan mayúsculas, tildes ni espacios. None: se lee
            config/jugadores.yaml; ``{}``: sin alias.

    Returns:
        El resultado de la importación, con sus avisos.

    Raises:
        ErrorImportacion: Si no se encuentra la tabla, está mal formada, no tiene filas, faltan columnas
            obligatorias, mezcla punto y coma decimal o no sale ninguna sesión de ella.
        ErrorMapeo: Si el mapeo por defecto está mal escrito.
    """
    mapeo = mapeo or cargar_mapeo(MAPEO_POR_DEFECTO)
    alias = cargar_alias(JUGADORES_POR_DEFECTO) if alias is None else alias
    alias = {clave_nombre(k): v for k, v in alias.items()}
    contenido = ruta_o_bytes if isinstance(ruta_o_bytes, bytes) else Path(ruta_o_bytes).read_bytes()
    huella = hashlib.sha256(contenido).hexdigest()
    avisos: list[str] = []

    texto, aviso = _decodificar(contenido, mapeo.formato.codificacion)
    if aviso:
        avisos.append(aviso)
    crudo, sep, info = _leer_csv(texto, mapeo)
    filas_leidas = len(crudo)
    if filas_leidas == 0:
        raise ErrorImportacion("El CSV no tiene filas de datos.")

    # 1. Columnas obligatorias y opcionales
    tabla, cabecera = mapeo.de_tabla, mapeo.de_cabecera
    faltan = [c.origen for c in tabla.values() if c.obligatoria and c.origen not in crudo.columns]
    faltan += [c.origen for c in cabecera.values() if c.obligatoria and normalizar_clave(c.origen) not in info]
    if faltan:
        raise ErrorImportacion(
            "Faltan columnas obligatorias en el CSV: " + ", ".join(f"'{f}'" for f in faltan)
            + ".\nColumnas de la tabla: " + ", ".join(f"'{c}'" for c in crudo.columns)
            + ".\nClaves del bloque de información: " + ", ".join(f"'{k}'" for k in info)
            + ".\nCorrige el 'origen' en config/mapeo_catapult.yaml."
        )
    presentes = {k: c for k, c in tabla.items() if c.origen in crudo.columns}
    presentes_cab = {k: c for k, c in cabecera.items() if normalizar_clave(c.origen) in info}
    ausentes = [c.origen for k, c in mapeo.columnas.items() if k not in presentes and k not in presentes_cab]
    if ausentes:
        avisos.append("Columnas opcionales que no vienen en el CSV: " + ", ".join(ausentes))

    decimal = mapeo.formato.decimal
    if decimal == "auto":
        numericas = [c.origen for k, c in presentes.items() if k not in COLUMNAS_TEXTO]
        decimal, aviso = _detectar_decimal(crudo[numericas], sep)
        if aviso:
            avisos.append(aviso)

    df = crudo[[c.origen for c in presentes.values()]].rename(columns={c.origen: k for k, c in presentes.items()})
    # La fila original del CTR, entera, para guardarla tal cual (columna «crudo» de la base de datos)
    df["crudo"] = pd.Series(crudo.to_dict("records"), index=crudo.index)
    for k, c in presentes_cab.items():
        df[k] = info[normalizar_clave(c.origen)]

    # 2. Textos y fechas
    df["jugador"] = df["jugador"].astype(str).str.strip()
    vacios = df["jugador"].eq("")
    if vacios.any():
        avisos.append(f"{int(vacios.sum())} filas sin nombre de jugador (se ignoran).")
        df = df.loc[~vacios]
    df["fecha"] = _a_fecha(df["fecha"], mapeo.formato.formato_fecha, mapeo.formato.dia_primero)
    malas = df["fecha"].isna()
    if len(df) and malas.all():
        raise ErrorImportacion(
            "No se reconoce la fecha de la sesión. Revisa 'formato_fecha' en config/mapeo_catapult.yaml."
        )
    if malas.any():
        avisos.append(f"{int(malas.sum())} filas con fecha no reconocida (se ignoran). Revisa 'formato_fecha'.")
        df = df.loc[~malas]
    if "sesion" in df.columns:
        df["sesion"] = df["sesion"].map(_a_hora)
    else:
        df["sesion"] = "única"
    df["sesion"] = df["sesion"].replace("", "única")
    for k in ("md", "participacion", "periodo"):
        if k in df.columns:
            df[k] = df[k].astype(str).str.strip()

    # 3. Números y unidades
    for k, col in presentes.items():
        if k in COLUMNAS_TEXTO:
            continue
        df[k] = _convertir(df, col, decimal)
        nulos = int(df[k].isna().sum())
        if nulos:
            avisos.append(f"'{col.origen}': {nulos} valores vacíos o no numéricos.")

    # 4. Periodos: fila total o exclusiones
    filas_excluidas = 0
    if "periodo" in df.columns:
        nombre_periodo = df["periodo"].str.lower()
        if mapeo.solo_fila_total:
            es_total = nombre_periodo.eq(mapeo.solo_fila_total)
            if not es_total.any():
                avisos.append(f"No hay ninguna fila con el periodo total '{mapeo.solo_fila_total}'. Se usan todos.")
            else:
                # Quien no tiene fila total se queda con sus periodos: si no, desaparecería de la sesión
                con_total = es_total.groupby([df[c] for c in CLAVES]).transform("any")
                n_sin_total = df.loc[~con_total, "jugador"].nunique()
                if n_sin_total:
                    avisos.append(
                        f"{n_sin_total} {'jugador' if n_sin_total == 1 else 'jugadores'} sin fila "
                        f"'{mapeo.solo_fila_total}': su total es la suma de sus periodos."
                    )
                usar = es_total | (~con_total & ~nombre_periodo.isin(mapeo.excluir_periodos))
                filas_excluidas = int((~usar).sum())
                df = df.loc[usar]
        else:
            total = _detectar_fila_total(df)
            if total:
                avisos.append(
                    f"El periodo '{total}' parece el TOTAL de la sesión (su duración es la suma de los demás). "
                    f"Si es así, pon  solo_fila_total: \"{total}\"  en el mapeo, o se contará dos veces."
                )
            if mapeo.excluir_periodos:
                fuera = nombre_periodo.isin(mapeo.excluir_periodos)
                filas_excluidas = int(fuera.sum())
                df = df.loc[~fuera]

    # Si no queda nada, es un error: si se diera por importado, no se podría volver a subir
    if df.empty:
        raise ErrorImportacion("No sale ninguna sesión del CSV: todas las filas se han descartado "
                               "(sin nombre de jugador o con un periodo excluido).")

    # 5. Tipo de sesión
    origen_tipo = df[mapeo.tipo_desde] if mapeo.tipo_desde in df.columns else None
    df["tipo"] = clasificar_tipo(origen_tipo, df["sesion"], mapeo)

    # 6. Alias. Mayúsculas, tildes y espacios no importan («JUAN PEREZ» = «Juan Pérez»).
    #    Sin alias: se muestra el nombre bien escrito.
    df["nombre_catapult"] = df["jugador"]
    clave = df["jugador"].map(clave_nombre)
    con_alias = clave.isin(alias)
    df.loc[~con_alias, "jugador"] = df.loc[~con_alias, "jugador"].map(formatear_nombre)
    jugadores_sin_alias = sorted(df.loc[~con_alias, "jugador"].unique().tolist())
    df.loc[con_alias, "jugador"] = clave[con_alias].map(alias)

    # 7. Una fila por jugador y sesión
    funciones = {"suma": "sum", "maximo": "max", "primero": "first"}
    agregar = {k: funciones[c.agregacion] for k, c in {**presentes, **presentes_cab}.items()
               if k not in CLAVES + ["periodo"]}
    agregar["tipo"] = "first"
    agregar["nombre_catapult"] = "first"
    agregar["crudo"] = "first"     # con solo_fila_total, es la fila «Session»
    agrupado = df.groupby(CLAVES, as_index=False, sort=True)
    sesiones = agrupado.agg(agregar)
    for k, func in agregar.items():
        if func == "sum":  # si todos los periodos vienen vacíos, NaN y no 0
            sesiones[k] = agrupado[k].sum(min_count=1)[k].to_numpy()
    sesiones["n_periodos"] = agrupado.size()["size"].to_numpy()
    sesiones = sesiones.sort_values(["fecha", "jugador"]).reset_index(drop=True)

    return ResultadoImportacion(
        sesiones=sesiones, huella=huella, filas_leidas=filas_leidas, filas_excluidas=filas_excluidas,
        avisos=avisos, jugadores_sin_alias=jugadores_sin_alias, info_sesion=info,
    )


def importar_varios(rutas: list[Path], mapeo: Mapeo | None = None,
                    alias: dict[str, str] | None = None) -> ResultadoImportacion:
    """Importa varios CTR (uno por sesión) y los junta. Ignora archivos repetidos.

    Si una misma fila de jugador y sesión viene en varios archivos, se queda la del primero
    (en orden de ruta).

    Args:
        rutas: Rutas de los CSV.
        mapeo: Mapeo que se usa. Por defecto, config/mapeo_catapult.yaml.
        alias: Como en importar_csv().

    Returns:
        El resultado conjunto. Su huella se calcula a partir de las huellas de los archivos.

    Raises:
        ErrorImportacion: Si no hay archivos o alguno no se puede importar.
        ErrorMapeo: Si el mapeo por defecto está mal escrito.
    """
    mapeo = mapeo or cargar_mapeo(MAPEO_POR_DEFECTO)
    partes, avisos, sin_alias, huellas = [], [], set(), set()
    leidas = excluidas = 0
    for ruta in sorted(rutas):
        r = importar_csv(ruta, mapeo, alias)
        if r.huella in huellas:
            avisos.append(f"{ruta.name}: archivo repetido, se ignora.")
            continue
        huellas.add(r.huella)
        partes.append(r.sesiones)
        leidas += r.filas_leidas
        excluidas += r.filas_excluidas
        sin_alias.update(r.jugadores_sin_alias)
        avisos += [f"{ruta.name}: {a}" for a in r.avisos]
    if not partes:
        raise ErrorImportacion("No hay archivos que importar.")
    todas = pd.concat(partes, ignore_index=True)
    dup = todas.duplicated(CLAVES, keep="first")
    if dup.any():
        avisos.append(f"{int(dup.sum())} filas de jugador y sesión repetidas entre archivos (se queda la primera).")
        todas = todas.loc[~dup]
    huella = hashlib.sha256("".join(sorted(huellas)).encode()).hexdigest()
    return ResultadoImportacion(
        sesiones=todas.sort_values(["fecha", "jugador"]).reset_index(drop=True), huella=huella,
        filas_leidas=leidas, filas_excluidas=excluidas, avisos=avisos, jugadores_sin_alias=sorted(sin_alias),
    )


def main() -> None:
    """Punto de entrada de la terminal: importa un CSV o una carpeta y muestra el resumen."""
    p = argparse.ArgumentParser(description="Importa CTR de Catapult y muestra un resumen (sin nombres).")
    p.add_argument("ruta", type=Path, help="un CSV o una carpeta con varios")
    p.add_argument("--mapeo", type=Path, default=MAPEO_POR_DEFECTO)
    p.add_argument("--jugadores", type=Path, default=JUGADORES_POR_DEFECTO)
    p.add_argument("--tabla", action="store_true", help="muestra también la tabla (⚠️ con nombres de jugadores)")
    args = p.parse_args()
    mapeo, alias = cargar_mapeo(args.mapeo), cargar_alias(args.jugadores)
    if args.ruta.is_dir():
        res = importar_varios(list(args.ruta.glob("*.csv")), mapeo, alias)
    else:
        res = importar_csv(args.ruta, mapeo, alias)
    print(res.resumen())
    if args.tabla:
        tabla = res.sesiones.drop(columns=["nombre_catapult", "crudo"])
        with pd.option_context("display.max_columns", None, "display.width", 200):
            print(tabla.round({c: 1 for c in tabla.select_dtypes("number").columns}).to_string(index=False))


if __name__ == "__main__":
    main()

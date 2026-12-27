"""Cargas, agudo:crónico y alertas a partir de las sesiones importadas.

Todo lo configurable está en config/calculos.yaml, para poder replicar
exactamente las fórmulas del Excel "transformador" sin tocar el código.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

RAIZ = Path(__file__).resolve().parents[2]
CALCULOS_POR_DEFECTO = RAIZ / "config" / "calculos.yaml"

# Nombres legibles de las métricas, para los textos de las alertas
NOMBRES = {
    "player_load": "Player Load", "distancia_m": "Distancia", "hsr_m": "HSR",
    "sprint_m": "Distancia en sprint", "sprints": "Sprints",
    "aceleraciones": "Aceleraciones", "deceleraciones": "Deceleraciones",
}


@dataclass(frozen=True)
class ConfigCalculos:
    """Parámetros de los cálculos (config/calculos.yaml). Los valores por defecto son los del YAML.

    Attributes:
        metrica: Métrica interna que se usa como carga diaria.
        dias_sin_sesion: ``cero`` (un día sin sesión cuenta como 0) o ``ignorar``.
        metodo: ``media_movil`` o ``ewma``.
        ventana_aguda: Días de la ventana aguda.
        ventana_cronica: Días de la ventana crónica.
        acoplado: Si la ventana crónica incluye la aguda (solo con ``media_movil``).
        minimo_dias_cronica: Días de histórico necesarios para calcular la crónica.
        zona_bajo: Por debajo de este agudo:crónico, ámbar por carga baja.
        zona_alto: Por encima, ámbar.
        zona_muy_alto: Por encima, rojo.
        alerta_metricas: Métricas en las que se buscan picos.
        alerta_ventana_dias: Días que se suman para comparar (los últimos N).
        alerta_semanas: Semanas anteriores que forman la referencia.
        alerta_minimo_semanas: Semanas de referencia necesarias para avisar.
        alerta_umbral_pct: Subida mínima, en %, respecto a la referencia.
        alerta_incremento_minimo: Subida mínima en valor absoluto, por métrica, como pares
            (métrica, valor) para que la dataclass siga siendo inmutable.
    """

    metrica: str = "player_load"
    dias_sin_sesion: str = "cero"
    metodo: str = "media_movil"
    ventana_aguda: int = 7
    ventana_cronica: int = 28
    acoplado: bool = True
    minimo_dias_cronica: int = 21
    zona_bajo: float = 0.8
    zona_alto: float = 1.3
    zona_muy_alto: float = 1.5
    alerta_metricas: tuple[str, ...] = ("hsr_m", "sprint_m", "player_load")
    alerta_ventana_dias: int = 3
    alerta_semanas: int = 4
    alerta_minimo_semanas: int = 2
    alerta_umbral_pct: float = 50.0
    alerta_incremento_minimo: tuple[tuple[str, float], ...] = (
        ("hsr_m", 150.0), ("sprint_m", 50.0), ("player_load", 40.0)
    )


def cargar_config(ruta: str | Path = CALCULOS_POR_DEFECTO) -> ConfigCalculos:
    """Lee la configuración de los cálculos. Lo que no esté en el YAML toma el valor por defecto.

    Args:
        ruta: Ruta del YAML. Por defecto, config/calculos.yaml.

    Returns:
        La configuración.

    Raises:
        OSError: Si no se puede abrir el archivo.
    """
    with open(ruta, encoding="utf-8") as f:
        d = yaml.safe_load(f) or {}
    carga, ac, zonas = d.get("carga", {}), d.get("agudo_cronico", {}), d.get("zonas", {})
    pico = (d.get("alertas") or {}).get("pico_respecto_media", {})
    base = ConfigCalculos()
    return ConfigCalculos(
        metrica=carga.get("metrica", base.metrica),
        dias_sin_sesion=carga.get("dias_sin_sesion", base.dias_sin_sesion),
        metodo=ac.get("metodo", base.metodo),
        ventana_aguda=int(ac.get("ventana_aguda", base.ventana_aguda)),
        ventana_cronica=int(ac.get("ventana_cronica", base.ventana_cronica)),
        acoplado=bool(ac.get("acoplado", base.acoplado)),
        minimo_dias_cronica=int(ac.get("minimo_dias_cronica", base.minimo_dias_cronica)),
        zona_bajo=float(zonas.get("bajo", base.zona_bajo)),
        zona_alto=float(zonas.get("alto", base.zona_alto)),
        zona_muy_alto=float(zonas.get("muy_alto", base.zona_muy_alto)),
        alerta_metricas=tuple(pico.get("metricas", base.alerta_metricas)),
        alerta_ventana_dias=int(pico.get("ventana_dias", base.alerta_ventana_dias)),
        alerta_semanas=int(pico.get("semanas_comparacion", base.alerta_semanas)),
        alerta_minimo_semanas=int(pico.get("minimo_semanas", base.alerta_minimo_semanas)),
        alerta_umbral_pct=float(pico.get("umbral_pct", base.alerta_umbral_pct)),
        alerta_incremento_minimo=tuple(
            (k, float(v)) for k, v in (pico.get("incremento_minimo") or dict(base.alerta_incremento_minimo)).items()
        ),
    )


# ---------------------------------------------------------------------
# Carga diaria
# ---------------------------------------------------------------------
def carga_diaria(sesiones: pd.DataFrame, metrica: str, dias_sin_sesion: str = "cero",
                 hasta: pd.Timestamp | None = None) -> pd.DataFrame:
    """Calcula la carga de cada día y jugador (suma de las sesiones del día).

    Con ``dias_sin_sesion='cero'``, los días sin sesión cuentan como 0 desde el primer
    registro de cada jugador hasta el último día del conjunto. Antes de su primer registro
    quedan como NaN.

    Si en alguna sesión del día falta la métrica, la carga de ese día no se conoce: queda como NaN, no como 0.

    Args:
        sesiones: Una fila por jugador y sesión, con las columnas ``fecha``, ``jugador`` y la métrica.
        metrica: Columna que se usa como carga.
        dias_sin_sesion: ``cero`` o cualquier otro valor para dejar esos días como NaN.
        hasta: Último día de la tabla, si es posterior al último del conjunto.

    Returns:
        Tabla días × jugadores, con un día por fila desde el primero hasta el último (o ``hasta``).

    Raises:
        KeyError: Si la métrica no está en las sesiones.
    """
    if metrica not in sesiones.columns:
        raise KeyError(f"La métrica '{metrica}' no está en los datos importados.")
    valores = sesiones[metrica].astype(float)
    claves = [sesiones["fecha"], sesiones["jugador"]]
    tabla = valores.groupby(claves).sum().unstack()
    con_sesion = valores.groupby(claves).size().unstack(fill_value=0) > 0
    incompleta = valores.isna().groupby(claves).any().unstack(fill_value=False)
    tabla = tabla.mask(incompleta)
    ultimo = tabla.index.max() if hasta is None else max(tabla.index.max(), hasta)
    dias = pd.date_range(tabla.index.min(), ultimo, freq="D")
    tabla = tabla.reindex(dias)
    con_sesion = con_sesion.reindex(dias, fill_value=False)
    tabla.index.name = "fecha"
    if dias_sin_sesion == "cero":
        for j in tabla.columns:
            primero = tabla[j].first_valid_index()
            if primero is not None:
                tabla.loc[(tabla.index >= primero) & ~con_sesion[j], j] = 0.0
    return tabla


def agudo_cronico(diaria: pd.DataFrame, cfg: ConfigCalculos) -> dict[str, pd.DataFrame]:
    """Calcula la carga aguda, la crónica y su cociente (agudo:crónico o ACWR).

    Args:
        diaria: Tabla días × jugadores, como la de carga_diaria().
        cfg: Configuración: método, ventanas y mínimo de días de histórico.

    Returns:
        Diccionario con ``aguda``, ``cronica`` y ``acwr``, cada una días × jugadores. Donde no hay
        histórico suficiente, o la crónica es 0, el valor es NaN.

    Raises:
        ValueError: Si ``cfg.metodo`` no es ``media_movil`` ni ``ewma``.
    """
    a, c = cfg.ventana_aguda, cfg.ventana_cronica
    if cfg.metodo == "media_movil" and cfg.dias_sin_sesion != "cero":
        # Los días sin sesión son NaN y no cuentan: media de los días con sesión de cada ventana.
        # El histórico se mide en días de calendario desde el primer registro del jugador.
        historial = diaria.notna().cummax().cumsum()
        aguda = diaria.rolling(a, min_periods=1).mean().where(historial >= a)
        if cfg.acoplado:
            cronica = diaria.rolling(c, min_periods=1).mean()
        else:
            cronica = diaria.shift(a).rolling(c - a, min_periods=1).mean()
        cronica = cronica.where(historial >= cfg.minimo_dias_cronica)
    elif cfg.metodo == "media_movil":
        aguda = diaria.rolling(a, min_periods=a).mean()
        if cfg.acoplado:
            cronica = diaria.rolling(c, min_periods=cfg.minimo_dias_cronica).mean()
        else:  # desacoplado: la crónica son los días anteriores a la ventana aguda
            n = c - a
            cronica = diaria.shift(a).rolling(n, min_periods=max(1, cfg.minimo_dias_cronica - a)).mean()
    elif cfg.metodo == "ewma":
        # Williams et al. (2017): lambda = 2 / (N + 1)
        aguda = diaria.ewm(alpha=2 / (a + 1), adjust=False, ignore_na=True).mean()
        cronica = diaria.ewm(alpha=2 / (c + 1), adjust=False, ignore_na=True).mean()
        dias_historial = diaria.notna().cumsum()
        cronica = cronica.where(dias_historial >= cfg.minimo_dias_cronica)
        aguda = aguda.where(dias_historial >= a)
    else:
        raise ValueError(f"Método desconocido: '{cfg.metodo}' (usa media_movil o ewma).")
    acwr = aguda / cronica.replace(0, np.nan)
    return {"aguda": aguda, "cronica": cronica, "acwr": acwr}


def zona(acwr: float, cfg: ConfigCalculos) -> str:
    """Clasifica un agudo:crónico en el semáforo.

    Args:
        acwr: Agudo:crónico. None o NaN si no se puede calcular.
        cfg: Configuración con los límites de las zonas.

    Returns:
        ``rojo``, ``ambar``, ``verde`` o ``sin_datos``.
    """
    if acwr is None or pd.isna(acwr):
        return "sin_datos"
    if acwr > cfg.zona_muy_alto:
        return "rojo"
    if acwr > cfg.zona_alto or acwr < cfg.zona_bajo:
        return "ambar"
    return "verde"


# ---------------------------------------------------------------------
# Alertas y estado del día
# ---------------------------------------------------------------------
def alertas_pico(sesiones: pd.DataFrame, cfg: ConfigCalculos, fecha: pd.Timestamp | None = None) -> pd.DataFrame:
    """Busca picos de carga en los últimos ``alerta_ventana_dias`` días hasta ``fecha``.

    Referencia: la suma de esos mismos días del microciclo en las ``alerta_semanas``
    semanas anteriores (misma ventana desplazada 7, 14, 21… días). Hay pico si se supera la
    referencia en ``alerta_umbral_pct`` % y, además, en el incremento mínimo de la métrica.

    Args:
        sesiones: Una fila por jugador y sesión.
        cfg: Configuración de las alertas.
        fecha: Último día de la ventana. Por defecto, el último día con datos.

    Returns:
        Una fila por jugador y métrica con pico, con las columnas ``jugador``, ``fecha``,
        ``metrica``, ``valor``, ``media``, ``pct`` y ``texto``. Vacío (con sus columnas) si no hay picos.
    """
    fecha = pd.Timestamp(fecha or sesiones["fecha"].max())
    n = cfg.alerta_ventana_dias
    minimos = dict(cfg.alerta_incremento_minimo)
    filas = []
    for metrica in cfg.alerta_metricas:
        if metrica not in sesiones.columns:
            continue
        diaria = carga_diaria(sesiones, metrica, "cero")
        sumas = diaria.rolling(n, min_periods=n).sum()
        if fecha not in sumas.index:
            continue
        referencias = [fecha - pd.Timedelta(days=7 * k) for k in range(1, cfg.alerta_semanas + 1)]
        referencias = [r for r in referencias if r in sumas.index]
        for jugador in sumas.columns:
            actual = sumas.at[fecha, jugador]
            previas = sumas.loc[referencias, jugador].dropna()
            if pd.isna(actual) or len(previas) < cfg.alerta_minimo_semanas:
                continue
            media = previas.mean()
            if not media or pd.isna(media):
                continue
            pct = (actual / media - 1) * 100
            if pct >= cfg.alerta_umbral_pct and actual - media >= minimos.get(metrica, 0.0):
                filas.append({
                    "jugador": jugador, "fecha": fecha, "metrica": metrica,
                    "valor": actual, "media": media, "pct": pct,
                    "texto": f"{NOMBRES.get(metrica, metrica)} de los últimos {n} días "
                             f"+{pct:.0f} % respecto a las {len(previas)} semanas anteriores",
                })
    return pd.DataFrame(filas, columns=["jugador", "fecha", "metrica", "valor", "media", "pct", "texto"])


def alerta(texto: str, nivel: str = "aviso", origen: str = "regla", tipo: str = "") -> dict:
    """Crea una alerta con su origen.

    Args:
        texto: Texto de la alerta. No lleva el nombre del jugador: lo pone quien lo muestra.
        nivel: «alta» (rojo) o «aviso» (ámbar).
        origen: «regla» (umbrales del cuerpo técnico) o «modelo» (predicción, experimental).
        tipo: Qué la ha generado (p. ej. ``acwr`` o ``pico``).

    Returns:
        Diccionario con ``origen``, ``tipo``, ``nivel`` y ``texto``.
    """
    return {"origen": origen, "tipo": tipo, "nivel": nivel, "texto": texto}


def estado_hoy(sesiones: pd.DataFrame, cfg: ConfigCalculos) -> pd.DataFrame:
    """Resume la situación de cada jugador el último día con datos: lo que muestra la pantalla «Hoy».

    Args:
        sesiones: Una fila por jugador y sesión.
        cfg: Configuración de los cálculos.

    Returns:
        Una fila por jugador con ``jugador``, ``carga_hoy``, ``aguda``, ``cronica``, ``acwr``,
        ``zona`` y ``alertas``, ordenada de rojo a sin datos y, dentro de cada zona, de mayor a menor
        agudo:crónico. La columna ``alertas`` es una lista de diccionarios (ver alerta()), de momento
        todas con origen «regla».

    Raises:
        KeyError: Si la métrica de carga no está en las sesiones.
        ValueError: Si el método de agudo:crónico no es válido.
    """
    diaria = carga_diaria(sesiones, cfg.metrica, cfg.dias_sin_sesion)
    ac = agudo_cronico(diaria, cfg)
    ultimo = diaria.index.max()
    picos = alertas_pico(sesiones, cfg, ultimo)
    filas = []
    for j in diaria.columns:
        acwr = ac["acwr"].at[ultimo, j]
        z = zona(acwr, cfg)
        alertas = []
        if z == "rojo":
            alertas.append(alerta(f"Agudo:crónico {acwr:.2f} (por encima de {cfg.zona_muy_alto})", "alta",
                                  tipo="acwr"))
        elif z == "ambar" and acwr < cfg.zona_bajo:
            alertas.append(alerta(f"Agudo:crónico {acwr:.2f} (carga baja, por debajo de {cfg.zona_bajo})",
                                  tipo="acwr"))
        elif z == "ambar":
            alertas.append(alerta(f"Agudo:crónico {acwr:.2f} (por encima de {cfg.zona_alto})", tipo="acwr"))
        for texto in picos.loc[picos["jugador"] == j, "texto"]:
            alertas.append(alerta(texto, tipo="pico"))
        filas.append({
            "jugador": j,
            "carga_hoy": diaria.at[ultimo, j],
            "aguda": ac["aguda"].at[ultimo, j],
            "cronica": ac["cronica"].at[ultimo, j],
            "acwr": acwr,
            "zona": z,
            "alertas": alertas,
        })
    orden = {"rojo": 0, "ambar": 1, "verde": 2, "sin_datos": 3}
    df = pd.DataFrame(filas)
    df["_o"] = df["zona"].map(orden)
    return df.sort_values(["_o", "acwr"], ascending=[True, False]).drop(columns="_o").reset_index(drop=True)

"""Clima con Open-Meteo (gratuita, sin llave). RF-24 y RF-39.

Si la API falla se devuelven valores None y las recomendaciones siguen sin clima.
"""

from __future__ import annotations

import logging
from datetime import date

import httpx

from ..core.config import get_settings
from . import cache

log = logging.getLogger(__name__)

# Códigos WMO que indican lluvia, llovizna, tormenta o nieve
CODIGOS_LLUVIA = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 99}


def geocodificar(ciudad: str) -> dict | None:
    clave = f"geo:{ciudad.lower()}"
    if (c := cache.obtener(clave)) is not None:
        return c
    s = get_settings()
    try:
        r = httpx.get(s.geocoding_url, params={"name": ciudad, "count": 1, "language": "es"}, timeout=5)
        r.raise_for_status()
        resultados = r.json().get("results") or []
    except httpx.HTTPError as exc:
        log.warning("Geocodificación falló: %s", exc)
        return None
    if not resultados:
        return None
    lugar = {
        "lat": resultados[0]["latitude"],
        "lon": resultados[0]["longitude"],
        "nombre": resultados[0].get("name"),
        "pais": resultados[0].get("country"),
    }
    cache.guardar(clave, lugar, 7 * 24 * 3600)
    return lugar


def clima_actual(ciudad: str | None) -> dict:
    vacio = {"ciudad": ciudad, "temperatura": None, "lluvia": False, "fuente": None}
    if not ciudad or not get_settings().clima_activado:
        return vacio
    clave = f"clima:{ciudad.lower()}"
    if (c := cache.obtener(clave)) is not None:
        return c
    lugar = geocodificar(ciudad)
    if not lugar:
        return vacio
    try:
        r = httpx.get(
            get_settings().clima_url,
            params={
                "latitude": lugar["lat"],
                "longitude": lugar["lon"],
                "current": "temperature_2m,precipitation,weather_code",
                "timezone": "auto",
            },
            timeout=5,
        )
        r.raise_for_status()
        actual = r.json()["current"]
    except (httpx.HTTPError, KeyError) as exc:
        log.warning("Clima falló: %s", exc)
        return vacio
    datos = {
        "ciudad": lugar["nombre"],
        "temperatura": actual.get("temperature_2m"),
        "lluvia": (actual.get("precipitation") or 0) > 0.2 or actual.get("weather_code") in CODIGOS_LLUVIA,
        "fuente": "open-meteo",
    }
    cache.guardar(clave, datos, 1800)
    return datos


def pronostico(ciudad: str, inicio: date, fin: date) -> dict:
    """Resumen del pronóstico del destino para las fechas del viaje (máx. 16 días hacia adelante)."""
    lugar = geocodificar(ciudad) if get_settings().clima_activado else None
    if not lugar:
        return {}
    try:
        r = httpx.get(
            get_settings().clima_url,
            params={
                "latitude": lugar["lat"],
                "longitude": lugar["lon"],
                "timezone": "auto",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
                "start_date": inicio.isoformat(),
                "end_date": fin.isoformat(),
            },
            timeout=6,
        )
        r.raise_for_status()
        d = r.json()["daily"]
    except (httpx.HTTPError, KeyError) as exc:
        log.info("Pronóstico no disponible para esas fechas: %s", exc)
        return {"disponible": False}
    maximas = [x for x in d.get("temperature_2m_max", []) if x is not None]
    minimas = [x for x in d.get("temperature_2m_min", []) if x is not None]
    lluvia = [x for x in d.get("precipitation_probability_max", []) if x is not None]
    if not maximas:
        return {"disponible": False}
    return {
        "disponible": True,
        "temp_max": max(maximas),
        "temp_min": min(minimas),
        "temp_promedio": round((sum(maximas) + sum(minimas)) / (len(maximas) + len(minimas)), 1),
        "prob_lluvia_max": max(lluvia) if lluvia else None,
        "dias": [
            {"fecha": f, "max": mx, "min": mn}
            for f, mx, mn in zip(d["time"], d["temperature_2m_max"], d["temperature_2m_min"])
        ],
    }

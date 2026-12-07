"""Cliente HTTP hacia el servicio de IA, con plan de contingencia.

Si el servicio de IA no responde, las recomendaciones caen a un motor de
reglas mínimo local para que la app siga funcionando (sección 7.3).
"""

from __future__ import annotations

import itertools
import logging

import httpx

from ..core.config import get_settings

log = logging.getLogger(__name__)


class IANoDisponible(Exception):
    pass


def _post(ruta: str, **kwargs) -> dict:
    s = get_settings()
    try:
        r = httpx.post(f"{s.ai_service_url}{ruta}", timeout=s.ai_timeout_s, **kwargs)
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Servicio de IA no disponible (%s): %s", ruta, exc)
        raise IANoDisponible(str(exc)) from exc


def analizar_imagen(datos: bytes, nombre: str = "foto.jpg", incluir_sin_fondo: bool = True) -> dict:
    return _post(
        "/analizar",
        files={"archivo": (nombre, datos, "image/jpeg")},
        params={"incluir_sin_fondo": str(incluir_sin_fondo).lower()},
    )


def recomendar_outfits(payload: dict) -> dict:
    try:
        return _post("/recomendar/outfits", json=payload)
    except IANoDisponible:
        return _outfits_contingencia(payload)


def que_combina(payload: dict) -> dict:
    try:
        return _post("/recomendar/combina", json=payload)
    except IANoDisponible:
        base = next((p for p in payload["prendas"] if p["id"] == payload["prenda_base_id"]), None)
        otros = [
            p
            for p in payload["prendas"]
            if base and p["grupo"] != base["grupo"] and p["grupo"] not in ("interior", "medias")
        ]
        return {
            "sugerencias": [
                {"prenda_id": p["id"], "puntaje": 0.5, "razon": "sugerencia básica (IA no disponible)"}
                for p in otros[: payload.get("cantidad", 6)]
            ]
        }


def recomendar_maleta(payload: dict) -> dict:
    return _post("/recomendar/maleta", json=payload)


def evaluar_maleta(payload: dict) -> dict:
    return _post("/maleta/evaluar", json=payload)


def _outfits_contingencia(payload: dict) -> dict:
    """Motor mínimo: una prenda por grupo, priorizando neutros y poco usadas."""
    por_grupo: dict[str, list[dict]] = {}
    for p in payload["prendas"]:
        por_grupo.setdefault(p["grupo"], []).append(p)
    for lista in por_grupo.values():
        lista.sort(key=lambda p: p.get("veces_usada", 0))
    sup, inf, cal = (por_grupo.get(g, [])[:3] for g in ("superior", "inferior", "calzado"))
    outfits = []
    for s_, i_, c_ in itertools.product(sup or [None], inf or [None], cal or [None]):
        ids = [x["id"] for x in (s_, i_, c_) if x]
        if len(ids) >= 2:
            outfits.append(
                {
                    "prendas": ids,
                    "puntaje": 0.5,
                    "explicacion": ["Recomendación básica: el servicio de IA no está disponible."],
                }
            )
        if len(outfits) >= payload.get("cantidad", 3):
            break
    return {"outfits": outfits, "motor": "contingencia"}

"""Caché y límite de peticiones con Redis; si Redis no está, se usa memoria."""

from __future__ import annotations

import json
import logging
import time

from ..core.config import get_settings

log = logging.getLogger(__name__)
_redis = None
_redis_probado = False
_memoria: dict[str, tuple[float, str]] = {}


def _cliente():
    global _redis, _redis_probado
    if _redis_probado:
        return _redis
    _redis_probado = True
    url = get_settings().redis_url
    if url:
        try:
            import redis

            _redis = redis.Redis.from_url(url, socket_timeout=1)
            _redis.ping()
        except Exception as exc:  # pragma: no cover
            log.warning("Redis no disponible, se usa caché en memoria: %s", exc)
            _redis = None
    return _redis


def obtener(clave: str):
    r = _cliente()
    if r is not None:  # pragma: no cover
        v = r.get(clave)
        return json.loads(v) if v else None
    item = _memoria.get(clave)
    if item and item[0] > time.time():
        return json.loads(item[1])
    return None


def guardar(clave: str, valor, segundos: int) -> None:
    r = _cliente()
    if r is not None:  # pragma: no cover
        r.setex(clave, segundos, json.dumps(valor))
    else:
        _memoria[clave] = (time.time() + segundos, json.dumps(valor))


def superar_limite(clave: str, maximo: int, ventana_s: int = 60) -> bool:
    """Devuelve True si se superó el límite de peticiones en la ventana."""
    r = _cliente()
    k = f"rl:{clave}:{int(time.time() // ventana_s)}"
    if r is not None:  # pragma: no cover
        n = r.incr(k)
        r.expire(k, ventana_s)
        return n > maximo
    exp, v = _memoria.get(k, (time.time() + ventana_s, "0"))
    n = int(v) + 1
    _memoria[k] = (exp, str(n))
    return n > maximo


def limpiar_memoria() -> None:
    _memoria.clear()

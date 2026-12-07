"""Métricas en formato de texto de Prometheus (observabilidad, fase 7).

Implementación mínima sin dependencias: cuenta peticiones por método, ruta y
código, y mide la latencia en un histograma. Prometheus la lee en GET /metrics.
Cada proceso (worker de uvicorn) lleva sus propios contadores; Prometheus los
agrega con sum() por instancia, lo cual es suficiente para el entorno de demostración.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse

CUBETAS = (0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)

_lock = threading.Lock()
_peticiones: dict[tuple[str, str, int], int] = defaultdict(int)
_hist: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0] * (len(CUBETAS) + 1))
_suma: dict[tuple[str, str], float] = defaultdict(float)
_inicio = time.time()


def _ruta_plantilla(request: Request) -> str:
    """Usa la plantilla de la ruta (/prendas/{prenda_id}) para no crear una serie por id."""
    if request.scope.get("route") is None:
        return "sin_ruta"  # 404: no se crea una serie por cada URL inexistente
    ruta = request.url.path
    for nombre, valor in request.path_params.items():
        ruta = ruta.replace(f"/{valor}", f"/{{{nombre}}}", 1)
    return ruta


class MiddlewareMetricas(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        t0 = time.perf_counter()
        codigo = 500
        try:
            respuesta = await call_next(request)
            codigo = respuesta.status_code
            return respuesta
        finally:
            dur = time.perf_counter() - t0
            ruta = _ruta_plantilla(request)
            if ruta != "/metrics":
                clave = (request.method, ruta)
                with _lock:
                    _peticiones[(request.method, ruta, codigo)] += 1
                    _suma[clave] += dur
                    cubetas = _hist[clave]
                    for i, limite in enumerate(CUBETAS):
                        if dur <= limite:
                            cubetas[i] += 1
                            break
                    else:
                        cubetas[-1] += 1


def _esc(v: str) -> str:
    return v.replace("\\", "\\\\").replace('"', '\\"')


def exportar() -> PlainTextResponse:
    lineas = [
        "# HELP closetia_uptime_segundos Tiempo desde que inició el proceso.",
        "# TYPE closetia_uptime_segundos gauge",
        f"closetia_uptime_segundos {time.time() - _inicio:.0f}",
        "# HELP closetia_http_peticiones_total Peticiones HTTP atendidas.",
        "# TYPE closetia_http_peticiones_total counter",
    ]
    with _lock:
        for (metodo, ruta, codigo), n in sorted(_peticiones.items()):
            lineas.append(
                f'closetia_http_peticiones_total{{metodo="{metodo}",ruta="{_esc(ruta)}",codigo="{codigo}"}} {n}'
            )
        lineas += [
            "# HELP closetia_http_duracion_segundos Latencia de las peticiones HTTP.",
            "# TYPE closetia_http_duracion_segundos histogram",
        ]
        for (metodo, ruta), cubetas in sorted(_hist.items()):
            etiquetas = f'metodo="{metodo}",ruta="{_esc(ruta)}"'
            acumulado = 0
            for limite, n in zip(CUBETAS, cubetas):
                acumulado += n
                lineas.append(f'closetia_http_duracion_segundos_bucket{{{etiquetas},le="{limite}"}} {acumulado}')
            acumulado += cubetas[-1]
            lineas.append(f'closetia_http_duracion_segundos_bucket{{{etiquetas},le="+Inf"}} {acumulado}')
            lineas.append(f"closetia_http_duracion_segundos_sum{{{etiquetas}}} {_suma[(metodo, ruta)]:.6f}")
            lineas.append(f"closetia_http_duracion_segundos_count{{{etiquetas}}} {acumulado}")
    return PlainTextResponse("\n".join(lineas) + "\n", media_type="text/plain; version=0.0.4")

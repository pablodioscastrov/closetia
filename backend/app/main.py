import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .core import metricas
from .core.config import get_settings
from .routers import auth, catalogos, outfits, prendas, recomendaciones, usuarios, viajes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("closetia")

s = get_settings()
app = FastAPI(
    title=s.app_nombre,
    version="1.0.0",
    description="API REST de ClosetIA: closet digital con recomendaciones de outfits y maletas con IA.",
    docs_url="/docs",
    openapi_url="/api/v1/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in s.cors_origenes.split(",")],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(metricas.MiddlewareMetricas)

PREFIJO = "/api/v1"
for r in (auth, usuarios, catalogos, prendas, outfits, recomendaciones, viajes):
    app.include_router(r.router, prefix=PREFIJO)


@app.exception_handler(Exception)
async def error_no_controlado(request: Request, exc: Exception):  # pragma: no cover
    log.exception("Error no controlado en %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Error interno del servidor"})


@app.get("/salud", tags=["Sistema"])
def salud():
    return {"estado": "ok", "version": app.version}


@app.get("/metrics", tags=["Sistema"], include_in_schema=False)
def metrics():
    """Métricas para Prometheus. En producción el proxy (Caddy) no expone esta ruta a internet."""
    return metricas.exportar()

"""Servicio de IA de ClosetIA (FastAPI).

Endpoints:
  GET  /salud
  POST /analizar                    foto -> categoría, color, usos, fondo removido, embedding
  POST /recomendar/outfits          outfits completos según contexto
  POST /recomendar/combina          qué combina con una prenda base
  POST /recomendar/maleta           maleta cápsula (modo automático o mixto)
  POST /maleta/evaluar              outfits posibles y huérfanas (modo manual)
  POST /maleta/cantidades           cantidades sugeridas por días
"""

from __future__ import annotations

import base64
import io
import logging
import os

from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

from .recomendador.compatibilidad import Contexto, Prenda
from .recomendador.maleta import cantidades_sugeridas, evaluar_seleccion, recomendar_maleta
from .recomendador.outfits import generar_outfits, que_combina
from .vision.clasificador import clasificar, embedding, metodo_activo, sugerir_usos
from .vision.color import extraer_colores
from .vision.fondo import a_png, remover_fondo

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
app = FastAPI(title="ClosetIA - Servicio de IA", version="1.0.0")

MAX_BYTES = int(os.getenv("MAX_IMAGEN_MB", "10")) * 1024 * 1024


# ---------- Esquemas ----------
class PrendaIn(BaseModel):
    id: int
    grupo: str
    categoria: str = ""
    color_hex: str | None = None
    color_nombre: str | None = None
    temporada: str | None = None
    usos: list[str] = Field(default_factory=list)
    veces_usada: int = 0
    dias_desde_ultimo_uso: int | None = None
    favorita: bool = False
    embedding: list[float] | None = None

    def a_dominio(self) -> Prenda:
        return Prenda(**self.model_dump())


class ContextoIn(BaseModel):
    ocasion: str | None = None
    uso: str | None = None
    temperatura: float | None = None
    lluvia: bool = False
    permitir_mezclar: bool = False
    preferencias_pares: dict[str, float] = Field(default_factory=dict)
    usos_permitidos: list[str] = Field(default_factory=list)

    def a_dominio(self) -> Contexto:
        return Contexto(**self.model_dump())


class OutfitsIn(BaseModel):
    prendas: list[PrendaIn]
    contexto: ContextoIn = Field(default_factory=ContextoIn)
    cantidad: int = Field(3, ge=1, le=10)
    prenda_base_id: int | None = None
    recientes: list[list[int]] = Field(default_factory=list)


class CombinaIn(BaseModel):
    prendas: list[PrendaIn]
    prenda_base_id: int
    contexto: ContextoIn = Field(default_factory=ContextoIn)
    cantidad: int = 6


class MaletaIn(BaseModel):
    prendas: list[PrendaIn]
    cantidades: dict[str, int]
    contexto: ContextoIn = Field(default_factory=ContextoIn)
    fijas: list[int] = Field(default_factory=list)
    busqueda_local: bool = True


class EvaluarIn(BaseModel):
    prendas: list[PrendaIn]
    cantidades: dict[str, int] = Field(default_factory=dict)
    contexto: ContextoIn = Field(default_factory=ContextoIn)


class CantidadesIn(BaseModel):
    dias: int
    lavanderia: bool = False
    frio: bool = False
    deportivo: bool = False


# ---------- Endpoints ----------
@app.get("/salud")
def salud():
    return {"estado": "ok", "clasificador": metodo_activo(), "rembg": os.getenv("REMBG_ACTIVADO", "0") == "1"}


@app.post("/analizar")
async def analizar(archivo: UploadFile = File(...), incluir_sin_fondo: bool = True):
    datos = await archivo.read()
    if len(datos) > MAX_BYTES:
        raise HTTPException(413, "La imagen supera el tamaño máximo permitido")
    try:
        img = Image.open(io.BytesIO(datos))
        img = ImageOps.exif_transpose(img)
        img.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "El archivo no es una imagen válida")
    img.thumbnail((1024, 1024))

    sin_fondo, metodo_fondo = remover_fondo(img)
    colores = extraer_colores(sin_fondo, k=4)
    clasif = clasificar(sin_fondo)
    usos = sugerir_usos(clasif.categoria, [c.hex for c in colores])
    respuesta = {
        "categoria_sugerida": clasif.categoria,
        "confianza": clasif.confianza,
        "alternativas": [{"categoria": c, "confianza": s} for c, s in clasif.alternativas],
        "metodo_clasificacion": clasif.metodo,
        "color_principal": colores[0].__dict__ if colores else None,
        "paleta": [c.__dict__ for c in colores],
        "usos_sugeridos": usos,
        "embedding": embedding(sin_fondo),
        "metodo_fondo": metodo_fondo,
    }
    if incluir_sin_fondo:
        respuesta["imagen_sin_fondo_png_b64"] = base64.b64encode(a_png(sin_fondo)).decode()
    return respuesta


@app.post("/recomendar/outfits")
def recomendar_outfits(datos: OutfitsIn):
    ctx = datos.contexto.a_dominio()
    prendas = [p.a_dominio() for p in datos.prendas]
    outfits = generar_outfits(prendas, ctx, datos.cantidad, datos.prenda_base_id, [set(r) for r in datos.recientes])
    return {"outfits": [o.__dict__ for o in outfits], "motor": "reglas+contenido+retroalimentacion"}


@app.post("/recomendar/combina")
def recomendar_combina(datos: CombinaIn):
    ctx = datos.contexto.a_dominio()
    res = que_combina([p.a_dominio() for p in datos.prendas], datos.prenda_base_id, ctx, datos.cantidad)
    return {"sugerencias": [{"prenda_id": i, "puntaje": s, "razon": r} for i, s, r in res]}


@app.post("/recomendar/maleta")
def maleta(datos: MaletaIn):
    res = recomendar_maleta(
        [p.a_dominio() for p in datos.prendas],
        datos.cantidades,
        datos.contexto.a_dominio(),
        datos.fijas,
        datos.busqueda_local,
    )
    return res.__dict__


@app.post("/maleta/evaluar")
def maleta_evaluar(datos: EvaluarIn):
    res = evaluar_seleccion([p.a_dominio() for p in datos.prendas], datos.cantidades, datos.contexto.a_dominio())
    return res.__dict__


@app.post("/maleta/cantidades")
def maleta_cantidades(datos: CantidadesIn):
    return cantidades_sugeridas(datos.dias, datos.lavanderia, datos.frio, datos.deportivo)

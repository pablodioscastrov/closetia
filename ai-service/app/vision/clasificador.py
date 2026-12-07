"""Clasificación de prendas (RF-08), sugerencia de uso (RF-34) y embeddings.

- Si existe un modelo ONNX entrenado (ver training/train_classifier.py) en
  MODELO_CLASIFICADOR (por defecto models/clasificador.onnx) junto con su
  archivo de clases, se usa ese modelo.
- Si no, se usa una heurística basada en la forma de la silueta y el color.
  Su confianza es baja a propósito: la app siempre deja corregir al usuario.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from .color import extraer_colores, rgb_a_lab, tono_saturacion

log = logging.getLogger(__name__)

RAIZ = Path(__file__).resolve().parents[2]
RUTA_MODELO = Path(os.getenv("MODELO_CLASIFICADOR", RAIZ / "models" / "clasificador.onnx"))
RUTA_CLASES = RUTA_MODELO.with_suffix(".clases.json")

# Usos por defecto según la categoría (RF-33). Deben coincidir con los slugs del backend.
USOS_POR_CATEGORIA: dict[str, list[str]] = {
    "camiseta": ["diario"],
    "camisa": ["trabajo", "salir"],
    "blusa": ["salir", "trabajo"],
    "sudadera": ["diario", "frio"],
    "saco": ["diario", "frio"],
    "chaqueta": ["frio", "salir"],
    "abrigo": ["frio", "trabajo"],
    "jean": ["diario", "salir"],
    "pantalon": ["trabajo", "diario"],
    "short": ["diario", "playa"],
    "falda": ["salir", "diario"],
    "vestido": ["salir"],
    "enterizo": ["salir", "diario"],
    "tenis": ["deportivo", "diario"],
    "zapato": ["trabajo", "salir"],
    "sandalia": ["playa", "diario"],
    "bota": ["frio", "salir"],
    "ropa-interior": ["diario"],
    "medias": ["diario"],
    "gorra": ["diario", "deportivo"],
    "accesorio": ["diario"],
    "pantaloneta-deportiva": ["deportivo"],
    "camiseta-deportiva": ["deportivo"],
}


@dataclass
class Clasificacion:
    categoria: str
    confianza: float
    alternativas: list[tuple[str, float]] = field(default_factory=list)
    metodo: str = "heuristico"


class _ModeloOnnx:  # pragma: no cover - solo cuando hay modelo entrenado
    def __init__(self, ruta: Path, clases: list[str]):
        import onnxruntime as ort

        self.sesion = ort.InferenceSession(str(ruta), providers=["CPUExecutionProvider"])
        self.entrada = self.sesion.get_inputs()[0].name
        self.clases = clases

    def _preprocesar(self, img: Image.Image) -> np.ndarray:
        """Igual que el entrenamiento (CuadradoBlanco + 224x224): fondo blanco y cuadrado sin deformar."""
        if img.mode == "RGBA":
            rgb = Image.new("RGB", img.size, (255, 255, 255))
            rgb.paste(img, mask=img.getchannel("A"))
        else:
            rgb = img.convert("RGB")
        lado = max(rgb.size)
        cuadrado = Image.new("RGB", (lado, lado), (255, 255, 255))
        cuadrado.paste(rgb, ((lado - rgb.width) // 2, (lado - rgb.height) // 2))
        x = np.asarray(cuadrado.resize((224, 224), Image.BILINEAR), dtype=np.float32) / 255.0
        x = (x - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])
        return x.transpose(2, 0, 1)[None].astype(np.float32)

    def predecir(self, img: Image.Image) -> tuple[np.ndarray, np.ndarray]:
        salidas = self.sesion.run(None, {self.entrada: self._preprocesar(img)})
        logits = salidas[0][0]
        emb = salidas[1][0] if len(salidas) > 1 else logits
        e = np.exp(logits - logits.max())
        return e / e.sum(), emb


_modelo: _ModeloOnnx | None = None
_modelo_cargado = False


def _obtener_modelo() -> _ModeloOnnx | None:
    global _modelo, _modelo_cargado
    if _modelo_cargado:
        return _modelo
    _modelo_cargado = True
    if RUTA_MODELO.exists() and RUTA_CLASES.exists():
        try:
            clases = json.loads(RUTA_CLASES.read_text(encoding="utf-8"))
            _modelo = _ModeloOnnx(RUTA_MODELO, clases)
            log.info("Modelo ONNX cargado con %d clases", len(clases))
        except Exception as exc:  # pragma: no cover
            log.warning("No se pudo cargar el modelo ONNX: %s", exc)
    return _modelo


def metodo_activo() -> str:
    return "onnx" if _obtener_modelo() else "heuristico"


def _silueta(img: Image.Image) -> tuple[float, float]:
    """Devuelve (alto/ancho, fracción ocupada) de la silueta de la prenda."""
    if img.mode == "RGBA":
        alfa = np.asarray(img.getchannel("A")) > 20
    else:
        rgb = np.asarray(img.convert("RGB").resize((128, 128)), dtype=np.float64)
        lab = rgb_a_lab(rgb)
        fondo = np.median(np.concatenate([lab[:3, :3].reshape(-1, 3), lab[-3:, -3:].reshape(-1, 3)]), 0)
        alfa = np.linalg.norm(lab - fondo, axis=2) > 14
    ys, xs = np.where(alfa)
    if len(ys) == 0:
        return 1.0, 1.0
    alto = ys.max() - ys.min() + 1
    ancho = xs.max() - xs.min() + 1
    relleno = alfa[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1].mean()
    return alto / ancho, float(relleno)


def _heuristica(img: Image.Image) -> Clasificacion:
    proporcion, relleno = _silueta(img)
    colores = extraer_colores(img, k=3)
    principal = colores[0].nombre if colores else "gris"
    candidatos: dict[str, float] = {}
    if proporcion < 0.62:
        candidatos = {"tenis": 0.45, "zapato": 0.25, "sandalia": 0.1}
    elif proporcion > 1.55:
        if principal in ("azul denim", "azul", "azul marino", "azul claro"):
            candidatos = {"jean": 0.5, "pantalon": 0.3}
        else:
            candidatos = {"pantalon": 0.45, "jean": 0.2, "vestido": 0.15}
    elif proporcion > 1.25:
        candidatos = {"vestido": 0.3, "camisa": 0.25, "sudadera": 0.2, "pantalon": 0.15}
    elif relleno < 0.55:
        candidatos = {"camiseta": 0.35, "saco": 0.25, "sudadera": 0.2}
    else:
        candidatos = {"camiseta": 0.4, "sudadera": 0.2, "short": 0.15, "ropa-interior": 0.1}
    orden = sorted(candidatos.items(), key=lambda kv: -kv[1])
    return Clasificacion(
        categoria=orden[0][0], confianza=round(orden[0][1], 2), alternativas=orden[1:], metodo="heuristico"
    )


def clasificar(img: Image.Image) -> Clasificacion:
    modelo = _obtener_modelo()
    if modelo is None:
        return _heuristica(img)
    probs, _ = modelo.predecir(img)  # pragma: no cover
    orden = np.argsort(-probs)  # pragma: no cover
    return Clasificacion(  # pragma: no cover
        categoria=modelo.clases[orden[0]],
        confianza=round(float(probs[orden[0]]), 3),
        alternativas=[(modelo.clases[i], round(float(probs[i]), 3)) for i in orden[1:4]],
        metodo="onnx",
    )


def sugerir_usos(categoria: str, colores_hex: list[str]) -> list[str]:
    """RF-34: uso probable a partir de la categoría y del color."""
    usos = list(USOS_POR_CATEGORIA.get(categoria, ["diario"]))
    if colores_hex:
        _, sat, lum = tono_saturacion(colores_hex[0])
        # Colores neón o muy saturados en tenis/camisetas suelen ser deportivos.
        if sat > 0.75 and 0.35 < lum < 0.7 and categoria in ("tenis", "camiseta", "short", "gorra"):
            if "deportivo" not in usos:
                usos.insert(0, "deportivo")
    return usos


def embedding(img: Image.Image) -> list[float]:
    """Vector de características para similitud entre prendas.

    Con modelo: penúltima capa de la red. Sin modelo: histograma de color en LAB
    (4x4x4 = 64) más 2 rasgos de forma, normalizado (L2).
    """
    modelo = _obtener_modelo()
    if modelo is not None:  # pragma: no cover
        _, emb = modelo.predecir(img)
        v = np.asarray(emb, dtype=np.float64)
    else:
        from .color import pixeles_de_prenda

        lab = rgb_a_lab(pixeles_de_prenda(img, 64))
        rangos = [(0, 100), (-80, 80), (-80, 80)]
        hist, _ = np.histogramdd(lab, bins=(4, 4, 4), range=rangos)
        v = hist.flatten() / max(1, len(lab))
        proporcion, relleno = _silueta(img)
        v = np.concatenate([v, [min(proporcion, 3) / 3, relleno]])
    n = np.linalg.norm(v)
    return [round(float(x), 5) for x in (v / n if n else v)]

"""Remoción de fondo y recorte de la prenda (RF-09).

Estrategia en dos niveles:
1. Si la librería `rembg` (U²-Net) está instalada y REMBG_ACTIVADO=1, se usa.
2. Si no, un método clásico: se estima el color del fondo a partir de las
   esquinas y se vuelven transparentes los píxeles parecidos, conectados al
   borde. Funciona bien con fotos sobre fondo liso (cama, pared, piso).
"""

from __future__ import annotations

import io
import logging
import os
from collections import deque

import numpy as np
from PIL import Image

from .color import rgb_a_lab

log = logging.getLogger(__name__)

_rembg_session = None


def _rembg_disponible() -> bool:
    if os.getenv("REMBG_ACTIVADO", "0") != "1":
        return False
    try:
        import rembg  # noqa: F401

        return True
    except Exception:  # pragma: no cover
        return False


def _con_rembg(img: Image.Image) -> Image.Image:  # pragma: no cover - requiere modelo
    global _rembg_session
    from rembg import new_session, remove

    if _rembg_session is None:
        _rembg_session = new_session(os.getenv("REMBG_MODELO", "u2netp"))
    return remove(img, session=_rembg_session)


def _clasico(img: Image.Image, umbral: float = 14.0) -> Image.Image:
    rgb_img = img.convert("RGB")
    trabajo = rgb_img.copy()
    trabajo.thumbnail((256, 256))
    rgb = np.asarray(trabajo, dtype=np.float64)
    h, w, _ = rgb.shape
    lab = rgb_a_lab(rgb)
    esquinas = np.concatenate(
        [
            lab[:4, :4].reshape(-1, 3),
            lab[:4, -4:].reshape(-1, 3),
            lab[-4:, :4].reshape(-1, 3),
            lab[-4:, -4:].reshape(-1, 3),
        ]
    )
    fondo = np.median(esquinas, axis=0)
    parecido = np.linalg.norm(lab - fondo, axis=2) < umbral

    # Relleno por inundación desde los bordes: solo es fondo lo conectado al borde.
    es_fondo = np.zeros((h, w), dtype=bool)
    cola: deque[tuple[int, int]] = deque()
    for x in range(w):
        for y in (0, h - 1):
            if parecido[y, x] and not es_fondo[y, x]:
                es_fondo[y, x] = True
                cola.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if parecido[y, x] and not es_fondo[y, x]:
                es_fondo[y, x] = True
                cola.append((y, x))
    while cola:
        y, x = cola.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and parecido[ny, nx] and not es_fondo[ny, nx]:
                es_fondo[ny, nx] = True
                cola.append((ny, nx))

    if es_fondo.mean() > 0.97 or es_fondo.mean() < 0.01:
        # No se detectó un fondo claro: se devuelve la imagen sin cambios.
        return rgb_img.convert("RGBA")

    mascara = Image.fromarray(((~es_fondo) * 255).astype(np.uint8)).resize(rgb_img.size, Image.BILINEAR)
    salida = rgb_img.convert("RGBA")
    salida.putalpha(mascara)
    return salida


def recortar(img: Image.Image) -> Image.Image:
    """Recorta la imagen al rectángulo que contiene la prenda (canal alfa)."""
    if img.mode != "RGBA":
        return img
    bbox = img.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox()
    return img.crop(bbox) if bbox else img


def remover_fondo(img: Image.Image) -> tuple[Image.Image, str]:
    """Devuelve (imagen RGBA recortada, método usado)."""
    if _rembg_disponible():
        try:
            return recortar(_con_rembg(img)), "rembg"
        except Exception as exc:  # pragma: no cover
            log.warning("rembg falló, se usa el método clásico: %s", exc)
    return recortar(_clasico(img)), "clasico"


def a_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()

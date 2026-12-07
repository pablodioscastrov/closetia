"""Extracción de color dominante y paleta secundaria (RF-10).

Se usa K-Means en el espacio de color CIE LAB (perceptualmente uniforme) y
luego cada centroide se traduce al nombre de color en español más cercano.
Solo depende de numpy y Pillow.
"""

from __future__ import annotations

import colorsys
from dataclasses import dataclass

import numpy as np
from PIL import Image

# Paleta de referencia (nombre en español -> RGB). Se compara en LAB.
COLORES_REFERENCIA: dict[str, tuple[int, int, int]] = {
    "negro": (20, 20, 20),
    "gris oscuro": (70, 70, 70),
    "gris": (128, 128, 128),
    "gris claro": (195, 195, 195),
    "blanco": (245, 245, 245),
    "beige": (220, 200, 165),
    "crema": (245, 235, 210),
    "café": (110, 70, 40),
    "camel": (190, 140, 80),
    "rojo": (200, 30, 40),
    "vinotinto": (110, 20, 40),
    "rosado": (240, 150, 180),
    "fucsia": (220, 40, 140),
    "naranja": (240, 130, 30),
    "amarillo": (245, 215, 40),
    "mostaza": (200, 160, 40),
    "verde": (40, 150, 60),
    "verde oliva": (110, 115, 50),
    "verde militar": (75, 85, 55),
    "verde menta": (160, 220, 190),
    "turquesa": (40, 190, 190),
    "azul claro": (140, 190, 230),
    "azul": (40, 80, 200),
    "azul rey": (30, 60, 170),
    "azul marino": (25, 35, 75),
    "azul denim": (80, 110, 150),
    "morado": (110, 50, 150),
    "lila": (190, 160, 220),
}

# Colores que combinan con casi todo
NEUTROS = {
    "negro",
    "gris oscuro",
    "gris",
    "gris claro",
    "blanco",
    "beige",
    "crema",
    "café",
    "camel",
    "azul marino",
    "azul denim",
}


def _srgb_a_lineal(c: np.ndarray) -> np.ndarray:
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def rgb_a_lab(rgb: np.ndarray) -> np.ndarray:
    """Convierte un arreglo (..., 3) RGB 0-255 a LAB (D65)."""
    rgb = np.asarray(rgb, dtype=np.float64)
    lin = _srgb_a_lineal(rgb)
    m = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ]
    )
    xyz = lin @ m.T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    eps = 216 / 24389
    k = 24389 / 27
    f = np.where(xyz > eps, np.cbrt(xyz), (k * xyz + 16) / 116)
    l_ = 116 * f[..., 1] - 16
    a = 500 * (f[..., 0] - f[..., 1])
    b = 200 * (f[..., 1] - f[..., 2])
    return np.stack([l_, a, b], axis=-1)


def lab_a_rgb(lab: np.ndarray) -> np.ndarray:
    lab = np.asarray(lab, dtype=np.float64)
    fy = (lab[..., 0] + 16) / 116
    fx = fy + lab[..., 1] / 500
    fz = fy - lab[..., 2] / 200
    eps = 216 / 24389
    k = 24389 / 27

    def inv(f):
        f3 = f**3
        return np.where(f3 > eps, f3, (116 * f - 16) / k)

    xyz = np.stack([inv(fx), inv(fy), inv(fz)], axis=-1) * np.array([0.95047, 1.0, 1.08883])
    m_inv = np.array(
        [
            [3.2404542, -1.5371385, -0.4985314],
            [-0.9692660, 1.8760108, 0.0415560],
            [0.0556434, -0.2040259, 1.0572252],
        ]
    )
    lin = np.clip(xyz @ m_inv.T, 0, 1)
    srgb = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - 0.055)
    return np.clip(srgb * 255, 0, 255)


_NOMBRES = list(COLORES_REFERENCIA.keys())
_LAB_REF = rgb_a_lab(np.array(list(COLORES_REFERENCIA.values())))


def nombre_color(rgb: tuple[int, int, int]) -> str:
    lab = rgb_a_lab(np.array(rgb))
    d = np.linalg.norm(_LAB_REF - lab, axis=1)
    return _NOMBRES[int(np.argmin(d))]


def hex_a_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_a_hex(rgb) -> str:
    r, g, b = (int(round(x)) for x in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def tono_saturacion(hex_color: str) -> tuple[float, float, float]:
    """Devuelve (tono en grados, saturación 0-1, luminosidad 0-1)."""
    r, g, b = hex_a_rgb(hex_color)
    h, l_, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return h * 360, s, l_


def kmeans(datos: np.ndarray, k: int, iteraciones: int = 20, semilla: int = 42):
    """K-Means simple con inicialización k-means++."""
    rng = np.random.default_rng(semilla)
    n = len(datos)
    k = min(k, n)
    centros = [datos[rng.integers(n)]]
    for _ in range(1, k):
        d2 = np.min(((datos[:, None, :] - np.array(centros)[None]) ** 2).sum(-1), axis=1)
        total = d2.sum()
        if total == 0:
            break
        centros.append(datos[rng.choice(n, p=d2 / total)])
    centros = np.array(centros)
    for _ in range(iteraciones):
        dist = ((datos[:, None, :] - centros[None]) ** 2).sum(-1)
        etiquetas = dist.argmin(1)
        nuevos = np.array(
            [datos[etiquetas == i].mean(0) if np.any(etiquetas == i) else centros[i] for i in range(len(centros))]
        )
        if np.allclose(nuevos, centros):
            break
        centros = nuevos
    dist = ((datos[:, None, :] - centros[None]) ** 2).sum(-1)
    etiquetas = dist.argmin(1)
    return centros, etiquetas


@dataclass
class ColorDetectado:
    hex: str
    nombre: str
    proporcion: float


def pixeles_de_prenda(img: Image.Image, max_lado: int = 96) -> np.ndarray:
    """Devuelve los píxeles RGB que pertenecen a la prenda.

    Si la imagen tiene canal alfa (fondo removido) se usan solo los píxeles
    opacos. Si no, se descarta un marco del 12% en los bordes (normalmente es
    fondo) y los píxeles muy parecidos al color de las esquinas.
    """
    img = img.copy()
    img.thumbnail((max_lado, max_lado))
    if img.mode in ("RGBA", "LA") or "transparency" in img.info:
        rgba = np.asarray(img.convert("RGBA"), dtype=np.float64)
        mascara = rgba[..., 3] > 128
        px = rgba[..., :3][mascara]
        if len(px) > 20:
            return px
    rgb = np.asarray(img.convert("RGB"), dtype=np.float64)
    h, w, _ = rgb.shape
    esquinas = np.concatenate(
        [
            rgb[:3, :3].reshape(-1, 3),
            rgb[:3, -3:].reshape(-1, 3),
            rgb[-3:, :3].reshape(-1, 3),
            rgb[-3:, -3:].reshape(-1, 3),
        ]
    )
    fondo = np.median(esquinas, axis=0)
    my, mx = int(h * 0.12), int(w * 0.12)
    centro = rgb[my : h - my or h, mx : w - mx or w].reshape(-1, 3)
    lab_c = rgb_a_lab(centro)
    lab_f = rgb_a_lab(fondo)
    lejos = np.linalg.norm(lab_c - lab_f, axis=1) > 12
    px = centro[lejos]
    return px if len(px) > 20 else centro


def extraer_colores(img: Image.Image, k: int = 4) -> list[ColorDetectado]:
    px = pixeles_de_prenda(img)
    lab = rgb_a_lab(px)
    centros, etiquetas = kmeans(lab, k)
    conteos = np.bincount(etiquetas, minlength=len(centros))
    orden = np.argsort(-conteos)
    total = conteos.sum()
    resultado: list[ColorDetectado] = []
    for i in orden:
        if conteos[i] == 0:
            continue
        rgb = lab_a_rgb(centros[i])
        resultado.append(
            ColorDetectado(
                hex=rgb_a_hex(rgb), nombre=nombre_color(tuple(rgb)), proporcion=round(float(conteos[i] / total), 3)
            )
        )
    return resultado

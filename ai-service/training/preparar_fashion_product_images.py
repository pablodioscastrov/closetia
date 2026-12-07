"""Convierte el dataset "Fashion Product Images (Small)" de Kaggle a carpetas por clase.

Descarga: https://www.kaggle.com/datasets/paramaggarwal/fashion-product-images-small
Uso:
    python training/preparar_fashion_product_images.py --csv styles.csv --imagenes images/ --salida datos/
"""

import argparse
import csv
import shutil
from pathlib import Path

# articleType del dataset -> slug de categoría de ClosetIA
MAPEO = {
    "Tshirts": "camiseta",
    "Tops": "top",
    "Shirts": "camisa",
    "Sweatshirts": "sudadera",
    "Sweaters": "saco",
    "Jackets": "chaqueta",
    "Blazers": "blazer",
    "Jeans": "jean",
    "Trousers": "pantalon",
    "Track Pants": "pantaloneta-deportiva",
    "Shorts": "short",
    "Skirts": "falda",
    "Dresses": "vestido",
    "Jumpsuit": "enterizo",
    "Casual Shoes": "tenis",
    "Sports Shoes": "tenis",
    "Formal Shoes": "zapato",
    "Sandals": "sandalia",
    "Flip Flops": "sandalia",
    "Socks": "medias",
    "Briefs": "ropa-interior",
    "Boxers": "ropa-interior",
    "Bra": "ropa-interior",
    "Caps": "gorra",
    "Belts": "cinturon",
    "Handbags": "bolso",
    "Backpacks": "bolso",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--imagenes", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--max-por-clase", type=int, default=1500)
    ap.add_argument(
        "--min-por-clase",
        type=int,
        default=60,
        help="Clases con menos imágenes se descartan (no hay datos suficientes)",
    )
    a = ap.parse_args()
    conteo: dict[str, int] = {}
    with open(a.csv, newline="", encoding="utf-8", errors="ignore") as f:
        for fila in csv.DictReader(f):
            clase = MAPEO.get(fila.get("articleType", ""))
            if not clase or conteo.get(clase, 0) >= a.max_por_clase:
                continue
            origen = Path(a.imagenes) / f"{fila['id']}.jpg"
            if not origen.exists():
                continue
            destino = Path(a.salida) / clase
            destino.mkdir(parents=True, exist_ok=True)
            shutil.copy(origen, destino / origen.name)
            conteo[clase] = conteo.get(clase, 0) + 1
    for k, v in sorted(conteo.items()):
        if v < a.min_por_clase:
            shutil.rmtree(Path(a.salida) / k)
            print(f"{k:25s} {v}  -> descartada (menos de {a.min_por_clase})")
        else:
            print(f"{k:25s} {v}")


if __name__ == "__main__":
    main()

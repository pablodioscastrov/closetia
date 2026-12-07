"""Datos semilla: categorías (con ángulos requeridos, RF-06) y usos predefinidos (RF-31).

Es idempotente: se puede ejecutar varias veces (`python -m app.seed`).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .core.database import SessionLocal
from .models import Categoria, EtiquetaUso

A_SUPERIOR = ["frente", "atras", "lateral_izq", "detalle"]
A_INFERIOR = ["frente", "atras", "detalle"]
A_CALZADO = ["lateral_ext", "lateral_int", "frente", "atras", "arriba", "suela"]
A_SIMPLE = ["frente", "detalle"]

# (slug padre, nombre padre, grupo, [(slug, nombre, ángulos, usos sugeridos)])
CATEGORIAS = [
    (
        "parte-superior",
        "Parte superior",
        "superior",
        [
            ("camiseta", "Camiseta", A_SUPERIOR, ["diario"]),
            ("camiseta-deportiva", "Camiseta deportiva", A_SUPERIOR, ["deportivo"]),
            ("camisa", "Camisa", A_SUPERIOR, ["trabajo", "salir"]),
            ("blusa", "Blusa", A_SUPERIOR, ["salir", "trabajo"]),
            ("top", "Top", A_SUPERIOR, ["salir", "deportivo"]),
        ],
    ),
    (
        "prendas-exteriores",
        "Prendas exteriores",
        "exterior",
        [
            ("sudadera", "Sudadera / buzo", A_SUPERIOR, ["diario", "frio"]),
            ("saco", "Saco", A_SUPERIOR, ["diario", "frio"]),
            ("chaqueta", "Chaqueta", A_SUPERIOR, ["frio", "salir"]),
            ("abrigo", "Abrigo", A_SUPERIOR, ["frio", "trabajo"]),
            ("blazer", "Blazer", A_SUPERIOR, ["trabajo", "salir"]),
        ],
    ),
    (
        "parte-inferior",
        "Parte inferior",
        "inferior",
        [
            ("jean", "Jean", A_INFERIOR, ["diario", "salir"]),
            ("pantalon", "Pantalón", A_INFERIOR, ["trabajo", "diario"]),
            ("pantaloneta-deportiva", "Pantaloneta / sudadera deportiva", A_INFERIOR, ["deportivo"]),
            ("short", "Short", A_INFERIOR, ["diario", "playa"]),
            ("falda", "Falda", A_INFERIOR, ["salir", "diario"]),
        ],
    ),
    (
        "prendas-completas",
        "Prendas completas",
        "completo",
        [
            ("vestido", "Vestido", A_SUPERIOR, ["salir"]),
            ("enterizo", "Enterizo", A_SUPERIOR, ["salir", "diario"]),
            ("vestido-bano", "Vestido de baño", A_SIMPLE, ["playa"]),
        ],
    ),
    (
        "calzado",
        "Calzado",
        "calzado",
        [
            ("tenis", "Tenis", A_CALZADO, ["deportivo", "diario"]),
            ("zapato", "Zapato", A_CALZADO, ["trabajo", "salir"]),
            ("sandalia", "Sandalia", A_CALZADO, ["playa", "diario"]),
            ("bota", "Bota", A_CALZADO, ["frio", "salir"]),
        ],
    ),
    (
        "ropa-interior-grupo",
        "Ropa interior",
        "interior",
        [
            ("ropa-interior", "Ropa interior", A_SIMPLE, ["diario"]),
            ("ropa-interior-deportiva", "Ropa interior deportiva", A_SIMPLE, ["deportivo"]),
            ("ropa-termica", "Ropa térmica", A_SIMPLE, ["frio"]),
        ],
    ),
    (
        "medias-grupo",
        "Medias",
        "medias",
        [
            ("medias", "Medias", A_SIMPLE, ["diario"]),
            ("medias-deportivas", "Medias deportivas", A_SIMPLE, ["deportivo"]),
        ],
    ),
    (
        "accesorios",
        "Accesorios",
        "accesorio",
        [
            ("gorra", "Gorra / sombrero", A_SIMPLE, ["diario", "deportivo"]),
            ("cinturon", "Cinturón", A_SIMPLE, ["trabajo", "diario"]),
            ("bolso", "Bolso / morral", A_SIMPLE, ["diario"]),
            ("accesorio", "Otro accesorio", A_SIMPLE, ["diario"]),
        ],
    ),
]

USOS = [
    ("diario", "Diario / casual"),
    ("deportivo", "Gimnasio / deportivo"),
    ("salir", "Salir / fiesta"),
    ("trabajo", "Trabajo / formal"),
    ("casa", "Casa / dormir"),
    ("playa", "Playa / piscina"),
    ("frio", "Clima frío o lluvia"),
]


def sembrar(db: Session) -> None:
    orden = 0
    for slug_p, nombre_p, grupo, hijos in CATEGORIAS:
        padre = db.scalar(select(Categoria).where(Categoria.slug == slug_p))
        if padre is None:
            padre = Categoria(slug=slug_p, nombre=nombre_p, grupo=grupo, angulos_requeridos=[], usos_sugeridos=[])
            db.add(padre)
            db.flush()
        for slug, nombre, angulos, usos in hijos:
            orden += 1
            cat = db.scalar(select(Categoria).where(Categoria.slug == slug))
            if cat is None:
                db.add(
                    Categoria(
                        slug=slug,
                        nombre=nombre,
                        grupo=grupo,
                        categoria_padre_id=padre.id,
                        angulos_requeridos=angulos,
                        usos_sugeridos=usos,
                        orden=orden,
                    )
                )
    for slug, nombre in USOS:
        existe = db.scalar(select(EtiquetaUso).where(EtiquetaUso.slug == slug, EtiquetaUso.usuario_id.is_(None)))
        if existe is None:
            db.add(EtiquetaUso(slug=slug, nombre=nombre, predefinida=True, usuario_id=None))
    db.commit()


if __name__ == "__main__":
    with SessionLocal() as s:
        sembrar(s)
    print("Datos semilla cargados.")

"""Compara los niveles del recomendador (sección 7.4) con un closet sintético.

Mide, para cada configuración, la armonía de color promedio, la proporción de
outfits que respetan la ocasión y la diversidad (prendas distintas propuestas).
Para la evaluación con usuarios reales use la tabla `retroalimentacion_recomendacion`
(porcentaje de "me gusta" por motor).

    python training/evaluar_recomendador.py
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.recomendador.compatibilidad import Contexto, Prenda, armonia_color  # noqa: E402
from app.recomendador.outfits import generar_outfits  # noqa: E402

COLORES = ["#141414", "#f5f5f5", "#808080", "#506e96", "#c81e28", "#28963c", "#dc28a0", "#f0d728", "#19234b", "#dcc8a5"]
USOS = {
    "superior": ["diario", "salir", "trabajo", "deportivo"],
    "inferior": ["diario", "trabajo", "deportivo"],
    "calzado": ["diario", "trabajo", "deportivo"],
    "exterior": ["diario", "frio"],
}


def closet(semilla: int) -> list[Prenda]:
    r = random.Random(semilla)
    prendas, i = [], 1
    for grupo, n in (("superior", 12), ("inferior", 6), ("calzado", 4), ("exterior", 3)):
        for _ in range(n):
            prendas.append(
                Prenda(
                    i, grupo, color_hex=r.choice(COLORES), usos=[r.choice(USOS[grupo])], veces_usada=r.randint(0, 20)
                )
            )
            i += 1
    return prendas


def aleatorio(prendas, ctx, r):
    por = {g: [p for p in prendas if p.grupo == g] for g in ("superior", "inferior", "calzado")}
    return [[r.choice(por[g]).id for g in por] for _ in range(3)]


def medir(nombre, generador):
    armonias, ocasion, distintas = [], [], set()
    for semilla in range(30):
        prendas = closet(semilla)
        por_id = {p.id: p for p in prendas}
        for oc in ("casual", "trabajo", "deporte"):
            ctx = Contexto(ocasion=oc)
            for ids in generador(prendas, ctx, random.Random(semilla)):
                ps = [por_id[i] for i in ids]
                armonias.append(sum(armonia_color(a, b)[0] for a, b in zip(ps, ps[1:])) / (len(ps) - 1))
                ocasion.append(all(ctx.usos_objetivo & set(p.usos) for p in ps))
                distintas.update(ids)
    print(
        f"{nombre:28s} armonía={sum(armonias) / len(armonias):.3f}  respeta_ocasión={sum(ocasion) / len(ocasion):.0%}"
    )


if __name__ == "__main__":
    medir("Línea base aleatoria", aleatorio)
    medir("Nivel 1-2 (reglas+contenido)", lambda p, c, r: [o.prendas for o in generar_outfits(p, c, 3)])

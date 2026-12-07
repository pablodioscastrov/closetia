"""Generación de outfits completos (RF-22 a RF-27, RF-36)."""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field, replace

from .compatibilidad import (
    Contexto,
    Prenda,
    armonia_color,
    compatibilidad_par,
    necesita_abrigo,
    puntaje_individual,
)

MAX_CANDIDATOS_POR_GRUPO = 8


@dataclass
class OutfitPropuesto:
    prendas: list[int]
    puntaje: float
    explicacion: list[str] = field(default_factory=list)


def _top(prendas: list[Prenda], ctx: Contexto, n: int) -> list[tuple[Prenda, float]]:
    puntuadas = [(p, s) for p in prendas if (s := puntaje_individual(p, ctx)) is not None]
    puntuadas.sort(key=lambda t: -t[1])
    return puntuadas[:n]


def _bases(por_grupo: dict[str, list[tuple[Prenda, float]]]):
    """Combinaciones base: superior+inferior o prenda completa."""
    for (sup, s1), (inf, s2) in itertools.product(por_grupo.get("superior", []), por_grupo.get("inferior", [])):
        yield [(sup, s1), (inf, s2)]
    for comp in por_grupo.get("completo", []):
        yield [comp]


def puntuar_outfit(
    items: list[tuple[Prenda, float]], ctx: Contexto, recientes: list[set[int]]
) -> tuple[float, list[str]]:
    prendas = [p for p, _ in items]
    individual = sum(s for _, s in items) / len(items)
    pares = list(itertools.combinations(prendas, 2))
    compat = sum(compatibilidad_par(a, b, ctx) for a, b in pares) / len(pares) if pares else 0.7
    puntaje = 0.45 * individual + 0.55 * compat
    razones: list[str] = []

    # Razón de color: el par principal (parte superior con inferior o la base con el calzado)
    if len(prendas) >= 2:
        _, razon = armonia_color(prendas[0], prendas[1])
        razones.append(f"Color: {razon}.")
    if ctx.ocasion or ctx.uso:
        razones.append(f"Ocasión: pensado para {ctx.uso or ctx.ocasion}.")
    if ctx.temperatura is not None:
        if necesita_abrigo(ctx) and any(p.grupo == "exterior" for p in prendas):
            razones.append(
                f"Clima: {ctx.temperatura:.0f} °C{' con lluvia' if ctx.lluvia else ''}, "
                "por eso incluye una prenda de abrigo."
            )
        else:
            razones.append(f"Clima: adecuado para {ctx.temperatura:.0f} °C.")
    poco_usadas = [p for p in prendas if p.veces_usada <= 2]
    if poco_usadas:
        razones.append(f"Le da uso a {len(poco_usadas)} prenda(s) que casi no te pones.")

    ids = {p.id for p in prendas}
    for r in recientes:
        if r and len(ids & r) / len(ids | r) >= 0.75:
            puntaje -= 0.3
            razones.append("Se parece a un outfit que usaste hace poco (penalizado).")
            break
    afinidad = [ctx.preferencias_pares.get(f"{min(a.id, b.id)}-{max(a.id, b.id)}", 0) for a, b in pares]
    if any(a > 0 for a in afinidad):
        razones.append("Incluye combinaciones que te gustaron antes.")
    return round(puntaje, 4), razones


def generar_outfits(
    prendas: list[Prenda],
    ctx: Contexto,
    cantidad: int = 3,
    prenda_base_id: int | None = None,
    recientes: list[set[int]] | None = None,
) -> list[OutfitPropuesto]:
    recientes = recientes or []
    por_grupo_todas: dict[str, list[Prenda]] = {}
    for p in prendas:
        por_grupo_todas.setdefault(p.grupo, []).append(p)

    por_grupo = {g: _top(lista, ctx, MAX_CANDIDATOS_POR_GRUPO) for g, lista in por_grupo_todas.items()}

    # Si para la ocasión no hay prendas de algún grupo indispensable, se completa
    # con prendas de otros usos y se avisa en la explicación.
    completados: list[str] = []
    if not ctx.permitir_mezclar and ctx.usos_objetivo:
        relajado = replace(ctx, permitir_mezclar=True)
        tiene_base = bool(por_grupo.get("completo")) or (
            bool(por_grupo.get("superior")) and bool(por_grupo.get("inferior"))
        )
        for g in ("superior", "inferior", "calzado"):
            if not por_grupo.get(g) and por_grupo_todas.get(g) and (g == "calzado" or not tiene_base):
                por_grupo[g] = _top(por_grupo_todas[g], relajado, 3)
                completados.append(g)

    base: Prenda | None = None
    if prenda_base_id is not None:
        base = next((p for p in prendas if p.id == prenda_base_id), None)
        if base is not None:
            s = puntaje_individual(base, ctx)
            por_grupo[base.grupo] = [(base, s if s is not None else 0.5)]
            if base.grupo == "completo":
                por_grupo["superior"], por_grupo["inferior"] = [], []
            elif base.grupo in ("superior", "inferior"):
                por_grupo["completo"] = []

    calzados = por_grupo.get("calzado", []) or [None]
    abrigos = por_grupo.get("exterior", [])
    opciones_abrigo = abrigos[:4] if necesita_abrigo(ctx) and abrigos else [None] + abrigos[:2]

    candidatos: list[OutfitPropuesto] = []
    for b in _bases(por_grupo):
        for calzado in calzados:
            for abrigo in opciones_abrigo:
                items = list(b)
                if calzado is not None:
                    items.append(calzado)
                if abrigo is not None:
                    items.append(abrigo)
                puntaje, razones = puntuar_outfit(items, ctx, recientes)
                if completados:
                    razones.append(
                        "No tienes prendas de tipo "
                        + ", ".join(completados)
                        + " para esta ocasión; se completó con otras de tu closet."
                    )
                candidatos.append(OutfitPropuesto([p.id for p, _ in items], puntaje, razones))

    candidatos.sort(key=lambda o: -o.puntaje)
    # Diversidad: no repetir la misma prenda principal en las propuestas.
    elegidos: list[OutfitPropuesto] = []
    usados: dict[int, int] = {}
    for o in candidatos:
        if len(elegidos) >= cantidad:
            break
        principal = o.prendas[0]
        if base is None and usados.get(principal, 0) >= 1 and len(candidatos) > cantidad * 2:
            continue
        if any(set(o.prendas) == set(e.prendas) for e in elegidos):
            continue
        elegidos.append(o)
        usados[principal] = usados.get(principal, 0) + 1
    return elegidos


def que_combina(prendas: list[Prenda], base_id: int, ctx: Contexto, n: int = 6) -> list[tuple[int, float, str]]:
    """RF-22: prendas que combinan con una prenda base, ordenadas."""
    base = next((p for p in prendas if p.id == base_id), None)
    if base is None:
        return []
    resultado = []
    for p in prendas:
        if p.id == base.id or p.grupo == base.grupo or p.grupo in ("interior", "medias"):
            continue
        if puntaje_individual(p, ctx) is None:
            continue
        _, razon = armonia_color(base, p)
        resultado.append((p.id, round(compatibilidad_par(base, p, ctx), 3), razon))
    resultado.sort(key=lambda t: -t[1])
    return resultado[:n]

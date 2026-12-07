"""Recomendación de maleta cápsula para viajes (RF-38 a RF-45).

Problema: para cada tipo de prenda elegir la cantidad pedida, maximizando el
número de outfits válidos y su compatibilidad.

- Versión 1 (voraz): se agregan una a una las prendas que más aumentan el
  objetivo, empezando por las fijas.
- Versión 2 (búsqueda local): se prueban intercambios prenda por prenda dentro
  de cada tipo mientras mejore el objetivo.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

from .compatibilidad import Contexto, Prenda, compatibilidad_par, necesita_abrigo, puntaje_individual

UMBRAL_OUTFIT = 0.55
GRUPOS_SIN_OUTFIT = {"interior", "medias", "accesorio"}


@dataclass
class ResultadoMaleta:
    seleccion: list[dict]
    outfits_posibles: int
    outfits: list[list[int]]
    huerfanas: list[int]
    versatilidad: float
    faltantes: dict[str, int]
    categorias_faltantes: list[str]
    alternativas: dict[int, list[int]] = field(default_factory=dict)
    metodo: str = "voraz+busqueda_local"
    objetivo: float = 0.0


def cantidades_sugeridas(dias: int, lavanderia: bool, frio: bool, deportivo: bool) -> dict[str, int]:
    """Cantidades iniciales por grupo según la duración (RF-38)."""
    dias = max(1, dias)
    tope = 4 if lavanderia else 99
    sugeridas = {
        "superior": min(max(2, math.ceil(dias * 0.8)), tope + 1),
        "inferior": min(max(1, math.ceil(dias / 3)), 3 if lavanderia else 5),
        "calzado": 1 if dias <= 3 else 2,
        "interior": min(dias + 1, tope + 2),
        "medias": min(dias + 1, tope + 2),
    }
    if frio:
        sugeridas["exterior"] = 1 if dias <= 4 else 2
    if deportivo:
        sugeridas["calzado"] += 1
    return sugeridas


def _clave_de(p: Prenda, cantidades: dict[str, int]) -> str | None:
    if p.categoria in cantidades:
        return p.categoria
    if p.grupo in cantidades:
        return p.grupo
    return None


def _valido(items: tuple[Prenda, ...], ctx: Contexto) -> float | None:
    pares = list(itertools.combinations(items, 2))
    puntajes = [compatibilidad_par(a, b, ctx) for a, b in pares]
    if any(s < UMBRAL_OUTFIT for s in puntajes):
        return None
    return sum(puntajes) / len(puntajes) if puntajes else 0.7


def enumerar_outfits(seleccion: list[Prenda], ctx: Contexto) -> list[tuple[tuple[int, ...], float]]:
    g: dict[str, list[Prenda]] = {}
    for p in seleccion:
        g.setdefault(p.grupo, []).append(p)
    calzados = g.get("calzado") or [None]
    exteriores = g.get("exterior", [])
    capas = exteriores if (necesita_abrigo(ctx) and exteriores) else [None]
    bases = [(s, i) for s in g.get("superior", []) for i in g.get("inferior", [])]
    bases += [(c,) for c in g.get("completo", [])]
    resultado = []
    for b in bases:
        for c in calzados:
            for e in capas:
                items = tuple(x for x in (*b, c, e) if x is not None)
                s = _valido(items, ctx)
                if s is not None:
                    resultado.append((tuple(p.id for p in items), s))
    return resultado


def _objetivo(seleccion: list[Prenda], ctx: Contexto) -> float:
    outfits = enumerar_outfits(seleccion, ctx)
    valor = sum(s for _, s in outfits)
    # Término suave para guiar al algoritmo cuando aún no hay outfits completos
    vestibles = [p for p in seleccion if p.grupo not in GRUPOS_SIN_OUTFIT]
    cruzados = [compatibilidad_par(a, b, ctx) for a, b in itertools.combinations(vestibles, 2) if a.grupo != b.grupo]
    valor += 0.1 * (sum(cruzados) / len(cruzados) if cruzados else 0)
    valor += 0.02 * sum(puntaje_individual(p, ctx) or 0 for p in seleccion)
    return valor


def recomendar_maleta(
    prendas: list[Prenda],
    cantidades: dict[str, int],
    ctx: Contexto,
    fijas: list[int] | None = None,
    busqueda_local: bool = True,
    max_iter: int = 3,
) -> ResultadoMaleta:
    fijas = set(fijas or [])
    elegibles: dict[str, list[Prenda]] = {}
    for p in prendas:
        clave = _clave_de(p, cantidades)
        if clave is None:
            continue
        if p.id not in fijas and puntaje_individual(p, ctx) is None:
            continue  # no cumple el uso (p. ej. ropa de gimnasio sin actividad deportiva)
        elegibles.setdefault(clave, []).append(p)
    # Limitar candidatos para que la búsqueda sea rápida
    for clave, lista in elegibles.items():
        lista.sort(key=lambda p: (p.id not in fijas, -(puntaje_individual(p, ctx) or 0)))
        elegibles[clave] = lista[:20]

    por_id = {p.id: p for p in prendas}
    seleccion: list[Prenda] = [por_id[i] for i in fijas if i in por_id]
    cuenta: dict[str, int] = {}
    for p in seleccion:
        c = _clave_de(p, cantidades)
        if c:
            cuenta[c] = cuenta.get(c, 0) + 1

    # ---- Versión 1: voraz ----
    while True:
        pendientes = [c for c, n in cantidades.items() if cuenta.get(c, 0) < n and elegibles.get(c)]
        mejor: tuple[float, Prenda, str] | None = None
        ids_sel = {p.id for p in seleccion}
        for c in pendientes:
            for cand in elegibles[c]:
                if cand.id in ids_sel:
                    continue
                valor = _objetivo(seleccion + [cand], ctx)
                if mejor is None or valor > mejor[0]:
                    mejor = (valor, cand, c)
        if mejor is None:
            break
        seleccion.append(mejor[1])
        cuenta[mejor[2]] = cuenta.get(mejor[2], 0) + 1

    # ---- Versión 2: búsqueda local por intercambios ----
    actual = _objetivo(seleccion, ctx)
    if busqueda_local:
        for _ in range(max_iter):
            mejoro = False
            for idx, p in enumerate(list(seleccion)):
                if p.id in fijas:
                    continue
                clave = _clave_de(p, cantidades)
                ids_sel = {q.id for q in seleccion}
                for cand in elegibles.get(clave, []):
                    if cand.id in ids_sel:
                        continue
                    prueba = seleccion[:idx] + [cand] + seleccion[idx + 1 :]
                    valor = _objetivo(prueba, ctx)
                    if valor > actual + 1e-9:
                        seleccion, actual, mejoro = prueba, valor, True
                        break
            if not mejoro:
                break

    return evaluar_seleccion(seleccion, cantidades, ctx, fijas, elegibles, actual)


def evaluar_seleccion(
    seleccion: list[Prenda],
    cantidades: dict[str, int] | None,
    ctx: Contexto,
    fijas: set[int] | None = None,
    elegibles: dict[str, list[Prenda]] | None = None,
    objetivo: float | None = None,
) -> ResultadoMaleta:
    """Usado también en modo manual (RF-41): outfits posibles, huérfanas y faltantes."""
    cantidades = cantidades or {}
    fijas = fijas or set()
    outfits = enumerar_outfits(seleccion, ctx)
    participacion: dict[int, int] = {p.id: 0 for p in seleccion if p.grupo not in GRUPOS_SIN_OUTFIT}
    for ids, _ in outfits:
        for i in ids:
            participacion[i] = participacion.get(i, 0) + 1
    huerfanas = [i for i, n in participacion.items() if n == 0]
    versatilidad = round(sum(participacion.values()) / len(participacion), 2) if participacion else 0.0

    cuenta: dict[str, int] = {}
    for p in seleccion:
        c = _clave_de(p, cantidades)
        if c:
            cuenta[c] = cuenta.get(c, 0) + 1
    faltantes = {c: n - cuenta.get(c, 0) for c, n in cantidades.items() if cuenta.get(c, 0) < n}

    grupos = {p.grupo for p in seleccion}
    categorias_faltantes = []
    if not ({"superior", "inferior"} <= grupos or "completo" in grupos):
        if "superior" not in grupos and "completo" not in grupos:
            categorias_faltantes.append("superior")
        if "inferior" not in grupos and "completo" not in grupos:
            categorias_faltantes.append("inferior")
    if "calzado" not in grupos:
        categorias_faltantes.append("calzado")
    if necesita_abrigo(ctx) and "exterior" not in grupos:
        categorias_faltantes.append("exterior")

    # Alternativas sugeridas para cada prenda no fija (RF-42)
    alternativas: dict[int, list[int]] = {}
    if elegibles:
        base = objetivo if objetivo is not None else _objetivo(seleccion, ctx)
        ids_sel = {p.id for p in seleccion}
        for idx, p in enumerate(seleccion):
            if p.id in fijas:
                continue
            clave = _clave_de(p, cantidades)
            opciones = []
            for cand in elegibles.get(clave, [])[:10]:
                if cand.id in ids_sel:
                    continue
                prueba = seleccion[:idx] + [cand] + seleccion[idx + 1 :]
                opciones.append((base - _objetivo(prueba, ctx), cand.id))
            opciones.sort()
            alternativas[p.id] = [i for _, i in opciones[:3]]

    outfits.sort(key=lambda t: -t[1])
    return ResultadoMaleta(
        seleccion=[{"id": p.id, "origen": "usuario" if p.id in fijas else "ia"} for p in seleccion],
        outfits_posibles=len(outfits),
        outfits=[list(ids) for ids, _ in outfits[:50]],
        huerfanas=huerfanas,
        versatilidad=versatilidad,
        faltantes=faltantes,
        categorias_faltantes=categorias_faltantes,
        alternativas=alternativas,
        objetivo=round(objetivo if objetivo is not None else _objetivo(seleccion, ctx), 4),
    )

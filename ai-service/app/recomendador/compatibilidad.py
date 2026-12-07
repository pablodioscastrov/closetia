"""Funciones de puntaje compartidas por el recomendador de outfits y el de maletas.

Nivel 1: reglas de teoría del color, ocasión, clima y temporada.
Nivel 2: similitud de contenido con embeddings (si llegan).
Nivel 3: afinidad aprendida de la retroalimentación del usuario (pares de prendas).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..vision.color import NEUTROS, hex_a_rgb, nombre_color, tono_saturacion

# Ocasión (lo que pide la app) -> usos de prenda aceptados (slugs de etiquetas_uso)
OCASION_A_USOS: dict[str, set[str]] = {
    "casual": {"diario"},
    "diario": {"diario"},
    "trabajo": {"trabajo", "diario"},
    "deporte": {"deportivo"},
    "deportivo": {"deportivo"},
    "fiesta": {"salir"},
    "salir": {"salir", "diario"},
    "formal": {"trabajo", "salir"},
    "casa": {"casa", "diario"},
    "playa": {"playa", "diario"},
}

OCASION_PRINCIPAL = {
    "casual": "diario",
    "diario": "diario",
    "trabajo": "trabajo",
    "deporte": "deportivo",
    "deportivo": "deportivo",
    "fiesta": "salir",
    "salir": "salir",
    "formal": "trabajo",
    "casa": "casa",
    "playa": "playa",
}

GRUPOS_OUTFIT = ("superior", "inferior", "completo", "calzado", "exterior", "accesorio")


@dataclass
class Prenda:
    id: int
    grupo: str
    categoria: str = ""
    color_hex: str | None = None
    color_nombre: str | None = None
    temporada: str | None = None  # "todo", "calido", "frio"
    usos: list[str] = field(default_factory=list)
    veces_usada: int = 0
    dias_desde_ultimo_uso: int | None = None
    favorita: bool = False
    embedding: list[float] | None = None

    @property
    def nombre_color(self) -> str:
        if self.color_nombre:
            return self.color_nombre
        if self.color_hex:
            return nombre_color(hex_a_rgb(self.color_hex))
        return "gris"


@dataclass
class Contexto:
    ocasion: str | None = None
    uso: str | None = None
    temperatura: float | None = None
    lluvia: bool = False
    permitir_mezclar: bool = False
    preferencias_pares: dict[str, float] = field(default_factory=dict)
    usos_permitidos: list[str] = field(default_factory=list)  # p. ej. para viajes

    @property
    def usos_objetivo(self) -> set[str]:
        if self.usos_permitidos:
            return set(self.usos_permitidos)
        if self.uso:
            return {self.uso}
        if self.ocasion:
            return OCASION_A_USOS.get(self.ocasion, {self.ocasion})
        return set()


def clave_par(a: int, b: int) -> str:
    return f"{min(a, b)}-{max(a, b)}"


def armonia_color(p1: Prenda, p2: Prenda) -> tuple[float, str]:
    """Puntaje 0-1 de armonía cromática entre dos prendas y la razón."""
    n1, n2 = p1.nombre_color, p2.nombre_color
    neutro1, neutro2 = n1 in NEUTROS, n2 in NEUTROS
    if neutro1 and neutro2:
        if {n1, n2} == {"negro", "blanco"}:
            return 0.95, "contraste clásico blanco y negro"
        return 0.85, "dos neutros que combinan sin riesgo"
    if neutro1 or neutro2:
        color = n2 if neutro1 else n1
        return 0.9, f"el {color} resalta sobre una base neutra"
    if not (p1.color_hex and p2.color_hex):
        return 0.6, "colores sin información detallada"
    h1, s1, l1 = tono_saturacion(p1.color_hex)
    h2, s2, l2 = tono_saturacion(p2.color_hex)
    d = abs(h1 - h2) % 360
    d = min(d, 360 - d)
    if d < 25:
        puntaje, razon = (0.8, "colores análogos") if abs(l1 - l2) > 0.15 else (0.7, "tonos parecidos (monocromático)")
    elif 150 <= d <= 210:
        puntaje, razon = 0.75, "colores complementarios"
    elif 100 <= d < 150:
        puntaje, razon = 0.6, "combinación triádica"
    elif d < 50:
        puntaje, razon = 0.65, "colores cercanos en la rueda cromática"
    else:
        puntaje, razon = 0.35, "colores que chocan"
    if s1 > 0.7 and s2 > 0.7 and d >= 25:
        puntaje -= 0.1
        razon += " (ambos muy saturados)"
    return max(0.0, puntaje), razon


def similitud_coseno(a: list[float] | None, b: list[float] | None) -> float | None:
    if not a or not b or len(a) != len(b):
        return None
    num = sum(x * y for x, y in zip(a, b))
    den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return num / den if den else None


def compatibilidad_par(p1: Prenda, p2: Prenda, ctx: Contexto | None = None) -> float:
    """Compatibilidad 0-1 entre dos prendas (niveles 1, 2 y 3)."""
    color, _ = armonia_color(p1, p2)
    usos1, usos2 = set(p1.usos), set(p2.usos)
    objetivo = ctx.usos_objetivo if ctx else set()
    if objetivo:
        # Con una ocasión definida, basta con que ambas prendas sirvan para ella.
        uso = 1.0 if (not usos1 or usos1 & objetivo) and (not usos2 or usos2 & objetivo) else 0.3
    else:
        uso = 1.0 if (not usos1 or not usos2 or usos1 & usos2) else 0.3
    puntaje = 0.7 * color + 0.3 * uso
    sim = similitud_coseno(p1.embedding, p2.embedding)
    if sim is not None:
        # Prendas con estilo visual parecido suelen funcionar juntas, pero no idénticas.
        puntaje += 0.05 * (1 - abs(sim - 0.6))
    if ctx and ctx.preferencias_pares:
        puntaje += 0.15 * ctx.preferencias_pares.get(clave_par(p1.id, p2.id), 0.0)
    return max(0.0, min(1.0, puntaje))


def ajuste_clima(p: Prenda, ctx: Contexto) -> float:
    """Devuelve un ajuste entre -1 y 0.2 según clima y temporada."""
    if ctx.temperatura is None and not ctx.lluvia:
        return 0.0
    t = ctx.temperatura if ctx.temperatura is not None else 20
    ajuste = 0.0
    if t >= 24:
        if p.temporada == "frio" or "frio" in p.usos:
            ajuste -= 0.6
        if p.categoria in ("short", "sandalia", "camiseta", "falda", "vestido"):
            ajuste += 0.15
    elif t <= 15:
        if p.temporada == "calido" or p.categoria in ("short", "sandalia"):
            ajuste -= 0.7
        if "frio" in p.usos or p.temporada == "frio":
            ajuste += 0.2
    if ctx.lluvia and p.categoria == "sandalia":
        ajuste -= 0.5
    return ajuste


def puntaje_individual(p: Prenda, ctx: Contexto) -> float | None:
    """Puntaje de una prenda para el contexto. None si debe excluirse."""
    objetivo = ctx.usos_objetivo
    if objetivo and p.usos and not (objetivo & set(p.usos)):
        if not ctx.permitir_mezclar:
            return None
        base = 0.3
    else:
        base = 1.0
    novedad = 1 / (1 + 0.08 * p.veces_usada)
    if p.dias_desde_ultimo_uso is not None:
        novedad += min(p.dias_desde_ultimo_uso, 60) / 120
    else:
        novedad += 0.4  # nunca usada: se prioriza
    # Bonificación si la prenda tiene el uso principal de la ocasión (p. ej. "trabajo")
    principal = ctx.uso or OCASION_PRINCIPAL.get(ctx.ocasion or "")
    afinidad = 0.25 if principal and principal in p.usos else 0.0
    return base * 0.6 + novedad * 0.3 + afinidad + (0.05 if p.favorita else 0) + ajuste_clima(p, ctx)


def necesita_abrigo(ctx: Contexto) -> bool:
    return ctx.lluvia or (ctx.temperatura is not None and ctx.temperatura < 17)

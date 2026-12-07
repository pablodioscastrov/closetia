"""Consultas reutilizables entre routers."""

from __future__ import annotations

from datetime import date

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Outfit, Prenda, Recomendacion, RetroalimentacionRecomendacion, Uso, UsoPrenda, Usuario
from ..schemas import PrendaOut


def uso_por_prenda(db: Session, usuario_id: int, ids: list[int] | None = None) -> dict[int, tuple[int, date | None]]:
    """prenda_id -> (veces usada, fecha de último uso)."""
    q = (
        select(UsoPrenda.prenda_id, func.count(), func.max(Uso.fecha))
        .join(Uso, Uso.id == UsoPrenda.uso_id)
        .where(Uso.usuario_id == usuario_id)
        .group_by(UsoPrenda.prenda_id)
    )
    if ids is not None:
        q = q.where(UsoPrenda.prenda_id.in_(ids))
    return {pid: (n, ultimo) for pid, n, ultimo in db.execute(q)}


def angulos_faltantes(p: Prenda) -> list[str]:
    tomados = {i.angulo for i in p.imagenes}
    return [a for a in (p.categoria.angulos_requeridos or []) if a not in tomados]


def prenda_out(p: Prenda, usos: dict[int, tuple[int, date | None]]) -> PrendaOut:
    out = PrendaOut.model_validate(p)
    n, ultimo = usos.get(p.id, (0, None))
    out.veces_usada, out.ultimo_uso = n, ultimo
    out.angulos_faltantes = angulos_faltantes(p)
    return out


def prenda_propia(db: Session, usuario: Usuario, prenda_id: int) -> Prenda:
    p = db.get(Prenda, prenda_id)
    if p is None or p.usuario_id != usuario.id:
        raise HTTPException(404, "Prenda no encontrada")
    return p


def outfit_propio(db: Session, usuario: Usuario, outfit_id: int) -> Outfit:
    o = db.get(Outfit, outfit_id)
    if o is None or o.usuario_id != usuario.id:
        raise HTTPException(404, "Outfit no encontrado")
    return o


def validar_prendas_propias(db: Session, usuario: Usuario, ids: list[int]) -> list[Prenda]:
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    prendas = db.scalars(select(Prenda).where(Prenda.id.in_(ids), Prenda.usuario_id == usuario.id)).all()
    if len(prendas) != len(ids):
        raise HTTPException(400, "Alguna prenda no existe o no le pertenece")
    return list(prendas)


def prenda_para_ia(p: Prenda, usos: dict[int, tuple[int, date | None]], hoy: date | None = None) -> dict:
    hoy = hoy or date.today()
    n, ultimo = usos.get(p.id, (0, None))
    return {
        "id": p.id,
        "grupo": p.categoria.grupo,
        "categoria": p.categoria.slug,
        "color_hex": p.color_hex,
        "color_nombre": p.color_principal,
        "temporada": p.temporada,
        "usos": [e.slug for e in p.etiquetas_uso],
        "veces_usada": n,
        "dias_desde_ultimo_uso": (hoy - ultimo).days if ultimo else None,
        "favorita": p.favorita,
        "embedding": p.embedding.vector if p.embedding else None,
    }


def preferencias_pares(db: Session, usuario_id: int) -> dict[str, float]:
    """Nivel 3: afinidad aprendida por pares de prendas a partir de me gusta / no me gusta
    y de los outfits realmente usados. Valores entre -1 y 1."""
    acumulado: dict[str, float] = {}

    def sumar(ids: list[int], peso: float):
        ids = sorted(set(ids))
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                k = f"{ids[i]}-{ids[j]}"
                acumulado[k] = acumulado.get(k, 0.0) + peso

    filas = db.execute(
        select(Recomendacion.prendas_ids, RetroalimentacionRecomendacion.valoracion)
        .join(RetroalimentacionRecomendacion, RetroalimentacionRecomendacion.recomendacion_id == Recomendacion.id)
        .where(Recomendacion.usuario_id == usuario_id)
    )
    for ids, valor in filas:
        sumar(ids, 0.5 * valor)
    usos = db.scalars(select(Uso).where(Uso.usuario_id == usuario_id).order_by(Uso.fecha.desc()).limit(200))
    for u in usos:
        sumar([up.prenda_id for up in u.prendas], 0.15)
    return {k: max(-1.0, min(1.0, v)) for k, v in acumulado.items()}


def combinaciones_recientes(db: Session, usuario_id: int, dias: int = 14) -> list[list[int]]:
    desde = date.fromordinal(date.today().toordinal() - dias)
    usos = db.scalars(select(Uso).where(Uso.usuario_id == usuario_id, Uso.fecha >= desde))
    return [[up.prenda_id for up in u.prendas] for u in usos]

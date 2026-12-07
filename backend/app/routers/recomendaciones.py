"""Módulo E: recomendaciones con IA."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.deps import usuario_actual
from ..models import EtiquetaUso, Outfit, OutfitPrenda, Prenda, Recomendacion, RetroalimentacionRecomendacion, Usuario
from ..schemas import FeedbackIn, GuardarRecomendacionIn, OutfitOut, RecomendacionOut, RecomendarIn, RecomendarOut
from ..services import clima, ia_cliente
from ..services.consultas import (
    combinaciones_recientes,
    preferencias_pares,
    prenda_para_ia,
    prenda_propia,
    uso_por_prenda,
)

router = APIRouter(prefix="/recomendaciones", tags=["Recomendaciones"])


def prendas_disponibles(db: Session, usuario: Usuario) -> list[Prenda]:
    """Excluye prendas en lavandería o archivadas (RF-13)."""
    return list(db.scalars(select(Prenda).where(Prenda.usuario_id == usuario.id, Prenda.estado == "activa")))


@router.post("/outfits", response_model=RecomendarOut)
def recomendar(datos: RecomendarIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-23 a RF-26 y RF-36."""
    prendas = prendas_disponibles(db, usuario)
    if datos.prenda_base_id:
        base = prenda_propia(db, usuario, datos.prenda_base_id)
        if base not in prendas:
            prendas.append(base)
    if not prendas:
        raise HTTPException(400, "Aún no tienes prendas disponibles en tu closet")

    info_clima = {"temperatura": datos.temperatura, "lluvia": False, "ciudad": datos.ciudad or usuario.ciudad}
    if datos.temperatura is None and datos.usar_clima:
        info_clima = clima.clima_actual(datos.ciudad or usuario.ciudad)

    uso_slug = None
    if datos.uso_id:
        e = db.get(EtiquetaUso, datos.uso_id)
        if e is None or (e.usuario_id not in (None, usuario.id)):
            raise HTTPException(400, "Uso inválido")
        uso_slug = e.slug

    usos = uso_por_prenda(db, usuario.id)
    contexto = {
        "ocasion": datos.ocasion,
        "uso": uso_slug,
        "temperatura": info_clima.get("temperatura"),
        "lluvia": bool(info_clima.get("lluvia")),
        "permitir_mezclar": datos.permitir_mezclar,
        "preferencias_pares": preferencias_pares(db, usuario.id),
    }
    payload = {
        "prendas": [prenda_para_ia(p, usos) for p in prendas],
        "contexto": contexto,
        "cantidad": datos.cantidad,
        "prenda_base_id": datos.prenda_base_id,
        "recientes": combinaciones_recientes(db, usuario.id),
    }
    respuesta = ia_cliente.recomendar_outfits(payload)

    resultado = []
    for o in respuesta.get("outfits", []):
        r = Recomendacion(
            usuario_id=usuario.id,
            prendas_ids=o["prendas"],
            ocasion=datos.ocasion or uso_slug,
            contexto={k: v for k, v in contexto.items() if k != "preferencias_pares"},
            explicacion=o.get("explicacion", []),
            puntaje=o.get("puntaje", 0),
            motor=respuesta.get("motor", "ia"),
        )
        db.add(r)
        db.flush()
        resultado.append(
            RecomendacionOut(
                id=r.id, prendas_ids=r.prendas_ids, puntaje=r.puntaje, explicacion=r.explicacion, motor=r.motor
            )
        )
    db.commit()
    return RecomendarOut(clima=info_clima, recomendaciones=resultado)


@router.get("/combina/{prenda_id}")
def que_combina(
    prenda_id: int,
    ocasion: str | None = None,
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(get_db),
):
    """RF-22: dada una prenda base, qué combinar con ella."""
    base = prenda_propia(db, usuario, prenda_id)
    prendas = prendas_disponibles(db, usuario)
    if base not in prendas:
        prendas.append(base)
    usos = uso_por_prenda(db, usuario.id)
    payload = {
        "prendas": [prenda_para_ia(p, usos) for p in prendas],
        "prenda_base_id": base.id,
        "contexto": {
            "ocasion": ocasion,
            "permitir_mezclar": ocasion is None,
            "preferencias_pares": preferencias_pares(db, usuario.id),
        },
        "cantidad": 8,
    }
    return ia_cliente.que_combina(payload)


def _recomendacion_propia(db: Session, usuario: Usuario, rec_id: int) -> Recomendacion:
    r = db.get(Recomendacion, rec_id)
    if r is None or r.usuario_id != usuario.id:
        raise HTTPException(404, "Recomendación no encontrada")
    return r


@router.post("/{rec_id}/feedback", status_code=201)
def feedback(rec_id: int, datos: FeedbackIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-27: me gusta / no me gusta para mejorar futuras recomendaciones (nivel 3)."""
    _recomendacion_propia(db, usuario, rec_id)
    db.add(
        RetroalimentacionRecomendacion(
            usuario_id=usuario.id, recomendacion_id=rec_id, valoracion=datos.valoracion, motivo=datos.motivo
        )
    )
    db.commit()
    return {"ok": True}


@router.post("/{rec_id}/guardar", response_model=OutfitOut, status_code=201)
def guardar(
    rec_id: int,
    datos: GuardarRecomendacionIn,
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(get_db),
):
    r = _recomendacion_propia(db, usuario, rec_id)
    existentes = {p.id for p in db.scalars(select(Prenda).where(Prenda.id.in_(r.prendas_ids)))}
    o = Outfit(
        usuario_id=usuario.id,
        nombre=datos.nombre,
        ocasion=r.ocasion,
        origen="ia",
        etiquetas=["ia"],
        items=[OutfitPrenda(prenda_id=i, posicion=n) for n, i in enumerate(r.prendas_ids) if i in existentes],
    )
    db.add(o)
    db.commit()
    db.refresh(o)
    return o

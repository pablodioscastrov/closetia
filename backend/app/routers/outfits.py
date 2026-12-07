"""Módulos C (historial de uso) y D (outfits)."""

from __future__ import annotations

from collections import Counter
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.deps import usuario_actual
from ..models import Outfit, OutfitPrenda, Planificacion, Prenda, Uso, UsoPrenda, Usuario
from ..schemas import OutfitIn, OutfitOut, OutfitPatch, PlanificacionIn, PlanificacionOut, UsarIn, UsoIn, UsoOut
from ..services.consultas import outfit_propio, uso_por_prenda, validar_prendas_propias

router = APIRouter(tags=["Outfits e historial"])


def _items(db: Session, usuario: Usuario, items) -> list[OutfitPrenda]:
    validar_prendas_propias(db, usuario, [i.prenda_id for i in items])
    vistos, resultado = set(), []
    for pos, i in enumerate(items):
        if i.prenda_id in vistos:
            continue
        vistos.add(i.prenda_id)
        resultado.append(OutfitPrenda(prenda_id=i.prenda_id, posicion=pos, x=i.x, y=i.y, escala=i.escala))
    return resultado


def registrar_uso(
    db: Session,
    usuario: Usuario,
    fecha: date,
    prendas_ids: list[int],
    outfit_id: int | None = None,
    viaje_id: int | None = None,
) -> Uso:
    uso = Uso(
        usuario_id=usuario.id,
        fecha=fecha,
        outfit_id=outfit_id,
        viaje_id=viaje_id,
        prendas=[UsoPrenda(prenda_id=i) for i in dict.fromkeys(prendas_ids)],
    )
    db.add(uso)
    return uso


def _uso_out(u: Uso) -> UsoOut:
    return UsoOut(
        id=u.id, fecha=u.fecha, outfit_id=u.outfit_id, viaje_id=u.viaje_id, prendas_ids=[x.prenda_id for x in u.prendas]
    )


# ---------- Outfits ----------
@router.get("/outfits", response_model=list[OutfitOut])
def listar_outfits(
    ocasion: str | None = None, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    q = select(Outfit).where(Outfit.usuario_id == usuario.id).order_by(Outfit.creado_en.desc())
    if ocasion:
        q = q.where(Outfit.ocasion == ocasion)
    return db.scalars(q).all()


@router.post("/outfits", response_model=OutfitOut, status_code=201)
def crear_outfit(datos: OutfitIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    o = Outfit(
        usuario_id=usuario.id,
        nombre=datos.nombre,
        ocasion=datos.ocasion,
        etiquetas=datos.etiquetas,
        origen=datos.origen,
        items=_items(db, usuario, datos.items),
    )
    db.add(o)
    db.commit()
    db.refresh(o)
    return o


@router.get("/outfits/{outfit_id}", response_model=OutfitOut)
def ver_outfit(outfit_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    return outfit_propio(db, usuario, outfit_id)


@router.patch("/outfits/{outfit_id}", response_model=OutfitOut)
def editar_outfit(
    outfit_id: int, datos: OutfitPatch, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    o = outfit_propio(db, usuario, outfit_id)
    cambios = datos.model_dump(exclude_unset=True, exclude={"items"})
    for k, v in cambios.items():
        setattr(o, k, v)
    if datos.items is not None:
        if not datos.items:
            raise HTTPException(422, "El outfit debe tener al menos una prenda")
        o.items.clear()
        db.flush()
        o.items.extend(_items(db, usuario, datos.items))
    db.commit()
    db.refresh(o)
    return o


@router.delete("/outfits/{outfit_id}", status_code=204)
def borrar_outfit(outfit_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    db.delete(outfit_propio(db, usuario, outfit_id))
    db.commit()


@router.post("/outfits/{outfit_id}/usar", response_model=UsoOut, status_code=201)
def usar_outfit(
    outfit_id: int,
    datos: UsarIn | None = None,
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(get_db),
):
    """RF-20: marca el outfit como usado y registra el uso de todas sus prendas."""
    o = outfit_propio(db, usuario, outfit_id)
    uso = registrar_uso(
        db,
        usuario,
        (datos.fecha if datos and datos.fecha else date.today()),
        [i.prenda_id for i in o.items],
        outfit_id=o.id,
    )
    db.commit()
    db.refresh(uso)
    return _uso_out(uso)


# ---------- Historial de uso ----------
@router.get("/usos", response_model=list[UsoOut])
def listar_usos(
    desde: date | None = None,
    hasta: date | None = None,
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(get_db),
):
    q = select(Uso).where(Uso.usuario_id == usuario.id).order_by(Uso.fecha.desc(), Uso.id.desc())
    if desde:
        q = q.where(Uso.fecha >= desde)
    if hasta:
        q = q.where(Uso.fecha <= hasta)
    return [_uso_out(u) for u in db.scalars(q)]


@router.post("/usos", response_model=UsoOut, status_code=201)
def crear_uso(datos: UsoIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-14: registrar qué prendas se usaron en un día."""
    ids = list(datos.prendas_ids)
    if datos.outfit_id:
        ids += [i.prenda_id for i in outfit_propio(db, usuario, datos.outfit_id).items]
    validar_prendas_propias(db, usuario, ids)
    uso = registrar_uso(db, usuario, datos.fecha, ids, datos.outfit_id)
    db.commit()
    db.refresh(uso)
    return _uso_out(uso)


@router.delete("/usos/{uso_id}", status_code=204)
def borrar_uso(uso_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    u = db.get(Uso, uso_id)
    if u is None or u.usuario_id != usuario.id:
        raise HTTPException(404, "Registro no encontrado")
    db.delete(u)
    db.commit()


# ---------- Planificación ----------
@router.get("/planificaciones", response_model=list[PlanificacionOut])
def listar_planes(
    desde: date | None = None,
    hasta: date | None = None,
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(get_db),
):
    q = select(Planificacion).where(Planificacion.usuario_id == usuario.id).order_by(Planificacion.fecha)
    if desde:
        q = q.where(Planificacion.fecha >= desde)
    if hasta:
        q = q.where(Planificacion.fecha <= hasta)
    return db.scalars(q).all()


@router.post("/planificaciones", response_model=PlanificacionOut, status_code=201)
def planificar(datos: PlanificacionIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-21: planificar outfits para días futuros."""
    outfit_propio(db, usuario, datos.outfit_id)
    p = Planificacion(usuario_id=usuario.id, **datos.model_dump())
    db.add(p)
    db.commit()
    return p


@router.delete("/planificaciones/{plan_id}", status_code=204)
def borrar_plan(plan_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    p = db.get(Planificacion, plan_id)
    if p is None or p.usuario_id != usuario.id:
        raise HTTPException(404, "Planificación no encontrada")
    db.delete(p)
    db.commit()


# ---------- Estadísticas ----------
@router.get("/estadisticas/closet")
def estadisticas(usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-17: más y menos usadas, costo por uso, distribución por categoría y color."""
    prendas = db.scalars(select(Prenda).where(Prenda.usuario_id == usuario.id, Prenda.estado != "archivada")).all()
    usos = uso_por_prenda(db, usuario.id)
    hoy = date.today()

    def fila(p: Prenda) -> dict:
        n, ultimo = usos.get(p.id, (0, None))
        precio = float(p.precio) if p.precio is not None else None
        return {
            "id": p.id,
            "nombre": p.nombre,
            "categoria": p.categoria.nombre,
            "veces_usada": n,
            "ultimo_uso": ultimo,
            "dias_sin_usar": (hoy - ultimo).days if ultimo else None,
            "costo_por_uso": round(precio / n, 2) if precio is not None and n else None,
        }

    filas = [fila(p) for p in prendas]
    por_uso = sorted(filas, key=lambda f: (-f["veces_usada"], f["nombre"]))
    olvidadas = [f for f in filas if f["veces_usada"] == 0 or (f["dias_sin_usar"] or 0) >= 90]
    total_usos = db.scalar(select(Uso.id).where(Uso.usuario_id == usuario.id).limit(1)) is not None
    return {
        "total_prendas": len(prendas),
        "en_lavanderia": sum(1 for p in prendas if p.estado == "lavanderia"),
        "favoritas": sum(1 for p in prendas if p.favorita),
        "valor_total": round(sum(float(p.precio) for p in prendas if p.precio is not None), 2),
        "mas_usadas": por_uso[:5],
        "menos_usadas": list(reversed(por_uso[-5:])) if por_uso else [],
        "olvidadas": olvidadas[:20],
        "costo_por_uso": sorted([f for f in filas if f["costo_por_uso"] is not None], key=lambda f: f["costo_por_uso"]),
        "por_categoria": dict(Counter(p.categoria.nombre for p in prendas).most_common()),
        "por_grupo": dict(Counter(p.categoria.grupo for p in prendas).most_common()),
        "por_color": dict(Counter(p.color_principal or "sin color" for p in prendas).most_common()),
        "tiene_historial": total_usos,
    }

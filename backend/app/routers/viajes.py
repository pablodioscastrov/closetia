"""Módulo H: viajes y maleta cápsula (RF-37 a RF-47)."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.deps import usuario_actual
from ..models import Prenda, Usuario, Viaje, ViajeCantidad, ViajeOutfit, ViajePrenda
from ..schemas import (
    CantidadIn,
    EmpaqueIn,
    FinalizarIn,
    ViajeIn,
    ViajeOut,
    ViajeOutfitsIn,
    ViajePatch,
    ViajePrendasIn,
)
from ..services import clima, ia_cliente
from ..services.consultas import (
    outfit_propio,
    preferencias_pares,
    prenda_para_ia,
    uso_por_prenda,
    validar_prendas_propias,
)
from ..services.exportar import pdf_viaje
from ..services.storage import get_almacen
from .outfits import registrar_uso
from .recomendaciones import prendas_disponibles

router = APIRouter(prefix="/viajes", tags=["Viajes"])

TEMP_POR_TIPO = {"playa": 29, "frio": 8, "montana": 12, "ciudad": 20, "negocios": 20, "deportivo": 20}
PALABRAS_DEPORTE = (
    "deporte",
    "gimnasio",
    "gym",
    "correr",
    "trotar",
    "senderismo",
    "caminata",
    "bici",
    "ciclismo",
    "futbol",
    "fútbol",
    "natación",
    "nadar",
    "yoga",
    "escalar",
    "surf",
)


def dias_viaje(v: Viaje) -> int:
    return (v.fecha_fin - v.fecha_inicio).days + 1


def hay_deporte(v: Viaje) -> bool:
    return v.tipo == "deportivo" or any(any(p in a.lower() for p in PALABRAS_DEPORTE) for a in v.actividades or [])


def contexto_viaje(db: Session, usuario: Usuario, v: Viaje) -> dict:
    c = v.clima_resumen or {}
    temperatura = c.get("temp_promedio") if c.get("disponible") else TEMP_POR_TIPO.get(v.tipo, 20)
    permitidos = {"diario", "salir"}
    if v.tipo == "negocios" or any("reuni" in a.lower() or "trabajo" in a.lower() for a in v.actividades or []):
        permitidos.add("trabajo")
    if v.tipo == "playa":
        permitidos.add("playa")
    if v.tipo in ("frio", "montana") or (temperatura is not None and temperatura < 17):
        permitidos.add("frio")
    if hay_deporte(v):
        permitidos.add("deportivo")
    return {
        "temperatura": temperatura,
        "lluvia": (c.get("prob_lluvia_max") or 0) >= 60,
        "usos_permitidos": sorted(permitidos),
        "preferencias_pares": preferencias_pares(db, usuario.id),
    }


def cantidades_sugeridas(v: Viaje) -> dict[str, int]:
    """Cantidades iniciales según los días (RF-38). El usuario las edita."""
    dias = dias_viaje(v)
    lav = v.lavanderia_disponible
    tope = 4 if lav else 99
    c = v.clima_resumen or {}
    frio = v.tipo in ("frio", "montana") or (c.get("disponible") and (c.get("temp_min") or 99) < 15)
    sug = {
        "superior": min(max(2, math.ceil(dias * 0.8)), tope + 1),
        "inferior": min(max(1, math.ceil(dias / 3)), 3 if lav else 5),
        "calzado": (1 if dias <= 3 else 2) + (1 if hay_deporte(v) else 0),
        "interior": min(dias + 1, tope + 2),
        "medias": min(dias + 1, tope + 2),
    }
    if frio:
        sug["exterior"] = 1 if dias <= 4 else 2
    return sug


def viaje_propio(db: Session, usuario: Usuario, viaje_id: int) -> Viaje:
    v = db.get(Viaje, viaje_id)
    if v is None or v.usuario_id != usuario.id:
        raise HTTPException(404, "Viaje no encontrado")
    return v


def viaje_out(v: Viaje) -> ViajeOut:
    d = dias_viaje(v)
    return ViajeOut(
        id=v.id,
        nombre=v.nombre,
        destino=v.destino,
        fecha_inicio=v.fecha_inicio,
        fecha_fin=v.fecha_fin,
        dias=d,
        noches=max(0, d - 1),
        tipo=v.tipo,
        actividades=v.actividades or [],
        clima_resumen=v.clima_resumen or {},
        modo=v.modo,
        lavanderia_disponible=v.lavanderia_disponible,
        estado=v.estado,
        accesorios=v.accesorios or [],
        cantidades=[CantidadIn(clave=c.clave, cantidad=c.cantidad) for c in v.cantidades],
        prendas=[
            {"prenda_id": p.prenda_id, "fija": p.fija, "origen": p.origen, "empacada": p.empacada, "usada": p.usada}
            for p in v.prendas
        ],
        outfits=[
            {
                "id": o.id,
                "fecha": o.fecha,
                "momento_del_dia": o.momento_del_dia,
                "outfit_id": o.outfit_id,
                "prendas_ids": o.prendas_ids,
                "actividad": o.actividad,
            }
            for o in v.outfits
        ],
    )


def _actualizar_clima(v: Viaje) -> None:
    v.clima_resumen = clima.pronostico(v.destino, v.fecha_inicio, v.fecha_fin)


@router.get("", response_model=list[ViajeOut])
def listar(usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    viajes = db.scalars(select(Viaje).where(Viaje.usuario_id == usuario.id).order_by(Viaje.fecha_inicio.desc()))
    return [viaje_out(v) for v in viajes]


@router.post("", response_model=ViajeOut, status_code=201)
def crear(datos: ViajeIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    v = Viaje(usuario_id=usuario.id, **datos.model_dump())
    _actualizar_clima(v)
    v.cantidades = [ViajeCantidad(clave=k, cantidad=n) for k, n in cantidades_sugeridas(v).items()]
    db.add(v)
    db.commit()
    db.refresh(v)
    return viaje_out(v)


@router.get("/{viaje_id}", response_model=ViajeOut)
def ver(viaje_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    return viaje_out(viaje_propio(db, usuario, viaje_id))


@router.patch("/{viaje_id}", response_model=ViajeOut)
def editar(viaje_id: int, datos: ViajePatch, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    v = viaje_propio(db, usuario, viaje_id)
    cambios = datos.model_dump(exclude_unset=True)
    for k, val in cambios.items():
        setattr(v, k, val)
    if v.fecha_fin < v.fecha_inicio:
        raise HTTPException(422, "La fecha de fin no puede ser anterior a la de inicio")
    if {"destino", "fecha_inicio", "fecha_fin"} & cambios.keys():
        _actualizar_clima(v)
    db.commit()
    db.refresh(v)
    return viaje_out(v)


@router.delete("/{viaje_id}", status_code=204)
def borrar(viaje_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    db.delete(viaje_propio(db, usuario, viaje_id))
    db.commit()


@router.post("/{viaje_id}/clima", response_model=ViajeOut)
def refrescar_clima(viaje_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-39: consultar de nuevo el pronóstico del destino."""
    v = viaje_propio(db, usuario, viaje_id)
    _actualizar_clima(v)
    db.commit()
    return viaje_out(v)


@router.get("/{viaje_id}/cantidades/sugeridas")
def sugeridas(viaje_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    return cantidades_sugeridas(viaje_propio(db, usuario, viaje_id))


@router.put("/{viaje_id}/cantidades", response_model=ViajeOut)
def definir_cantidades(
    viaje_id: int, datos: list[CantidadIn], usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    v = viaje_propio(db, usuario, viaje_id)
    v.cantidades.clear()
    db.flush()
    unicas = {c.clave: c.cantidad for c in datos if c.cantidad > 0}
    v.cantidades.extend(ViajeCantidad(clave=k, cantidad=n) for k, n in unicas.items())
    db.commit()
    db.refresh(v)
    return viaje_out(v)


def _payload(db: Session, usuario: Usuario, v: Viaje, prendas: list[Prenda]) -> dict:
    usos = uso_por_prenda(db, usuario.id)
    return {
        "prendas": [prenda_para_ia(p, usos) for p in prendas],
        "cantidades": {c.clave: c.cantidad for c in v.cantidades},
        "contexto": contexto_viaje(db, usuario, v),
    }


@router.post("/{viaje_id}/maleta/recomendar", response_model=ViajeOut)
def recomendar_maleta(viaje_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-40 (automático) y RF-42 (mixto: se respetan las prendas fijas)."""
    v = viaje_propio(db, usuario, viaje_id)
    if not v.cantidades:
        raise HTTPException(400, "Defina primero las cantidades por tipo de prenda")
    fijas = [p.prenda_id for p in v.prendas if p.fija] if v.modo != "automatico" else []
    disponibles = prendas_disponibles(db, usuario)  # RF-45: sin lavandería ni archivadas
    payload = _payload(db, usuario, v, disponibles)
    payload["fijas"] = fijas
    try:
        r = ia_cliente.recomendar_maleta(payload)
    except ia_cliente.IANoDisponible:
        raise HTTPException(503, "El servicio de IA no está disponible; arma la maleta en modo manual")
    empacadas = {p.prenda_id for p in v.prendas if p.empacada}
    v.prendas.clear()
    db.flush()
    for s in r["seleccion"]:
        v.prendas.append(
            ViajePrenda(
                prenda_id=s["id"],
                fija=s["id"] in fijas,
                origen="usuario" if s["id"] in fijas else "ia",
                empacada=s["id"] in empacadas,
            )
        )
    v.clima_resumen = {
        **(v.clima_resumen or {}),
        "ultima_recomendacion": {
            "outfits_posibles": r["outfits_posibles"],
            "versatilidad": r["versatilidad"],
            "huerfanas": r["huerfanas"],
            "faltantes": r["faltantes"],
            "alternativas": r.get("alternativas", {}),
        },
    }
    db.commit()
    db.refresh(v)
    return viaje_out(v)


@router.put("/{viaje_id}/prendas", response_model=ViajeOut)
def seleccion_manual(
    viaje_id: int, datos: ViajePrendasIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    """RF-41: el usuario elige las prendas (las marcadas `fija` se respetan en modo mixto)."""
    v = viaje_propio(db, usuario, viaje_id)
    validar_prendas_propias(db, usuario, [p.prenda_id for p in datos.prendas])
    previas = {p.prenda_id: p for p in v.prendas}
    v.prendas.clear()
    db.flush()
    for p in {p.prenda_id: p for p in datos.prendas}.values():
        anterior = previas.get(p.prenda_id)
        v.prendas.append(
            ViajePrenda(
                prenda_id=p.prenda_id,
                fija=p.fija,
                origen=anterior.origen if anterior else "usuario",
                empacada=anterior.empacada if anterior else False,
            )
        )
    db.commit()
    db.refresh(v)
    return viaje_out(v)


@router.get("/{viaje_id}/outfits-posibles")
def outfits_posibles(viaje_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-41: outfits posibles con la maleta actual, prendas huérfanas y categorías faltantes."""
    v = viaje_propio(db, usuario, viaje_id)
    prendas = validar_prendas_propias(db, usuario, [p.prenda_id for p in v.prendas])
    try:
        return ia_cliente.evaluar_maleta(_payload(db, usuario, v, prendas))
    except ia_cliente.IANoDisponible:
        raise HTTPException(503, "El servicio de IA no está disponible")


@router.put("/{viaje_id}/outfits", response_model=ViajeOut)
def asignar_outfits(
    viaje_id: int, datos: ViajeOutfitsIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    """RF-43: outfits por día y momento del día."""
    v = viaje_propio(db, usuario, viaje_id)
    for o in datos.outfits:
        if not (v.fecha_inicio <= o.fecha <= v.fecha_fin):
            raise HTTPException(422, f"La fecha {o.fecha} está fuera del viaje")
        if o.outfit_id:
            outfit_propio(db, usuario, o.outfit_id)
        elif not o.prendas_ids:
            raise HTTPException(422, "Cada outfit necesita outfit_id o prendas_ids")
        validar_prendas_propias(db, usuario, o.prendas_ids)
    v.outfits.clear()
    db.flush()
    v.outfits.extend(ViajeOutfit(**o.model_dump()) for o in datos.outfits)
    db.commit()
    db.refresh(v)
    return viaje_out(v)


@router.patch("/{viaje_id}/empaque", response_model=ViajeOut)
def empaque(viaje_id: int, datos: EmpaqueIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-44: lista de empaque con casillas y accesorios."""
    v = viaje_propio(db, usuario, viaje_id)
    por_id = {p.prenda_id: p for p in v.prendas}
    for pid, empacada in datos.prendas.items():
        if pid not in por_id:
            raise HTTPException(400, f"La prenda {pid} no está en la maleta")
        por_id[pid].empacada = empacada
    if datos.accesorios is not None:
        v.accesorios = [
            {"nombre": str(a.get("nombre", ""))[:80], "empacado": bool(a.get("empacado"))}
            for a in datos.accesorios
            if a.get("nombre")
        ]
    db.commit()
    db.refresh(v)
    return viaje_out(v)


@router.post("/{viaje_id}/duplicar", response_model=ViajeOut, status_code=201)
def duplicar(viaje_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-46: duplicar un viaje como plantilla."""
    v = viaje_propio(db, usuario, viaje_id)
    copia = Viaje(
        usuario_id=usuario.id,
        nombre=f"{v.nombre} (copia)",
        destino=v.destino,
        fecha_inicio=v.fecha_inicio,
        fecha_fin=v.fecha_fin,
        tipo=v.tipo,
        actividades=list(v.actividades or []),
        clima_resumen={},
        modo=v.modo,
        lavanderia_disponible=v.lavanderia_disponible,
        accesorios=[{"nombre": a["nombre"], "empacado": False} for a in v.accesorios or []],
    )
    copia.cantidades = [ViajeCantidad(clave=c.clave, cantidad=c.cantidad) for c in v.cantidades]
    copia.prendas = [ViajePrenda(prenda_id=p.prenda_id, fija=p.fija, origen=p.origen) for p in v.prendas]
    db.add(copia)
    db.commit()
    db.refresh(copia)
    return viaje_out(copia)


@router.post("/{viaje_id}/finalizar", response_model=ViajeOut)
def finalizar(
    viaje_id: int, datos: FinalizarIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    """RF-46: al regresar se registran en el historial las prendas realmente usadas."""
    v = viaje_propio(db, usuario, viaje_id)
    if v.estado == "finalizado":
        raise HTTPException(409, "El viaje ya fue finalizado")
    en_maleta = {p.prenda_id: p for p in v.prendas}
    if datos.prendas_usadas_ids is not None:
        validar_prendas_propias(db, usuario, datos.prendas_usadas_ids)
        registrar_uso(db, usuario, min(v.fecha_fin, date.today()), datos.prendas_usadas_ids, viaje_id=v.id)
        usadas = set(datos.prendas_usadas_ids)
    else:
        por_fecha: dict[date, set[int]] = defaultdict(set)
        for o in v.outfits:
            ids = o.prendas_ids or (
                [i.prenda_id for i in outfit_propio(db, usuario, o.outfit_id).items] if o.outfit_id else []
            )
            por_fecha[o.fecha].update(ids)
        for f, ids in sorted(por_fecha.items()):
            registrar_uso(db, usuario, f, sorted(ids), viaje_id=v.id)
        usadas = set().union(*por_fecha.values()) if por_fecha else set()
    for pid in usadas:
        if pid in en_maleta:
            en_maleta[pid].usada = True
    v.estado = "finalizado"
    db.commit()
    db.refresh(v)
    return viaje_out(v)


@router.get("/{viaje_id}/exportar.pdf", response_class=Response)
def exportar_pdf(viaje_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-47: lista de empaque y outfits por día en PDF, con la foto de cada prenda."""
    v = viaje_propio(db, usuario, viaje_id)
    datos = viaje_out(v).model_dump()
    for o, original in zip(datos["outfits"], v.outfits):
        if not o["prendas_ids"] and original.outfit_id:
            o["prendas_ids"] = [i.prenda_id for i in outfit_propio(db, usuario, original.outfit_id).items]
    ids = {p["prenda_id"] for p in datos["prendas"]} | {pid for o in datos["outfits"] for pid in o["prendas_ids"]}
    prendas = {
        p.id: p for p in db.scalars(select(Prenda).where(Prenda.usuario_id == usuario.id, Prenda.id.in_(ids or {0})))
    }
    almacen = get_almacen()

    def foto(pid: int) -> bytes | None:
        p = prendas.get(pid)
        if p is None or not p.imagenes:
            return None
        img = next((i for i in p.imagenes if i.angulo == "frente"), p.imagenes[0])
        try:
            return almacen.leer(img.clave_sin_fondo or img.clave_miniatura or img.clave)
        except Exception:
            return None

    info = {pid: {"nombre": p.nombre, "categoria": p.categoria.nombre} for pid, p in prendas.items()}
    nombre = "".join(c if c.isalnum() else "_" for c in v.nombre)[:40] or "viaje"
    return Response(
        pdf_viaje(datos, info, foto),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="maleta_{nombre}.pdf"'},
    )

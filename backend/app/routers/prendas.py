"""Módulo B (gestión de prendas) y G (clasificación por tipo de uso)."""

from __future__ import annotations

import base64
import logging
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.database import SessionLocal, get_db
from ..core.deps import usuario_actual
from ..models import (
    Categoria,
    CorreccionIA,
    EmbeddingPrenda,
    EtiquetaUso,
    ImagenPrenda,
    Prenda,
    PrendaEtiquetaUso,
    Uso,
    UsoPrenda,
    Usuario,
)
from ..schemas import (
    ImagenOut,
    Pagina,
    PrendaIn,
    PrendaOut,
    PrendaPatch,
    UsoOut,
    UsosLoteIn,
    UsosPrendaIn,
)
from ..services import ia_cliente
from ..services.consultas import prenda_out, prenda_propia, uso_por_prenda
from ..services.storage import get_almacen, miniatura, nueva_clave, validar_y_normalizar

router = APIRouter(tags=["Prendas"])
log = logging.getLogger(__name__)


async def _leer_archivo(archivo: UploadFile) -> bytes:
    limite = get_settings().max_imagen_mb * 1024 * 1024
    datos = await archivo.read(limite + 1)
    if len(datos) > limite:
        raise HTTPException(413, f"La imagen supera {get_settings().max_imagen_mb} MB")
    if not datos:
        raise HTTPException(400, "Archivo vacío")
    return datos


def _etiquetas_validas(db: Session, usuario: Usuario, ids: list[int]) -> list[EtiquetaUso]:
    if not ids:
        return []
    etiquetas = db.scalars(
        select(EtiquetaUso).where(
            EtiquetaUso.id.in_(ids), or_(EtiquetaUso.usuario_id.is_(None), EtiquetaUso.usuario_id == usuario.id)
        )
    ).all()
    if len(etiquetas) != len(set(ids)):
        raise HTTPException(400, "Algún uso no existe")
    return list(etiquetas)


def _etiquetas_por_slug(db: Session, slugs: list[str]) -> list[EtiquetaUso]:
    if not slugs:
        return []
    return list(db.scalars(select(EtiquetaUso).where(EtiquetaUso.slug.in_(slugs), EtiquetaUso.usuario_id.is_(None))))


# ---------- Análisis con IA ----------
@router.post("/prendas/analizar")
async def analizar(
    archivo: UploadFile = File(...), usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    """RF-08: se envía la primera foto y se recibe categoría, color, usos sugeridos y fondo removido."""
    try:
        datos, _ = validar_y_normalizar(await _leer_archivo(archivo))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    try:
        r = ia_cliente.analizar_imagen(datos, incluir_sin_fondo=False)
    except ia_cliente.IANoDisponible:
        raise HTTPException(503, "El servicio de IA no está disponible; puede clasificar la prenda manualmente")
    cat = db.scalar(select(Categoria).where(Categoria.slug == r["categoria_sugerida"]))
    usos = _etiquetas_por_slug(db, r.get("usos_sugeridos", []))
    return {
        "categoria_sugerida": {"id": cat.id, "slug": cat.slug, "nombre": cat.nombre} if cat else None,
        "confianza": r["confianza"],
        "alternativas": r.get("alternativas", []),
        "metodo": r.get("metodo_clasificacion"),
        "color_principal": r.get("color_principal"),
        "paleta": r.get("paleta", []),
        "usos_sugeridos": [{"id": e.id, "slug": e.slug, "nombre": e.nombre} for e in usos],
    }


def procesar_imagen(imagen_id: int) -> None:
    """Tarea en segundo plano: remoción de fondo, color y embedding (sección 5.3)."""
    with SessionLocal() as db:
        img = db.get(ImagenPrenda, imagen_id)
        if img is None:
            return
        almacen = get_almacen()
        try:
            r = ia_cliente.analizar_imagen(almacen.leer(img.clave))
        except ia_cliente.IANoDisponible:
            return
        except Exception as exc:  # pragma: no cover
            log.exception("Error procesando imagen %s: %s", imagen_id, exc)
            return
        prenda = img.prenda
        if r.get("imagen_sin_fondo_png_b64"):
            clave = nueva_clave(prenda.usuario_id, prenda.id, "_sf.png")
            almacen.guardar(clave, base64.b64decode(r["imagen_sin_fondo_png_b64"]), "image/png")
            img.clave_sin_fondo = clave
        img.analizada = True
        principal = img.angulo in ("frente", "lateral_ext") or len(prenda.imagenes) == 1
        if principal and r.get("color_principal") and not prenda.color_hex:
            prenda.color_hex = r["color_principal"]["hex"]
            prenda.color_principal = prenda.color_principal or r["color_principal"]["nombre"]
            prenda.paleta = r.get("paleta", [])
        if r.get("embedding") and (principal or prenda.embedding is None):
            if prenda.embedding is None:
                prenda.embedding = EmbeddingPrenda(vector=r["embedding"], modelo=r.get("metodo_clasificacion", ""))
            else:
                prenda.embedding.vector = r["embedding"]
                prenda.embedding.modelo = r.get("metodo_clasificacion", "")
        db.commit()


# ---------- CRUD ----------
@router.get("/prendas", response_model=Pagina)
def listar(
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(get_db),
    categoria_id: int | None = None,
    grupo: str | None = None,
    uso_id: list[int] | None = Query(None),
    color: str | None = None,
    temporada: str | None = None,
    marca: str | None = None,
    estado: str | None = Query(None, description="activa, lavanderia o archivada; por defecto todas menos archivadas"),
    favorita: bool | None = None,
    q: str | None = None,
    orden: Literal["recientes", "nombre", "mas_usadas", "menos_usadas"] = "recientes",
    pagina: int = Query(1, ge=1),
    tamano: int = Query(30, ge=1, le=200),
):
    """RF-12 y RF-35: filtros combinados por categoría, uso, color, temporada, marca y texto."""
    consulta = select(Prenda).join(Categoria).where(Prenda.usuario_id == usuario.id)
    if categoria_id:
        consulta = consulta.where(
            or_(Prenda.categoria_id == categoria_id, Categoria.categoria_padre_id == categoria_id)
        )
    if grupo:
        consulta = consulta.where(Categoria.grupo == grupo)
    for uid in uso_id or []:
        consulta = consulta.where(
            Prenda.id.in_(select(PrendaEtiquetaUso.prenda_id).where(PrendaEtiquetaUso.etiqueta_uso_id == uid))
        )
    if color:
        consulta = consulta.where(Prenda.color_principal.ilike(f"%{color}%"))
    if temporada:
        consulta = consulta.where(Prenda.temporada == temporada)
    if marca:
        consulta = consulta.where(Prenda.marca.ilike(f"%{marca}%"))
    consulta = consulta.where(Prenda.estado == estado) if estado else consulta.where(Prenda.estado != "archivada")
    if favorita is not None:
        consulta = consulta.where(Prenda.favorita == favorita)
    if q:
        patron = f"%{q}%"
        consulta = consulta.where(
            or_(
                Prenda.nombre.ilike(patron),
                Prenda.marca.ilike(patron),
                Prenda.notas.ilike(patron),
                Categoria.nombre.ilike(patron),
            )
        )
    total = db.scalar(select(func.count()).select_from(consulta.subquery()))

    if orden in ("mas_usadas", "menos_usadas"):
        conteo = (
            select(UsoPrenda.prenda_id, func.count().label("n"))
            .join(Uso)
            .where(Uso.usuario_id == usuario.id)
            .group_by(UsoPrenda.prenda_id)
            .subquery()
        )
        consulta = consulta.outerjoin(conteo, conteo.c.prenda_id == Prenda.id)
        n = func.coalesce(conteo.c.n, 0)
        consulta = consulta.order_by(n.desc() if orden == "mas_usadas" else n.asc(), Prenda.id)
    elif orden == "nombre":
        consulta = consulta.order_by(Prenda.nombre)
    else:
        consulta = consulta.order_by(Prenda.creada_en.desc(), Prenda.id.desc())
    prendas = db.scalars(consulta.offset((pagina - 1) * tamano).limit(tamano)).all()
    usos = uso_por_prenda(db, usuario.id, [p.id for p in prendas])
    return Pagina(total=total, pagina=pagina, tamano=tamano, items=[prenda_out(p, usos) for p in prendas])


@router.post("/prendas", response_model=PrendaOut, status_code=201)
def crear(datos: PrendaIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    cat = db.get(Categoria, datos.categoria_id)
    if cat is None or cat.categoria_padre_id is None:
        raise HTTPException(400, "Categoría inválida")
    campos = datos.model_dump(exclude={"etiquetas_uso_ids", "usos_sugeridos_ia"})
    p = Prenda(usuario_id=usuario.id, **campos)
    if datos.etiquetas_uso_ids is not None:
        p.etiquetas_uso = _etiquetas_validas(db, usuario, datos.etiquetas_uso_ids)
    else:  # RF-33: usos por defecto de la categoría
        p.etiquetas_uso = _etiquetas_por_slug(db, cat.usos_sugeridos)
    db.add(p)
    db.flush()
    # RF-34: se guardan las correcciones del usuario para reentrenar el modelo
    if datos.categoria_sugerida_ia and datos.categoria_sugerida_ia != cat.slug:
        db.add(
            CorreccionIA(
                usuario_id=usuario.id,
                prenda_id=p.id,
                campo="categoria",
                sugerido=datos.categoria_sugerida_ia,
                elegido=cat.slug,
            )
        )
    if datos.usos_sugeridos_ia is not None:
        elegidos = sorted(e.slug for e in p.etiquetas_uso)
        if sorted(datos.usos_sugeridos_ia) != elegidos:
            db.add(
                CorreccionIA(
                    usuario_id=usuario.id,
                    prenda_id=p.id,
                    campo="uso",
                    sugerido=",".join(datos.usos_sugeridos_ia),
                    elegido=",".join(elegidos),
                )
            )
    db.commit()
    db.refresh(p)
    return prenda_out(p, {})


@router.get("/prendas/{prenda_id}", response_model=PrendaOut)
def detalle(prenda_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    p = prenda_propia(db, usuario, prenda_id)
    return prenda_out(p, uso_por_prenda(db, usuario.id, [p.id]))


@router.patch("/prendas/{prenda_id}", response_model=PrendaOut)
def editar(
    prenda_id: int, datos: PrendaPatch, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    p = prenda_propia(db, usuario, prenda_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "categoria_id" in cambios:
        cat = db.get(Categoria, cambios["categoria_id"])
        if cat is None or cat.categoria_padre_id is None:
            raise HTTPException(400, "Categoría inválida")
        if p.categoria_sugerida_ia and p.categoria_sugerida_ia != cat.slug:
            db.add(
                CorreccionIA(
                    usuario_id=usuario.id,
                    prenda_id=p.id,
                    campo="categoria",
                    sugerido=p.categoria_sugerida_ia,
                    elegido=cat.slug,
                )
            )
    for k, v in cambios.items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return prenda_out(p, uso_por_prenda(db, usuario.id, [p.id]))


@router.delete("/prendas/{prenda_id}", status_code=204)
def eliminar(prenda_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    p = prenda_propia(db, usuario, prenda_id)
    almacen = get_almacen()
    for img in p.imagenes:
        for clave in (img.clave, img.clave_sin_fondo, img.clave_miniatura):
            if clave:
                almacen.borrar(clave)
    db.delete(p)
    db.commit()


@router.put("/prendas/{prenda_id}/usos", response_model=PrendaOut)
def asignar_usos(
    prenda_id: int, datos: UsosPrendaIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    p = prenda_propia(db, usuario, prenda_id)
    p.etiquetas_uso = _etiquetas_validas(db, usuario, datos.etiquetas_uso_ids)
    db.commit()
    db.refresh(p)
    return prenda_out(p, uso_por_prenda(db, usuario.id, [p.id]))


@router.patch("/prendas/lote/usos")
def usos_en_lote(datos: UsosLoteIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-35: cambio de uso en lote."""
    agregar = _etiquetas_validas(db, usuario, datos.agregar)
    quitar = set(datos.quitar)
    prendas = db.scalars(select(Prenda).where(Prenda.id.in_(datos.prendas_ids), Prenda.usuario_id == usuario.id)).all()
    if len(prendas) != len(set(datos.prendas_ids)):
        raise HTTPException(400, "Alguna prenda no existe")
    for p in prendas:
        actuales = [e for e in p.etiquetas_uso if e.id not in quitar]
        ids = {e.id for e in actuales}
        p.etiquetas_uso = actuales + [e for e in agregar if e.id not in ids]
    db.commit()
    return {"actualizadas": len(prendas)}


@router.get("/prendas/{prenda_id}/historial", response_model=list[UsoOut])
def historial_prenda(prenda_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-15: historial por prenda."""
    prenda_propia(db, usuario, prenda_id)
    usos = db.scalars(
        select(Uso).join(UsoPrenda).where(UsoPrenda.prenda_id == prenda_id).order_by(Uso.fecha.desc())
    ).all()
    return [
        UsoOut(
            id=u.id,
            fecha=u.fecha,
            outfit_id=u.outfit_id,
            viaje_id=u.viaje_id,
            prendas_ids=[x.prenda_id for x in u.prendas],
        )
        for u in usos
    ]


# ---------- Imágenes ----------
@router.post("/prendas/{prenda_id}/imagenes", response_model=ImagenOut, status_code=201)
async def subir_imagen(
    prenda_id: int,
    background: BackgroundTasks,
    angulo: str = Form(...),
    archivo: UploadFile = File(...),
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(get_db),
):
    """RF-06: foto por ángulo. Si ya existía ese ángulo se reemplaza."""
    angulos_validos = {
        "frente",
        "atras",
        "lateral_izq",
        "lateral_der",
        "lateral_ext",
        "lateral_int",
        "arriba",
        "abajo",
        "suela",
        "detalle",
    }
    if angulo not in angulos_validos:
        raise HTTPException(422, f"Ángulo inválido. Use uno de: {', '.join(sorted(angulos_validos))}")
    p = prenda_propia(db, usuario, prenda_id)
    try:
        datos, img_pil = validar_y_normalizar(await _leer_archivo(archivo))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    almacen = get_almacen()
    for previa in [i for i in p.imagenes if i.angulo == angulo]:
        for clave in (previa.clave, previa.clave_sin_fondo, previa.clave_miniatura):
            if clave:
                almacen.borrar(clave)
        p.imagenes.remove(previa)
    clave = nueva_clave(usuario.id, p.id, ".jpg")
    clave_min = nueva_clave(usuario.id, p.id, "_min.jpg")
    almacen.guardar(clave, datos, "image/jpeg")
    almacen.guardar(clave_min, miniatura(img_pil), "image/jpeg")
    img = ImagenPrenda(prenda_id=p.id, angulo=angulo, clave=clave, clave_miniatura=clave_min)
    db.add(img)
    db.commit()
    background.add_task(procesar_imagen, img.id)
    return img


@router.delete("/prendas/{prenda_id}/imagenes/{imagen_id}", status_code=204)
def borrar_imagen(
    prenda_id: int, imagen_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)
):
    p = prenda_propia(db, usuario, prenda_id)
    img = next((i for i in p.imagenes if i.id == imagen_id), None)
    if img is None:
        raise HTTPException(404, "Imagen no encontrada")
    for clave in (img.clave, img.clave_sin_fondo, img.clave_miniatura):
        if clave:
            get_almacen().borrar(clave)
    db.delete(img)
    db.commit()


@router.get("/imagenes/{imagen_id}")
def ver_imagen(
    imagen_id: int,
    variante: Literal["original", "sin_fondo", "miniatura"] = "miniatura",
    usuario: Usuario = Depends(usuario_actual),
    db: Session = Depends(get_db),
):
    """Las fotos solo las ve su dueño (RNF-04): se sirven a través de la API con token."""
    img = db.get(ImagenPrenda, imagen_id)
    if img is None or img.prenda.usuario_id != usuario.id:
        raise HTTPException(404, "Imagen no encontrada")
    clave = {
        "original": img.clave,
        "sin_fondo": img.clave_sin_fondo or img.clave,
        "miniatura": img.clave_miniatura or img.clave,
    }[variante]
    tipo = "image/png" if clave.endswith(".png") else "image/jpeg"
    return Response(get_almacen().leer(clave), media_type=tipo, headers={"Cache-Control": "private, max-age=86400"})

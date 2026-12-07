import re
import unicodedata

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.deps import usuario_actual
from ..models import Categoria, EtiquetaUso, Usuario
from ..schemas import CategoriaOut, EtiquetaUsoIn, EtiquetaUsoOut
from ..services import clima

router = APIRouter(tags=["Catálogos"])


def slugify(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


@router.get("/categorias", response_model=list[CategoriaOut])
def categorias(db: Session = Depends(get_db)):
    return db.scalars(
        select(Categoria).where(Categoria.categoria_padre_id.is_not(None)).order_by(Categoria.orden)
    ).all()


@router.get("/etiquetas-uso", response_model=list[EtiquetaUsoOut])
def etiquetas(usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    return db.scalars(
        select(EtiquetaUso)
        .where(or_(EtiquetaUso.usuario_id.is_(None), EtiquetaUso.usuario_id == usuario.id))
        .order_by(EtiquetaUso.predefinida.desc(), EtiquetaUso.nombre)
    ).all()


@router.post("/etiquetas-uso", response_model=EtiquetaUsoOut, status_code=201)
def crear_etiqueta(datos: EtiquetaUsoIn, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-32: usos personalizados como "senderismo" u "oficina creativa"."""
    slug = slugify(datos.nombre)
    if not slug:
        raise HTTPException(422, "Nombre inválido")
    existe = db.scalar(
        select(EtiquetaUso).where(
            EtiquetaUso.slug == slug, or_(EtiquetaUso.usuario_id.is_(None), EtiquetaUso.usuario_id == usuario.id)
        )
    )
    if existe:
        raise HTTPException(409, "Ese uso ya existe")
    e = EtiquetaUso(usuario_id=usuario.id, nombre=datos.nombre.strip(), slug=slug, predefinida=False)
    db.add(e)
    db.commit()
    return e


@router.delete("/etiquetas-uso/{etiqueta_id}", status_code=204)
def borrar_etiqueta(etiqueta_id: int, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    e = db.get(EtiquetaUso, etiqueta_id)
    if e is None or e.usuario_id != usuario.id:
        raise HTTPException(404, "Uso personalizado no encontrado")
    db.delete(e)
    db.commit()


@router.get("/clima/actual")
def clima_actual(ciudad: str | None = None, usuario: Usuario = Depends(usuario_actual)):
    return clima.clima_actual(ciudad or usuario.ciudad)

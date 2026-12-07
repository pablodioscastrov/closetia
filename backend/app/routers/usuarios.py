import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..core.deps import usuario_actual
from ..models import ImagenPrenda, Prenda, Usuario
from ..schemas import UsuarioOut, UsuarioPatch
from ..services.storage import get_almacen

router = APIRouter(prefix="/usuarios", tags=["Perfil"])
log = logging.getLogger(__name__)


@router.get("/me", response_model=UsuarioOut)
def mi_perfil(usuario: Usuario = Depends(usuario_actual)):
    return usuario


@router.patch("/me", response_model=UsuarioOut)
def editar_perfil(datos: UsuarioPatch, usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    cambios = datos.model_dump(exclude_unset=True)
    if "preferencias" in cambios:
        cambios["preferencias"] = {**(usuario.preferencias or {}), **cambios["preferencias"]}
    for k, v in cambios.items():
        setattr(usuario, k, v)
    db.commit()
    return usuario


@router.delete("/me", status_code=204)
def eliminar_cuenta(usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """RF-04: borra la cuenta, todos sus datos y las imágenes almacenadas (borrado real)."""
    almacen = get_almacen()
    imagenes = db.scalars(select(ImagenPrenda).join(Prenda).where(Prenda.usuario_id == usuario.id)).all()
    for img in imagenes:
        for clave in (img.clave, img.clave_sin_fondo, img.clave_miniatura):
            if clave:
                try:
                    almacen.borrar(clave)
                except Exception as exc:  # pragma: no cover
                    log.error("No se pudo borrar %s: %s", clave, exc)
    db.delete(usuario)
    db.commit()

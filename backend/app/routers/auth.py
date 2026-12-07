import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import get_settings
from ..core.database import get_db
from ..core.deps import usuario_actual
from ..core.security import crear_tokens, decodificar, hash_contrasena, verificar_contrasena
from ..models import Usuario
from ..schemas import LoginIn, RefreshIn, RegistroIn, TokensOut
from ..services import cache

router = APIRouter(prefix="/auth", tags=["Autenticación"])


def _limitar(request: Request, accion: str):
    ip = request.client.host if request.client else "desconocido"
    if cache.superar_limite(f"{accion}:{ip}", get_settings().limite_login_por_minuto):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Demasiados intentos, espere un minuto")


@router.post("/registro", response_model=TokensOut, status_code=201)
def registro(datos: RegistroIn, request: Request, db: Session = Depends(get_db)):
    _limitar(request, "registro")
    correo = datos.correo.lower()
    if db.scalar(select(Usuario).where(Usuario.correo == correo)):
        raise HTTPException(409, "Ya existe una cuenta con ese correo")
    u = Usuario(
        correo=correo,
        hash_contrasena=hash_contrasena(datos.contrasena),
        nombre=datos.nombre,
        ciudad=datos.ciudad,
        preferencias={"acepta_tratamiento_datos": True},
    )
    db.add(u)
    db.commit()
    return crear_tokens(u.id, u.version_token)


@router.post("/login", response_model=TokensOut)
def login(datos: LoginIn, request: Request, db: Session = Depends(get_db)):
    _limitar(request, "login")
    u = db.scalar(select(Usuario).where(Usuario.correo == datos.correo.lower()))
    if u is None or not verificar_contrasena(datos.contrasena, u.hash_contrasena):
        raise HTTPException(401, "Correo o contraseña incorrectos")
    return crear_tokens(u.id, u.version_token)


@router.post("/refresh", response_model=TokensOut)
def refresh(datos: RefreshIn, db: Session = Depends(get_db)):
    try:
        payload = decodificar(datos.refresh_token, "refresh")
    except jwt.PyJWTError:
        raise HTTPException(401, "Refresh token inválido o vencido")
    u = db.get(Usuario, int(payload["sub"]))
    if u is None or payload.get("ver", 0) != u.version_token:
        raise HTTPException(401, "Sesión cerrada, inicie sesión de nuevo")
    return crear_tokens(u.id, u.version_token)


@router.post("/logout", status_code=204)
def logout(usuario: Usuario = Depends(usuario_actual), db: Session = Depends(get_db)):
    """Cierra la sesión en todos los dispositivos invalidando los tokens emitidos."""
    usuario.version_token += 1
    db.commit()

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..models import Usuario
from .database import get_db
from .security import decodificar

_bearer = HTTPBearer(auto_error=False)


def usuario_actual(
    cred: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)
) -> Usuario:
    no_autorizado = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "No autenticado", headers={"WWW-Authenticate": "Bearer"}
    )
    if cred is None:
        raise no_autorizado
    try:
        payload = decodificar(cred.credentials, "access")
    except jwt.PyJWTError:
        raise no_autorizado
    usuario = db.get(Usuario, int(payload["sub"]))
    if usuario is None or payload.get("ver", 0) != usuario.version_token:
        raise no_autorizado
    return usuario

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from .config import get_settings


def hash_contrasena(contrasena: str) -> str:
    return bcrypt.hashpw(contrasena.encode()[:72], bcrypt.gensalt(rounds=12)).decode()


def verificar_contrasena(contrasena: str, hash_guardado: str) -> bool:
    try:
        return bcrypt.checkpw(contrasena.encode()[:72], hash_guardado.encode())
    except ValueError:
        return False


def _crear_token(usuario_id: int, tipo: str, duracion: timedelta, version: int) -> str:
    s = get_settings()
    ahora = datetime.now(UTC)
    payload = {"sub": str(usuario_id), "tipo": tipo, "ver": version, "iat": ahora, "exp": ahora + duracion}
    return jwt.encode(payload, s.jwt_secreto, algorithm=s.jwt_algoritmo)


def crear_tokens(usuario_id: int, version: int = 0) -> dict:
    s = get_settings()
    return {
        "access_token": _crear_token(usuario_id, "access", timedelta(minutes=s.access_minutos), version),
        "refresh_token": _crear_token(usuario_id, "refresh", timedelta(days=s.refresh_dias), version),
        "token_type": "bearer",
        "expira_en": s.access_minutos * 60,
    }


def decodificar(token: str, tipo_esperado: str) -> dict:
    s = get_settings()
    payload = jwt.decode(token, s.jwt_secreto, algorithms=[s.jwt_algoritmo])
    if payload.get("tipo") != tipo_esperado:
        raise jwt.InvalidTokenError("Tipo de token incorrecto")
    return payload

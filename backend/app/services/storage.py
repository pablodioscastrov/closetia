"""Almacenamiento de imágenes: carpeta local o S3/MinIO.

Las imágenes nunca se exponen públicamente: la API las sirve solo al dueño
(GET /api/v1/imagenes/{id}) después de validar el token (RNF-04).
"""

from __future__ import annotations

import io
import uuid
from pathlib import Path
from typing import Protocol

from PIL import Image, ImageOps

from ..core.config import get_settings


class Almacen(Protocol):
    def guardar(self, clave: str, datos: bytes, tipo: str) -> None: ...
    def leer(self, clave: str) -> bytes: ...
    def borrar(self, clave: str) -> None: ...


class AlmacenLocal:
    def __init__(self, raiz: str):
        self.raiz = Path(raiz)
        self.raiz.mkdir(parents=True, exist_ok=True)

    def _ruta(self, clave: str) -> Path:
        ruta = (self.raiz / clave).resolve()
        if self.raiz.resolve() not in ruta.parents:
            raise ValueError("Clave inválida")
        return ruta

    def guardar(self, clave: str, datos: bytes, tipo: str) -> None:
        ruta = self._ruta(clave)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(datos)

    def leer(self, clave: str) -> bytes:
        return self._ruta(clave).read_bytes()

    def borrar(self, clave: str) -> None:
        self._ruta(clave).unlink(missing_ok=True)


class AlmacenS3:  # pragma: no cover - se prueba con MinIO en docker compose
    def __init__(self):
        import boto3

        s = get_settings()
        self.bucket = s.s3_bucket
        self.cliente = boto3.client(
            "s3",
            endpoint_url=s.s3_endpoint,
            aws_access_key_id=s.s3_access_key,
            aws_secret_access_key=s.s3_secret_key,
            region_name=s.s3_region,
        )
        try:
            self.cliente.head_bucket(Bucket=self.bucket)
        except Exception:
            self.cliente.create_bucket(Bucket=self.bucket)

    def guardar(self, clave: str, datos: bytes, tipo: str) -> None:
        self.cliente.put_object(Bucket=self.bucket, Key=clave, Body=datos, ContentType=tipo)

    def leer(self, clave: str) -> bytes:
        return self.cliente.get_object(Bucket=self.bucket, Key=clave)["Body"].read()

    def borrar(self, clave: str) -> None:
        self.cliente.delete_object(Bucket=self.bucket, Key=clave)


_almacen: Almacen | None = None


def get_almacen() -> Almacen:
    global _almacen
    if _almacen is None:
        s = get_settings()
        _almacen = AlmacenS3() if s.storage_backend == "s3" else AlmacenLocal(s.storage_dir)
    return _almacen


FORMATOS_PERMITIDOS = {"JPEG", "PNG", "WEBP", "HEIF", "MPO"}


def validar_y_normalizar(datos: bytes) -> tuple[bytes, Image.Image]:
    """Valida que sea una imagen real (no solo la extensión), corrige orientación
    EXIF, elimina metadatos (ubicación GPS) y la re-codifica como JPEG."""
    try:
        img = Image.open(io.BytesIO(datos))
        formato = img.format
        img = ImageOps.exif_transpose(img)
        img.load()
    except Exception as exc:
        raise ValueError("El archivo no es una imagen válida") from exc
    if formato not in FORMATOS_PERMITIDOS:
        raise ValueError(f"Formato no permitido: {formato}")
    img.thumbnail((1600, 1600))
    rgb = img.convert("RGB")
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=85, optimize=True)
    return buf.getvalue(), rgb


def miniatura(img: Image.Image, lado: int = 320) -> bytes:
    m = img.copy()
    m.thumbnail((lado, lado))
    buf = io.BytesIO()
    m.convert("RGB").save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def nueva_clave(usuario_id: int, prenda_id: int, sufijo: str) -> str:
    return f"u{usuario_id}/p{prenda_id}/{uuid.uuid4().hex}{sufijo}"

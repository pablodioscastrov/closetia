"""Modelo de datos relacional (sección 6 del documento)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .core.database import Base


def ahora() -> datetime:
    return datetime.now(UTC)


class Usuario(Base):
    __tablename__ = "usuarios"
    id: Mapped[int] = mapped_column(primary_key=True)
    correo: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hash_contrasena: Mapped[str] = mapped_column(String(255))
    nombre: Mapped[str] = mapped_column(String(120))
    ciudad: Mapped[str | None] = mapped_column(String(120))
    genero_referencia: Mapped[str | None] = mapped_column(String(30))
    preferencias: Mapped[dict] = mapped_column(JSON, default=dict)
    version_token: Mapped[int] = mapped_column(Integer, default=0)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)

    prendas: Mapped[list[Prenda]] = relationship(back_populates="usuario", cascade="all, delete-orphan")


class Categoria(Base):
    __tablename__ = "categorias"
    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    # superior, exterior, inferior, completo, calzado, interior, medias, accesorio
    grupo: Mapped[str] = mapped_column(String(30))
    categoria_padre_id: Mapped[int | None] = mapped_column(ForeignKey("categorias.id"))
    angulos_requeridos: Mapped[list] = mapped_column(JSON, default=list)
    usos_sugeridos: Mapped[list] = mapped_column(JSON, default=list)
    orden: Mapped[int] = mapped_column(Integer, default=0)

    padre: Mapped[Categoria | None] = relationship(remote_side=[id])


class EtiquetaUso(Base):
    __tablename__ = "etiquetas_uso"
    __table_args__ = (UniqueConstraint("usuario_id", "slug", name="uq_etiqueta_usuario_slug"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    nombre: Mapped[str] = mapped_column(String(60))
    slug: Mapped[str] = mapped_column(String(60))
    predefinida: Mapped[bool] = mapped_column(Boolean, default=False)


class PrendaEtiquetaUso(Base):
    __tablename__ = "prenda_etiquetas_uso"
    prenda_id: Mapped[int] = mapped_column(ForeignKey("prendas.id", ondelete="CASCADE"), primary_key=True)
    etiqueta_uso_id: Mapped[int] = mapped_column(ForeignKey("etiquetas_uso.id", ondelete="CASCADE"), primary_key=True)


class Prenda(Base):
    __tablename__ = "prendas"
    __table_args__ = (Index("ix_prendas_usuario_categoria", "usuario_id", "categoria_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias.id"))
    nombre: Mapped[str] = mapped_column(String(120))
    marca: Mapped[str | None] = mapped_column(String(80))
    talla: Mapped[str | None] = mapped_column(String(20))
    color_principal: Mapped[str | None] = mapped_column(String(40))  # nombre en español
    color_hex: Mapped[str | None] = mapped_column(String(7))
    paleta: Mapped[list] = mapped_column(JSON, default=list)
    temporada: Mapped[str] = mapped_column(String(20), default="todo")  # todo | calido | frio
    material: Mapped[str | None] = mapped_column(String(80))
    precio: Mapped[float | None] = mapped_column(Numeric(12, 2))
    notas: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(20), default="activa")  # activa | lavanderia | archivada
    favorita: Mapped[bool] = mapped_column(Boolean, default=False)
    categoria_sugerida_ia: Mapped[str | None] = mapped_column(String(80))
    confianza_ia: Mapped[float | None] = mapped_column(Float)
    creada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)
    actualizada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora, onupdate=ahora)

    usuario: Mapped[Usuario] = relationship(back_populates="prendas")
    categoria: Mapped[Categoria] = relationship()
    imagenes: Mapped[list[ImagenPrenda]] = relationship(
        back_populates="prenda", cascade="all, delete-orphan", order_by="ImagenPrenda.id"
    )
    etiquetas_uso: Mapped[list[EtiquetaUso]] = relationship(secondary="prenda_etiquetas_uso", lazy="selectin")
    embedding: Mapped[EmbeddingPrenda | None] = relationship(cascade="all, delete-orphan", uselist=False)


class ImagenPrenda(Base):
    __tablename__ = "imagenes_prenda"
    id: Mapped[int] = mapped_column(primary_key=True)
    prenda_id: Mapped[int] = mapped_column(ForeignKey("prendas.id", ondelete="CASCADE"), index=True)
    # frente, atras, lateral_izq, lateral_der, lateral_ext, lateral_int, arriba, abajo, suela, detalle
    angulo: Mapped[str] = mapped_column(String(20))
    clave: Mapped[str] = mapped_column(String(255))
    clave_sin_fondo: Mapped[str | None] = mapped_column(String(255))
    clave_miniatura: Mapped[str | None] = mapped_column(String(255))
    analizada: Mapped[bool] = mapped_column(Boolean, default=False)
    creada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)

    prenda: Mapped[Prenda] = relationship(back_populates="imagenes")


class EmbeddingPrenda(Base):
    """Vector de características. Se guarda como JSON para ser portable;
    en PostgreSQL puede migrarse a pgvector (ver docs/base-de-datos.md)."""

    __tablename__ = "embeddings_prenda"
    prenda_id: Mapped[int] = mapped_column(ForeignKey("prendas.id", ondelete="CASCADE"), primary_key=True)
    vector: Mapped[list] = mapped_column(JSON)
    modelo: Mapped[str] = mapped_column(String(40), default="heuristico")


class Outfit(Base):
    __tablename__ = "outfits"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    ocasion: Mapped[str | None] = mapped_column(String(40))
    etiquetas: Mapped[list] = mapped_column(JSON, default=list)
    origen: Mapped[str] = mapped_column(String(10), default="manual")  # manual | ia
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)

    items: Mapped[list[OutfitPrenda]] = relationship(
        cascade="all, delete-orphan", order_by="OutfitPrenda.posicion", lazy="selectin"
    )


class OutfitPrenda(Base):
    __tablename__ = "outfit_prendas"
    outfit_id: Mapped[int] = mapped_column(ForeignKey("outfits.id", ondelete="CASCADE"), primary_key=True)
    prenda_id: Mapped[int] = mapped_column(ForeignKey("prendas.id", ondelete="CASCADE"), primary_key=True)
    posicion: Mapped[int] = mapped_column(Integer, default=0)
    # Coordenadas relativas (0-1) en el lienzo del creador de outfits
    x: Mapped[float | None] = mapped_column(Float)
    y: Mapped[float | None] = mapped_column(Float)
    escala: Mapped[float | None] = mapped_column(Float)


class Uso(Base):
    __tablename__ = "usos"
    __table_args__ = (Index("ix_usos_usuario_fecha", "usuario_id", "fecha"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    fecha: Mapped[date] = mapped_column(Date)
    outfit_id: Mapped[int | None] = mapped_column(ForeignKey("outfits.id", ondelete="SET NULL"))
    viaje_id: Mapped[int | None] = mapped_column(ForeignKey("viajes.id", ondelete="SET NULL"))
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)

    prendas: Mapped[list[UsoPrenda]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class UsoPrenda(Base):
    __tablename__ = "uso_prendas"
    uso_id: Mapped[int] = mapped_column(ForeignKey("usos.id", ondelete="CASCADE"), primary_key=True)
    prenda_id: Mapped[int] = mapped_column(ForeignKey("prendas.id", ondelete="CASCADE"), primary_key=True, index=True)


class Recomendacion(Base):
    """Cada outfit propuesto por la IA queda registrado para recibir retroalimentación."""

    __tablename__ = "recomendaciones"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    prendas_ids: Mapped[list] = mapped_column(JSON)
    ocasion: Mapped[str | None] = mapped_column(String(40))
    contexto: Mapped[dict] = mapped_column(JSON, default=dict)
    explicacion: Mapped[list] = mapped_column(JSON, default=list)
    puntaje: Mapped[float] = mapped_column(Float, default=0)
    motor: Mapped[str] = mapped_column(String(40), default="ia")
    creada_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class RetroalimentacionRecomendacion(Base):
    __tablename__ = "retroalimentacion_recomendacion"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    recomendacion_id: Mapped[int | None] = mapped_column(ForeignKey("recomendaciones.id", ondelete="CASCADE"))
    outfit_id: Mapped[int | None] = mapped_column(ForeignKey("outfits.id", ondelete="SET NULL"))
    valoracion: Mapped[int] = mapped_column(Integer)  # +1 | -1
    motivo: Mapped[str | None] = mapped_column(String(255))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class CorreccionIA(Base):
    """Correcciones del usuario a la categoría o uso sugeridos (RF-34): datos para reentrenar."""

    __tablename__ = "correcciones_ia"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    prenda_id: Mapped[int] = mapped_column(ForeignKey("prendas.id", ondelete="CASCADE"))
    campo: Mapped[str] = mapped_column(String(20))  # categoria | uso
    sugerido: Mapped[str | None] = mapped_column(String(120))
    elegido: Mapped[str] = mapped_column(String(255))
    fecha: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)


class Planificacion(Base):
    __tablename__ = "planificaciones"
    __table_args__ = (Index("ix_planificaciones_usuario_fecha", "usuario_id", "fecha"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    fecha: Mapped[date] = mapped_column(Date)
    outfit_id: Mapped[int] = mapped_column(ForeignKey("outfits.id", ondelete="CASCADE"))
    nota: Mapped[str | None] = mapped_column(String(255))


class Viaje(Base):
    __tablename__ = "viajes"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"), index=True)
    nombre: Mapped[str] = mapped_column(String(120))
    destino: Mapped[str] = mapped_column(String(120))
    fecha_inicio: Mapped[date] = mapped_column(Date)
    fecha_fin: Mapped[date] = mapped_column(Date)
    tipo: Mapped[str] = mapped_column(String(30), default="ciudad")  # playa, ciudad, negocios, montana, frio, deportivo
    actividades: Mapped[list] = mapped_column(JSON, default=list)
    clima_resumen: Mapped[dict] = mapped_column(JSON, default=dict)
    modo: Mapped[str] = mapped_column(String(15), default="manual")  # automatico | manual | mixto
    lavanderia_disponible: Mapped[bool] = mapped_column(Boolean, default=False)
    estado: Mapped[str] = mapped_column(String(15), default="planeado")  # planeado | en_curso | finalizado
    accesorios: Mapped[list] = mapped_column(JSON, default=list)  # [{"nombre": .., "empacado": bool}]
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=ahora)

    cantidades: Mapped[list[ViajeCantidad]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    prendas: Mapped[list[ViajePrenda]] = relationship(cascade="all, delete-orphan", lazy="selectin")
    outfits: Mapped[list[ViajeOutfit]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="ViajeOutfit.fecha"
    )


class ViajeCantidad(Base):
    """Cantidad por tipo. `clave` es el slug de una categoría (p. ej. 'jean') o de un grupo ('superior')."""

    __tablename__ = "viaje_cantidades"
    viaje_id: Mapped[int] = mapped_column(ForeignKey("viajes.id", ondelete="CASCADE"), primary_key=True)
    clave: Mapped[str] = mapped_column(String(60), primary_key=True)
    cantidad: Mapped[int] = mapped_column(Integer)


class ViajePrenda(Base):
    __tablename__ = "viaje_prendas"
    viaje_id: Mapped[int] = mapped_column(ForeignKey("viajes.id", ondelete="CASCADE"), primary_key=True)
    prenda_id: Mapped[int] = mapped_column(ForeignKey("prendas.id", ondelete="CASCADE"), primary_key=True)
    fija: Mapped[bool] = mapped_column(Boolean, default=False)
    origen: Mapped[str] = mapped_column(String(10), default="usuario")  # usuario | ia
    empacada: Mapped[bool] = mapped_column(Boolean, default=False)
    usada: Mapped[bool] = mapped_column(Boolean, default=False)


class ViajeOutfit(Base):
    __tablename__ = "viaje_outfits"
    id: Mapped[int] = mapped_column(primary_key=True)
    viaje_id: Mapped[int] = mapped_column(ForeignKey("viajes.id", ondelete="CASCADE"), index=True)
    outfit_id: Mapped[int | None] = mapped_column(ForeignKey("outfits.id", ondelete="CASCADE"))
    prendas_ids: Mapped[list] = mapped_column(JSON, default=list)  # outfit sin guardar
    fecha: Mapped[date] = mapped_column(Date)
    momento_del_dia: Mapped[str] = mapped_column(String(20), default="dia")  # manana | tarde | noche | dia
    actividad: Mapped[str | None] = mapped_column(String(80))

"""DTOs de entrada y salida (validación en los bordes de la API)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

Estado = Literal["activa", "lavanderia", "archivada"]
Temporada = Literal["todo", "calido", "frio"]
Angulo = Literal[
    "frente", "atras", "lateral_izq", "lateral_der", "lateral_ext", "lateral_int", "arriba", "abajo", "suela", "detalle"
]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Autenticación y perfil ----------
class RegistroIn(BaseModel):
    correo: EmailStr
    contrasena: str = Field(min_length=8, max_length=72)
    nombre: str = Field(min_length=1, max_length=120)
    ciudad: str | None = Field(None, max_length=120)
    acepta_tratamiento_datos: bool

    @field_validator("acepta_tratamiento_datos")
    @classmethod
    def debe_aceptar(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Debe aceptar la política de tratamiento de datos (Ley 1581 de 2012)")
        return v

    @field_validator("contrasena")
    @classmethod
    def contrasena_segura(cls, v: str) -> str:
        if v.isdigit() or v.isalpha():
            raise ValueError("La contraseña debe combinar letras y números")
        return v


class LoginIn(BaseModel):
    correo: EmailStr
    contrasena: str


class RefreshIn(BaseModel):
    refresh_token: str


class TokensOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expira_en: int


class UsuarioOut(ORM):
    id: int
    correo: str
    nombre: str
    ciudad: str | None
    genero_referencia: str | None
    preferencias: dict
    creado_en: datetime


class UsuarioPatch(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=120)
    ciudad: str | None = Field(None, max_length=120)
    genero_referencia: str | None = Field(None, max_length=30)
    preferencias: dict | None = None


# ---------- Catálogos ----------
class CategoriaOut(ORM):
    id: int
    nombre: str
    slug: str
    grupo: str
    categoria_padre_id: int | None
    angulos_requeridos: list[str]
    usos_sugeridos: list[str]


class EtiquetaUsoOut(ORM):
    id: int
    nombre: str
    slug: str
    predefinida: bool


class EtiquetaUsoIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=60)


# ---------- Prendas ----------
class ImagenOut(ORM):
    id: int
    angulo: str
    analizada: bool
    tiene_sin_fondo: bool = False

    @model_validator(mode="before")
    @classmethod
    def _calc(cls, v):
        if hasattr(v, "clave_sin_fondo"):
            return {
                "id": v.id,
                "angulo": v.angulo,
                "analizada": v.analizada,
                "tiene_sin_fondo": bool(v.clave_sin_fondo),
            }
        return v


class PrendaBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    categoria_id: int
    marca: str | None = Field(None, max_length=80)
    talla: str | None = Field(None, max_length=20)
    color_principal: str | None = Field(None, max_length=40)
    color_hex: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    temporada: Temporada = "todo"
    material: str | None = Field(None, max_length=80)
    precio: float | None = Field(None, ge=0)
    notas: str | None = Field(None, max_length=2000)
    favorita: bool = False


class PrendaIn(PrendaBase):
    etiquetas_uso_ids: list[int] | None = None  # si se omite, se usan los usos sugeridos de la categoría
    categoria_sugerida_ia: str | None = None
    confianza_ia: float | None = None
    usos_sugeridos_ia: list[str] | None = None


class PrendaPatch(BaseModel):
    nombre: str | None = Field(None, min_length=1, max_length=120)
    categoria_id: int | None = None
    marca: str | None = None
    talla: str | None = None
    color_principal: str | None = None
    color_hex: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    temporada: Temporada | None = None
    material: str | None = None
    precio: float | None = Field(None, ge=0)
    notas: str | None = None
    favorita: bool | None = None
    estado: Estado | None = None


class PrendaOut(ORM):
    id: int
    nombre: str
    categoria_id: int
    categoria: CategoriaOut
    marca: str | None
    talla: str | None
    color_principal: str | None
    color_hex: str | None
    paleta: list
    temporada: str
    material: str | None
    precio: float | None
    notas: str | None
    estado: str
    favorita: bool
    categoria_sugerida_ia: str | None
    confianza_ia: float | None
    creada_en: datetime
    imagenes: list[ImagenOut]
    etiquetas_uso: list[EtiquetaUsoOut]
    veces_usada: int = 0
    ultimo_uso: date | None = None
    angulos_faltantes: list[str] = []


class UsosPrendaIn(BaseModel):
    etiquetas_uso_ids: list[int]


class UsosLoteIn(BaseModel):
    prendas_ids: list[int] = Field(min_length=1)
    agregar: list[int] = []
    quitar: list[int] = []


class Pagina(BaseModel):
    total: int
    pagina: int
    tamano: int
    items: list


# ---------- Outfits ----------
class OutfitItemIn(BaseModel):
    prenda_id: int
    x: float | None = Field(None, ge=0, le=1)
    y: float | None = Field(None, ge=0, le=1)
    escala: float | None = Field(None, gt=0, le=5)


class OutfitIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    ocasion: str | None = None
    etiquetas: list[str] = []
    items: list[OutfitItemIn] = Field(min_length=1)
    origen: Literal["manual", "ia"] = "manual"


class OutfitPatch(BaseModel):
    nombre: str | None = None
    ocasion: str | None = None
    etiquetas: list[str] | None = None
    items: list[OutfitItemIn] | None = None


class OutfitItemOut(ORM):
    prenda_id: int
    posicion: int
    x: float | None
    y: float | None
    escala: float | None


class OutfitOut(ORM):
    id: int
    nombre: str
    ocasion: str | None
    etiquetas: list
    origen: str
    creado_en: datetime
    items: list[OutfitItemOut]


class UsarIn(BaseModel):
    fecha: date | None = None


# ---------- Historial ----------
class UsoIn(BaseModel):
    fecha: date
    prendas_ids: list[int] = []
    outfit_id: int | None = None

    @model_validator(mode="after")
    def algo(self):
        if not self.prendas_ids and not self.outfit_id:
            raise ValueError("Indique prendas_ids u outfit_id")
        return self


class UsoOut(BaseModel):
    id: int
    fecha: date
    outfit_id: int | None
    viaje_id: int | None
    prendas_ids: list[int]


class PlanificacionIn(BaseModel):
    fecha: date
    outfit_id: int
    nota: str | None = None


class PlanificacionOut(ORM):
    id: int
    fecha: date
    outfit_id: int
    nota: str | None


# ---------- Recomendaciones ----------
class RecomendarIn(BaseModel):
    ocasion: str | None = None
    uso_id: int | None = None
    prenda_base_id: int | None = None
    usar_clima: bool = True
    ciudad: str | None = None
    temperatura: float | None = None  # permite fijarla manualmente
    permitir_mezclar: bool = False
    cantidad: int = Field(3, ge=1, le=10)


class RecomendacionOut(BaseModel):
    id: int
    prendas_ids: list[int]
    puntaje: float
    explicacion: list[str]
    motor: str


class RecomendarOut(BaseModel):
    clima: dict
    recomendaciones: list[RecomendacionOut]


class FeedbackIn(BaseModel):
    valoracion: Literal[1, -1]
    motivo: str | None = Field(None, max_length=255)


class GuardarRecomendacionIn(BaseModel):
    nombre: str = "Outfit recomendado"


# ---------- Viajes ----------
TipoViaje = Literal["playa", "ciudad", "negocios", "montana", "frio", "deportivo"]


class ViajeIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    destino: str = Field(min_length=1, max_length=120)
    fecha_inicio: date
    fecha_fin: date
    tipo: TipoViaje = "ciudad"
    actividades: list[str] = []
    modo: Literal["automatico", "manual", "mixto"] = "manual"
    lavanderia_disponible: bool = False

    @model_validator(mode="after")
    def fechas(self):
        if self.fecha_fin < self.fecha_inicio:
            raise ValueError("La fecha de fin no puede ser anterior a la de inicio")
        return self


class ViajePatch(BaseModel):
    nombre: str | None = None
    destino: str | None = None
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    tipo: TipoViaje | None = None
    actividades: list[str] | None = None
    modo: Literal["automatico", "manual", "mixto"] | None = None
    lavanderia_disponible: bool | None = None
    estado: Literal["planeado", "en_curso", "finalizado"] | None = None
    accesorios: list[dict] | None = None


class CantidadIn(BaseModel):
    clave: str
    cantidad: int = Field(ge=0, le=60)


class ViajePrendaIn(BaseModel):
    prenda_id: int
    fija: bool = False


class ViajePrendasIn(BaseModel):
    prendas: list[ViajePrendaIn]


class ViajeOutfitIn(BaseModel):
    fecha: date
    momento_del_dia: Literal["manana", "tarde", "noche", "dia"] = "dia"
    outfit_id: int | None = None
    prendas_ids: list[int] = []
    actividad: str | None = None


class ViajeOutfitsIn(BaseModel):
    outfits: list[ViajeOutfitIn]


class EmpaqueIn(BaseModel):
    prendas: dict[int, bool] = {}  # prenda_id -> empacada
    accesorios: list[dict] | None = None


class FinalizarIn(BaseModel):
    prendas_usadas_ids: list[int] | None = None  # si se omite, se usan las de los outfits asignados


class ViajeOut(BaseModel):
    id: int
    nombre: str
    destino: str
    fecha_inicio: date
    fecha_fin: date
    dias: int
    noches: int
    tipo: str
    actividades: list
    clima_resumen: dict
    modo: str
    lavanderia_disponible: bool
    estado: str
    accesorios: list
    cantidades: list[CantidadIn]
    prendas: list[dict]
    outfits: list[dict]

"""RF-47: exportar la lista de empaque y los outfits de un viaje como PDF.

Se dibuja con Pillow (ya es dependencia del proyecto) para no agregar librerías:
cada página es una imagen A4 a 150 ppp y Pillow las une en un PDF de varias páginas.
"""

from __future__ import annotations

import io
from collections.abc import Callable
from datetime import date

from PIL import Image, ImageDraw, ImageFont

ANCHO, ALTO = 1240, 1754  # A4 a 150 ppp
MARGEN = 80
MINI = 96
COLOR_TEXTO = (33, 33, 33)
COLOR_SUAVE = (110, 110, 110)
COLOR_ACENTO = (94, 53, 177)
MOMENTOS = {"manana": "Mañana", "tarde": "Tarde", "noche": "Noche", "dia": "Todo el día"}
DIAS_SEMANA = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


# Fuentes con tildes y "ñ" (la fuente interna de Pillow no las trae). La imagen Docker
# instala fonts-dejavu-core; las demás rutas cubren Debian/Ubuntu, Arch, Fedora y macOS.
FUENTES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/Library/Fonts/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
)


def _fuente(tam: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for ruta in FUENTES:
        try:
            return ImageFont.truetype(ruta, tam)
        except OSError:
            continue
    try:  # pragma: no cover - sin fuentes del sistema
        return ImageFont.load_default(size=tam)
    except TypeError:  # pragma: no cover - Pillow sin FreeType
        return ImageFont.load_default()


class _Documento:
    def __init__(self):
        self.paginas: list[Image.Image] = []
        self.f_titulo = _fuente(44)
        self.f_sub = _fuente(30)
        self.f_texto = _fuente(24)
        self.f_peq = _fuente(20)
        self._nueva()

    def _nueva(self) -> None:
        self.img = Image.new("RGB", (ANCHO, ALTO), "white")
        self.d = ImageDraw.Draw(self.img)
        self.y = MARGEN
        self.paginas.append(self.img)

    def espacio(self, alto: int) -> None:
        if self.y + alto > ALTO - MARGEN:
            self._nueva()

    def texto(self, t: str, fuente=None, color=COLOR_TEXTO, x: int = MARGEN, salto: int | None = None) -> None:
        fuente = fuente or self.f_texto
        alto = salto or int(getattr(fuente, "size", 20) * 1.5)
        self.espacio(alto)
        self.d.text((x, self.y), t, font=fuente, fill=color)
        self.y += alto

    def linea(self) -> None:
        self.espacio(20)
        self.d.line((MARGEN, self.y + 8, ANCHO - MARGEN, self.y + 8), fill=(220, 220, 220), width=2)
        self.y += 24

    def casilla(self, x: int, y: int, marcada: bool) -> None:
        self.d.rectangle((x, y, x + 28, y + 28), outline=COLOR_TEXTO, width=3)
        if marcada:
            self.d.line((x + 5, y + 15, x + 12, y + 23), fill=COLOR_ACENTO, width=4)
            self.d.line((x + 12, y + 23, x + 24, y + 5), fill=COLOR_ACENTO, width=4)

    def miniatura(self, foto: bytes | None, x: int, y: int, lado: int = MINI) -> None:
        self.d.rounded_rectangle((x, y, x + lado, y + lado), radius=10, fill=(243, 240, 248))
        if not foto:
            return
        try:
            m = Image.open(io.BytesIO(foto)).convert("RGB")
            m.thumbnail((lado - 8, lado - 8))
            self.img.paste(m, (x + (lado - m.width) // 2, y + (lado - m.height) // 2))
        except Exception:  # imagen dañada: se deja el recuadro vacío
            pass

    def pdf(self) -> bytes:
        total = len(self.paginas)
        for i, p in enumerate(self.paginas, 1):
            ImageDraw.Draw(p).text(
                (ANCHO - MARGEN - 160, ALTO - 50), f"ClosetIA · {i}/{total}", font=self.f_peq, fill=COLOR_SUAVE
            )
        buf = io.BytesIO()
        self.paginas[0].save(buf, format="PDF", save_all=True, append_images=self.paginas[1:], resolution=150)
        return buf.getvalue()


def _fecha(f: date) -> str:
    return f"{DIAS_SEMANA[f.weekday()]} {f.strftime('%d/%m/%Y')}"


def pdf_viaje(
    viaje: dict,
    prendas: dict[int, dict],
    foto: Callable[[int], bytes | None],
) -> bytes:
    """Genera el PDF.

    viaje:   datos del viaje (salida de `viaje_out(...).model_dump()`).
    prendas: {prenda_id: {"nombre", "categoria"}} de las prendas que aparecen en el viaje.
    foto:    función que devuelve la miniatura (bytes JPEG) de una prenda o None.
    """
    doc = _Documento()
    doc.texto(viaje["nombre"], doc.f_titulo, COLOR_ACENTO)
    doc.texto(
        f"{viaje['destino']} · {_fecha(viaje['fecha_inicio'])} a {_fecha(viaje['fecha_fin'])} "
        f"· {viaje['dias']} días / {viaje['noches']} noches",
        color=COLOR_SUAVE,
    )
    c = viaje.get("clima_resumen") or {}
    detalles = [f"Tipo: {viaje['tipo']}"]
    if c.get("disponible"):
        detalles.append(
            f"Clima: {c.get('temp_min')}° a {c.get('temp_max')}°C, lluvia hasta {c.get('prob_lluvia_max')}%"
        )
    detalles.append("Con lavandería" if viaje.get("lavanderia_disponible") else "Sin lavandería")
    doc.texto(" · ".join(detalles), color=COLOR_SUAVE)
    if viaje.get("actividades"):
        doc.texto("Actividades: " + ", ".join(viaje["actividades"]), color=COLOR_SUAVE)
    doc.linea()

    # ---- Lista de empaque ----
    maleta = viaje.get("prendas") or []
    empacadas = sum(1 for p in maleta if p["empacada"])
    doc.texto(f"Lista de empaque ({empacadas}/{len(maleta)} empacadas)", doc.f_sub)
    por_categoria: dict[str, list[dict]] = {}
    for vp in maleta:
        info = prendas.get(vp["prenda_id"], {})
        por_categoria.setdefault(info.get("categoria", "Otras"), []).append(vp)
    for categoria in sorted(por_categoria):
        doc.espacio(36 + MINI + 16)  # el título de la categoría no queda solo al final de la página
        doc.texto(f"{categoria} ({len(por_categoria[categoria])})", doc.f_texto, COLOR_ACENTO)
        for vp in por_categoria[categoria]:
            doc.espacio(MINI + 16)
            y = doc.y
            doc.casilla(MARGEN, y + (MINI - 28) // 2, vp["empacada"])
            doc.miniatura(foto(vp["prenda_id"]), MARGEN + 50, y)
            nombre = prendas.get(vp["prenda_id"], {}).get("nombre", f"Prenda {vp['prenda_id']}")
            doc.d.text((MARGEN + 50 + MINI + 24, y + 22), nombre, font=doc.f_texto, fill=COLOR_TEXTO)
            marcas = [m for m, ok in (("obligatoria", vp["fija"]), ("sugerida por IA", vp["origen"] == "ia")) if ok]
            if marcas:
                doc.d.text((MARGEN + 50 + MINI + 24, y + 56), " · ".join(marcas), font=doc.f_peq, fill=COLOR_SUAVE)
            doc.y += MINI + 16
    if not maleta:
        doc.texto("La maleta está vacía.", color=COLOR_SUAVE)

    accesorios = viaje.get("accesorios") or []
    if accesorios:
        doc.linea()
        doc.texto("Accesorios y otros artículos", doc.f_sub)
        for a in accesorios:
            doc.espacio(44)
            doc.casilla(MARGEN, doc.y, a.get("empacado", False))
            doc.d.text((MARGEN + 50, doc.y), a["nombre"], font=doc.f_texto, fill=COLOR_TEXTO)
            doc.y += 44

    # ---- Outfits por día ----
    outfits = viaje.get("outfits") or []
    if outfits:
        doc.linea()
        doc.texto("Outfits por día", doc.f_sub)
        for o in sorted(
            outfits,
            key=lambda o: (
                o["fecha"],
                list(MOMENTOS).index(o["momento_del_dia"]) if o["momento_del_dia"] in MOMENTOS else 9,
            ),
        ):
            ids = o.get("prendas_ids") or []
            titulo = f"{_fecha(o['fecha'])} · {MOMENTOS.get(o['momento_del_dia'], o['momento_del_dia'])}"
            if o.get("actividad"):
                titulo += f" · {o['actividad']}"
            doc.espacio(40 + MINI + 20)
            doc.texto(titulo, doc.f_texto, COLOR_ACENTO)
            x = MARGEN
            for pid in ids:
                if x + MINI > ANCHO - MARGEN:
                    break
                doc.miniatura(foto(pid), x, doc.y)
                x += MINI + 12
            if not ids:
                doc.d.text((MARGEN, doc.y + 30), "Sin prendas asignadas", font=doc.f_peq, fill=COLOR_SUAVE)
            doc.y += MINI + 20
    return doc.pdf()

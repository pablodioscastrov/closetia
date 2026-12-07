import io

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.main import app
from app.recomendador.compatibilidad import Contexto, Prenda, armonia_color
from app.recomendador.maleta import cantidades_sugeridas, recomendar_maleta
from app.recomendador.outfits import generar_outfits
from app.vision import clasificador
from app.vision.clasificador import USOS_POR_CATEGORIA
from app.vision.color import extraer_colores, nombre_color

cliente = TestClient(app)


def _foto(color=(200, 30, 40), fondo=(240, 240, 240), forma="camiseta"):
    img = Image.new("RGB", (300, 300), fondo)
    d = ImageDraw.Draw(img)
    if forma == "camiseta":
        d.rectangle([80, 60, 220, 260], fill=color)
        d.rectangle([40, 60, 260, 110], fill=color)
    elif forma == "tenis":
        d.rectangle([30, 130, 270, 200], fill=color)
    else:  # pantalón
        d.rectangle([110, 20, 190, 290], fill=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _closet():
    return [
        Prenda(1, "superior", "camiseta", "#f5f5f5", "blanco", usos=["diario"]),
        Prenda(2, "superior", "camiseta", "#c81e28", "rojo", usos=["diario", "salir"]),
        Prenda(3, "superior", "camiseta", "#2896dc", "azul", usos=["deportivo"]),
        Prenda(4, "inferior", "jean", "#506e96", "azul denim", usos=["diario", "salir"]),
        Prenda(5, "inferior", "pantalon", "#141414", "negro", usos=["trabajo", "diario"]),
        Prenda(6, "calzado", "tenis", "#f5f5f5", "blanco", usos=["diario", "deportivo"]),
        Prenda(7, "exterior", "saco", "#808080", "gris", usos=["diario", "frio"]),
        Prenda(8, "interior", "ropa-interior", "#141414", "negro", usos=["diario"]),
        Prenda(9, "medias", "medias", "#f5f5f5", "blanco", usos=["diario"]),
        Prenda(10, "superior", "camisa", "#dc28a0", "fucsia", usos=["salir"]),
        Prenda(11, "inferior", "short", "#28963c", "verde", usos=["diario", "playa"]),
    ]


def test_nombre_color():
    assert nombre_color((250, 250, 250)) == "blanco"
    assert nombre_color((200, 30, 40)) == "rojo"


def test_extraer_color_ignora_fondo():
    img = Image.open(io.BytesIO(_foto()))
    colores = extraer_colores(img)
    assert colores[0].nombre == "rojo"


def test_armonia_neutros():
    a = Prenda(1, "superior", color_nombre="negro")
    b = Prenda(2, "inferior", color_nombre="blanco")
    assert armonia_color(a, b)[0] > 0.9


def test_outfits_respetan_uso():
    ctx = Contexto(ocasion="deporte")
    outfits = generar_outfits(_closet(), ctx, cantidad=3)
    assert outfits
    for o in outfits:
        assert 3 in o.prendas  # única camiseta deportiva


def test_outfits_con_frio_incluyen_abrigo():
    ctx = Contexto(ocasion="casual", temperatura=12)
    outfits = generar_outfits(_closet(), ctx, cantidad=2)
    assert all(7 in o.prendas for o in outfits)


def test_outfit_prenda_base():
    outfits = generar_outfits(_closet(), Contexto(), cantidad=3, prenda_base_id=4)
    assert outfits and all(4 in o.prendas for o in outfits)


def test_penaliza_recientes():
    ctx = Contexto(ocasion="casual")
    primero = generar_outfits(_closet(), ctx, cantidad=1)[0]
    segundo = generar_outfits(_closet(), ctx, cantidad=1, recientes=[set(primero.prendas)])[0]
    assert set(segundo.prendas) != set(primero.prendas)


def test_maleta_cumple_cantidades():
    cant = {"superior": 2, "inferior": 1, "calzado": 1, "interior": 1}
    res = recomendar_maleta(_closet(), cant, Contexto(), fijas=[2])
    ids = [s["id"] for s in res.seleccion]
    assert 2 in ids
    assert res.faltantes == {}
    assert res.outfits_posibles >= 1
    assert 3 not in ids  # la deportiva se excluye: no hay actividad deportiva


def test_cantidades_sugeridas():
    c = cantidades_sugeridas(7, lavanderia=False, frio=True, deportivo=False)
    assert c["interior"] == 8 and c["exterior"] == 2


def test_api_analizar():
    """Funciona con el modelo ONNX entrenado (si está en models/) o con la heurística."""
    r = cliente.post("/analizar", files={"archivo": ("t.jpg", _foto(forma="tenis"), "image/jpeg")})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["categoria_sugerida"] in USOS_POR_CATEGORIA
    assert 0 < d["confianza"] <= 1
    assert d["color_principal"]["nombre"] == "rojo"
    dimension = 1024 if d["metodo_clasificacion"] == "onnx" else 66
    assert len(d["embedding"]) == dimension
    assert d["imagen_sin_fondo_png_b64"]


def test_heuristica_de_respaldo(monkeypatch):
    """Sin modelo entrenado el servicio sigue clasificando con la silueta (plan de contingencia)."""
    monkeypatch.setattr(clasificador, "_modelo", None)
    monkeypatch.setattr(clasificador, "_modelo_cargado", True)
    img = Image.open(io.BytesIO(_foto(forma="tenis")))
    c = clasificador.clasificar(img)
    assert c.metodo == "heuristico"
    assert c.categoria in ("tenis", "zapato", "sandalia")
    assert len(clasificador.embedding(img)) == 66


def test_api_analizar_rechaza_no_imagen():
    r = cliente.post("/analizar", files={"archivo": ("x.jpg", b"no soy imagen", "image/jpeg")})
    assert r.status_code == 400


def test_api_outfits():
    prendas = [p.__dict__ for p in _closet()]
    r = cliente.post("/recomendar/outfits", json={"prendas": prendas, "contexto": {"ocasion": "fiesta"}, "cantidad": 2})
    assert r.status_code == 200
    assert r.json()["outfits"][0]["explicacion"]

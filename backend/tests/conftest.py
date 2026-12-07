"""Configuración de pruebas.

Por defecto usa SQLite en memoria. Para probar contra PostgreSQL real (como en CI):
    TEST_DATABASE_URL=postgresql+psycopg2://closetia:closetia@localhost:5432/closetia_test pytest
"""

import io
import os
import tempfile

os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "sqlite:///./test_closetia.db")
os.environ["STORAGE_BACKEND"] = "local"
os.environ["STORAGE_DIR"] = tempfile.mkdtemp(prefix="closetia_media_")
os.environ["CLIMA_ACTIVADO"] = "false"
os.environ["LIMITE_LOGIN_POR_MINUTO"] = "1000"
os.environ["AI_SERVICE_URL"] = "http://ia-no-disponible.invalid"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import sembrar  # noqa: E402
from app.services import cache, ia_cliente  # noqa: E402


@pytest.fixture(autouse=True)
def base_de_datos():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as s:
        sembrar(s)
    cache.limpiar_memoria()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def ia_falsa(monkeypatch):
    """Simula el servicio de IA para no depender de la red en las pruebas unitarias."""
    llamadas = []

    def falso_post(ruta, **kwargs):
        llamadas.append(ruta)
        if ruta == "/analizar":
            return {
                "categoria_sugerida": "camiseta",
                "confianza": 0.4,
                "alternativas": [],
                "metodo_clasificacion": "heuristico",
                "color_principal": {"hex": "#c81e28", "nombre": "rojo", "proporcion": 0.8},
                "paleta": [{"hex": "#c81e28", "nombre": "rojo", "proporcion": 0.8}],
                "usos_sugeridos": ["diario"],
                "embedding": [0.1] * 66,
                "metodo_fondo": "clasico",
            }
        if ruta == "/recomendar/outfits":
            p = kwargs["json"]["prendas"]
            return {
                "outfits": [{"prendas": [x["id"] for x in p[:3]], "puntaje": 0.8, "explicacion": ["Color: prueba."]}],
                "motor": "falso",
            }
        if ruta == "/recomendar/maleta":
            j = kwargs["json"]
            return {
                "seleccion": [{"id": x["id"], "origen": "ia"} for x in j["prendas"]],
                "outfits_posibles": 2,
                "outfits": [],
                "huerfanas": [],
                "versatilidad": 1.0,
                "faltantes": {},
                "categorias_faltantes": [],
                "alternativas": {},
            }
        if ruta == "/maleta/evaluar":
            return {
                "seleccion": [],
                "outfits_posibles": 1,
                "outfits": [[1, 2]],
                "huerfanas": [],
                "versatilidad": 1.0,
                "faltantes": {},
                "categorias_faltantes": [],
            }
        raise AssertionError(ruta)

    monkeypatch.setattr(ia_cliente, "_post", falso_post)
    return llamadas


@pytest.fixture
def cliente():
    return TestClient(app)


def registrar(cliente, correo="ana@example.com"):
    r = cliente.post(
        "/api/v1/auth/registro",
        json={
            "correo": correo,
            "contrasena": "Clave1234",
            "nombre": "Ana",
            "ciudad": "Armenia",
            "acepta_tratamiento_datos": True,
        },
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(cliente):
    return registrar(cliente)


def foto_jpeg(color=(200, 30, 40)) -> bytes:
    img = Image.new("RGB", (200, 200), (240, 240, 240))
    img.paste(Image.new("RGB", (120, 140), color), (40, 30))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()

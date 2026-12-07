# ClosetIA — Closet digital inteligente

Aplicación móvil que funciona como un armario digital: fotografías tus prendas desde varios ángulos, la IA
las clasifica y detecta su color, registras cuándo usas cada una y recibes recomendaciones de outfits y de
maletas para viajes.

Proyecto final de Ingeniería de Sistemas y Computación (Programación 3 / Ingeniería de Software).

| Componente | Tecnología | Carpeta |
|---|---|---|
| App móvil | Flutter (Dart), Riverpod, Dio | `mobile/` |
| API REST | Python, FastAPI, SQLAlchemy 2, Alembic, JWT | `backend/` |
| Servicio de IA | Python, FastAPI, NumPy, Pillow, ONNX Runtime (opcional: rembg) | `ai-service/` |
| Base de datos | PostgreSQL 16 | `docker-compose.yml` |
| Imágenes | RustFS (compatible con S3; reemplaza a MinIO) | `docker-compose.yml` |
| Caché / límite de peticiones | Redis | `docker-compose.yml` |
| CI | GitHub Actions | `.github/workflows/ci.yml` |

---

## 1. Levantar el backend completo (5 minutos)

Requisitos: Docker y Docker Compose.

```bash
cp .env.example .env          # opcional: cambie los secretos
docker compose up --build
```

Cuando termine de arrancar:

- Documentación interactiva de la API (Swagger): <http://localhost:8000/docs>
- Servicio de IA: <http://localhost:8001/docs>
- Consola de almacenamiento RustFS (fotos): <http://localhost:9001> (usuario `closetia`, clave `closetia-secreto`)

La API aplica las migraciones y carga las categorías y usos predefinidos automáticamente al iniciar.

### Datos de demostración

```bash
pip install httpx pillow
python scripts/cargar_demo.py
```

Crea el usuario **demo@closetia.co / Demo12345** con 14 prendas con fotos, historial de uso, un outfit, un
viaje con maleta recomendada por la IA, y muestra en consola las recomendaciones generadas.

## 2. Ejecutar la app móvil

Requisitos: Flutter 3.35 o superior (estable) y Android Studio (o un celular Android con depuración USB).

```bash
cd mobile
./setup.sh                                                   # solo la primera vez
flutter run --dart-define=API_URL=http://10.0.2.2:8000       # emulador
```

En un celular real use la IP de su PC en la red Wi-Fi (`http://192.168.x.x:8000`). La dirección también se
cambia desde la app (ícono de servidor en la pantalla de inicio de sesión).

### Generar el APK

```bash
cd mobile
flutter build apk --release --dart-define=API_URL=https://su-backend.com
# build/app/outputs/flutter-apk/app-release.apk
```

## 3. Desarrollo sin Docker

```bash
# Servicio de IA
cd ai-service && pip install -r requirements-dev.txt
uvicorn app.main:app --port 8001 --reload

# API (en otra terminal; necesita PostgreSQL local o use SQLite)
cd backend && pip install -r requirements-dev.txt
export DATABASE_URL=sqlite:///./closetia.db AI_SERVICE_URL=http://localhost:8001
alembic upgrade head && python -m app.seed
uvicorn app.main:app --port 8000 --reload
```

## 4. Pruebas

```bash
make test            # backend (con cobertura) + servicio de IA
make lint
cd mobile && flutter analyze && flutter test
```

- Backend: 19 pruebas de integración de la API (autenticación, aislamiento entre usuarios, imágenes,
  filtros, outfits, historial, estadísticas, recomendaciones con y sin IA, viajes, borrado de cuenta).
  Cobertura ≈ 85 % (mínimo exigido en CI: 70 %). Pasan contra SQLite y contra PostgreSQL 16:
  `TEST_DATABASE_URL=postgresql+psycopg2://closetia:closetia@localhost:5432/closetia_test pytest`
- Servicio de IA: 12 pruebas (color, armonía, reglas de uso, clima, prenda base, penalización de
  repetidos, maleta cápsula, API).
- `python ai-service/training/evaluar_recomendador.py` compara el recomendador contra una línea base
  aleatoria.

### Pruebas de carga (k6)

```bash
make demo                                   # la prueba usa el usuario demo
make carga                                  # o: k6 run tests/carga/closetia.k6.js
```

Umbrales tomados de los RNF: consultas p95 < 500 ms, análisis de imagen y recomendaciones p95 < 5 s,
menos de 1 % de errores.

### Observabilidad (Prometheus + Grafana)

```bash
docker compose --profile observabilidad up -d
```

- La API expone métricas en `http://localhost:8000/metrics` (peticiones por ruta y código, latencia).
- Prometheus: <http://localhost:9090> (incluye alertas: API caída, errores 5xx, latencia > 500 ms).
- Grafana: <http://localhost:3000> (admin / admin) con el tablero *ClosetIA - API* ya cargado.

## 5. Cómo funciona la IA

| Capacidad | Implementación | Archivo |
|---|---|---|
| Remoción de fondo | Método clásico (inundación desde los bordes en LAB); `rembg`/U²-Net opcional | `ai-service/app/vision/fondo.py` |
| Color dominante y paleta | K-Means en espacio CIE LAB + nombre del color en español | `ai-service/app/vision/color.py` |
| Clasificación | Modelo ONNX (MobileNetV3 con *transfer learning*, 90,8 % de exactitud); respaldo: heurística de silueta | `ai-service/app/vision/clasificador.py` |
| Entrenamiento | `training/train_classifier.py` (PyTorch, Fashion Product Images, MLflow, matriz de confusión) | `ai-service/training/` |
| Recomendación nivel 1 | Teoría del color, ocasión/uso, clima, temporada | `ai-service/app/recomendador/compatibilidad.py` |
| Recomendación nivel 2 | Similitud de embeddings visuales | ídem |
| Recomendación nivel 3 | Afinidad por pares aprendida de "me gusta/no me gusta" y de los outfits usados | `backend/app/services/consultas.py` |
| Maleta cápsula | Voraz + búsqueda local por intercambios; outfits posibles, versatilidad y huérfanas | `ai-service/app/recomendador/maleta.py` |
| Contingencia | Si el servicio de IA cae, la API responde con un motor básico | `backend/app/services/ia_cliente.py` |

**Clasificador entrenado incluido:** `ai-service/models/clasificador.onnx` (MobileNetV3-Small, 20 clases)
logra **90,8 % de exactitud** y F1 macro de 0,86 en el conjunto de prueba, frente a 13,4 % de la heurística
anterior. Métricas, matriz de confusión, errores frecuentes y sesgos: `docs/ia/clasificador.md`. La app
siempre deja corregir la categoría y guarda las correcciones en `correcciones_ia` para reentrenar.

## 6. Documentación

- `docs/arquitectura.md` — vista general, capas, decisiones (ADR) y flujo de imágenes
- `docs/base-de-datos.md` — modelo entidad-relación, índices y respaldos
- `docs/api.md` — endpoints principales; especificación completa en `docs/openapi.json`
- `docs/trazabilidad.md` — cada requerimiento (RF/RNF) y dónde está implementado
- `docs/despliegue.md` — despliegue en la nube, HTTPS y firma del APK
- `docs/pruebas-carga.md` — resultados de la prueba de carga con k6
- `docs/ia/clasificador.md` — entrenamiento y evaluación del clasificador (métricas, matriz de confusión, sesgos)

## 7. Estado frente al documento del proyecto

Implementado: módulos A a H (autenticación, prendas con fotos por ángulo, historial, outfits, IA,
clasificación por uso y viajes), estadísticas, modo sin conexión de consulta, eliminación real de datos.

También: exportar la maleta y los outfits del viaje a PDF (RF-47), métricas con Prometheus/Grafana y
alertas, y pruebas de carga con k6.

Pendiente / opcional (listado como trabajo futuro): inicio de sesión con Google (RF-01 opcional) y
notificaciones push (RF-29), ambos requieren crear un proyecto propio en Firebase / Google Cloud.

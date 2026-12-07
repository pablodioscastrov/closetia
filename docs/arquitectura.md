# Arquitectura

## Vista general

```
[App Flutter] --HTTPS/REST (JWT)--> [API FastAPI] ---> [PostgreSQL]
                                        |   \-------> [Redis: caché de clima, límite de peticiones]
                                        |   \-------> [RustFS / S3: fotos originales, sin fondo y miniaturas]
                                        +--HTTP-----> [Servicio de IA FastAPI]
                                        +--HTTPS----> [Open-Meteo: clima y pronóstico]
```

- **Backend sin estado** (RNF-02): toda la sesión vive en el JWT; se puede escalar con varias réplicas.
- **Fotos privadas** (RNF-04): no hay URLs públicas; la API entrega cada imagen solo a su dueño
  (`GET /api/v1/imagenes/{id}` con token).
- **Procesamiento en segundo plano**: al subir una foto, la API guarda el original y la miniatura y responde
  de inmediato; luego una tarea en segundo plano llama al servicio de IA (fondo, color, embedding).

## Capas del backend

| Capa | Carpeta | Responsabilidad |
|---|---|---|
| Presentación | `app/routers/` | Endpoints REST, validación de entrada con DTOs (`app/schemas.py`) |
| Aplicación | `app/services/` | Casos de uso compartidos, cliente de IA, clima, almacenamiento, caché |
| Dominio / persistencia | `app/models.py` | Entidades SQLAlchemy y relaciones |
| Infraestructura | `app/core/` | Configuración, conexión a BD, seguridad (bcrypt, JWT), dependencias |

El servicio de IA separa `vision/` (procesamiento de imágenes) de `recomendador/` (reglas, contenido,
optimización de maletas). Ambos se pueden probar sin red ni base de datos.

## App móvil

- `api/` cliente HTTP con renovación automática del token, modelos y repositorio.
- `estado/` providers de Riverpod (inyección de dependencias y caché en memoria).
- `pantallas/` y `widgets/`: interfaz Material 3 con modo oscuro.
- Caché local (`shared_preferences`) para consultar el closet sin conexión (RF-30).

## Decisiones de arquitectura (ADR)

1. **FastAPI en lugar de NestJS/Spring Boot.** Un solo lenguaje (Python) para la API y la IA, documentación
   OpenAPI automática y tipado con Pydantic. Costo: menor rendimiento bruto que Java; suficiente para el
   alcance (RNF-01 < 500 ms).
2. **Servicio de IA separado.** Permite escalar e instalar dependencias pesadas (ONNX, rembg) sin afectar la
   API, y tener un plan de contingencia si falla.
3. **Embeddings en JSON.** Portabilidad entre PostgreSQL y SQLite (pruebas). Con muchos usuarios se migra a
   `pgvector` (ver `base-de-datos.md`).
4. **Tareas en segundo plano de FastAPI en lugar de una cola.** Menos piezas para el MVP. Si el volumen crece,
   `procesar_imagen` se mueve a un worker (RQ/Celery sobre el Redis existente) sin cambiar la API.
5. **Clima con Open-Meteo.** Gratuito y sin llave. Se cachea 30 minutos y, si falla, se recomienda sin clima.
6. **Fotos servidas por la API.** Evita URLs firmadas que expiren en la caché del celular y garantiza que
   solo el dueño acceda a ellas.

## Flujo de captura de una prenda

1. La app toma la primera foto comprimida (1600 px, calidad 85) y llama a `POST /prendas/analizar`.
2. El servicio de IA remueve el fondo, extrae colores, sugiere categoría y usos.
3. El usuario confirma o corrige; las correcciones se guardan en `correcciones_ia`.
4. Se crea la prenda y la app guía la captura de los ángulos requeridos por la categoría.
5. Cada foto se analiza en segundo plano y se guarda la versión sin fondo para el creador de outfits.

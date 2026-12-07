# Base de datos

PostgreSQL 16. Esquema versionado con Alembic (`backend/alembic/versions/0001_esquema_inicial.py`).

```bash
cd backend
alembic upgrade head        # aplicar
alembic downgrade base      # revertir
alembic revision --autogenerate -m "descripcion"   # nueva migración tras cambiar app/models.py
```

## Modelo entidad-relación

```mermaid
erDiagram
    usuarios ||--o{ prendas : tiene
    usuarios ||--o{ outfits : crea
    usuarios ||--o{ usos : registra
    usuarios ||--o{ viajes : planea
    usuarios ||--o{ etiquetas_uso : "crea (personalizadas)"
    categorias ||--o{ prendas : clasifica
    categorias ||--o{ categorias : "padre de"
    prendas ||--o{ imagenes_prenda : "fotos por ángulo"
    prendas ||--o| embeddings_prenda : vector
    prendas }o--o{ etiquetas_uso : "prenda_etiquetas_uso"
    outfits ||--o{ outfit_prendas : contiene
    prendas ||--o{ outfit_prendas : aparece
    usos ||--o{ uso_prendas : incluye
    prendas ||--o{ uso_prendas : usada
    outfits ||--o{ planificaciones : "planificado"
    usuarios ||--o{ recomendaciones : recibe
    recomendaciones ||--o{ retroalimentacion_recomendacion : valora
    viajes ||--o{ viaje_cantidades : define
    viajes ||--o{ viaje_prendas : maleta
    viajes ||--o{ viaje_outfits : "outfit por día"
    prendas ||--o{ correcciones_ia : "datos para reentrenar"
```

Tablas adicionales respecto al documento del proyecto:

- `recomendaciones`: cada outfit propuesto por la IA, para poder valorarlo y guardarlo.
- `correcciones_ia`: categoría o uso sugerido vs. elegido por el usuario (RF-34).
- `usuarios.version_token`: invalida todos los tokens al cerrar sesión.

## Normalización (3FN)

- Atributos multivaluados en tablas propias: imágenes, usos de prenda, prendas de outfit, prendas de uso.
- Las relaciones muchos a muchos usan tablas puente con clave primaria compuesta.
- Los únicos campos JSON son datos no consultados por partes (preferencias, paleta, actividades, resumen
  del clima, vector), lo que no rompe 3FN para las consultas del sistema.
- Valores derivados (veces usada, último uso, costo por uso) se calculan con consultas, no se almacenan.

## Índices

| Índice | Motivo |
|---|---|
| `usuarios.correo` (único) | Inicio de sesión |
| `prendas (usuario_id)`, `(usuario_id, categoria_id)` | Listar y filtrar el closet |
| `usos (usuario_id, fecha)` | Calendario e historial por rango de fechas |
| `uso_prendas (prenda_id)` | Contador de usos y último uso por prenda |
| `planificaciones (usuario_id, fecha)` | Outfits planificados |
| `imagenes_prenda (prenda_id)`, `viaje_outfits (viaje_id)` | Cargar detalle |

## pgvector (opcional)

```sql
CREATE EXTENSION vector;
ALTER TABLE embeddings_prenda ADD COLUMN v vector(66);
UPDATE embeddings_prenda SET v = vector::text::vector;
CREATE INDEX ON embeddings_prenda USING ivfflat (v vector_cosine_ops);
```

## Respaldo

```bash
# Respaldo diario (cron) de la base de datos
docker compose exec -T db pg_dump -U closetia -Fc closetia > respaldo_$(date +%F).dump
# Restaurar
docker compose exec -T db pg_restore -U closetia -d closetia --clean < respaldo_AAAA-MM-DD.dump
# Fotos: replicar el bucket S3 (RustFS)
mc mirror local/closetia ./respaldo-fotos
```
Conservar 7 respaldos diarios y 4 semanales; probar la restauración una vez al mes.

# API REST (`/api/v1`)

Documentación interactiva: `http://localhost:8000/docs`. Especificación OpenAPI completa: `docs/openapi.json`
(se puede importar en Postman: *Import → File → openapi.json*).

Autenticación: `Authorization: Bearer <access_token>`. El access token dura 30 minutos y se renueva con
`POST /auth/refresh`. Los errores siguen el formato `{"detail": "mensaje"}` (o una lista de errores de
validación con código 422).

| Método | Ruta | Descripción | RF |
|---|---|---|---|
| POST | /auth/registro, /auth/login, /auth/refresh, /auth/logout | Autenticación | 01, 02 |
| GET / PATCH / DELETE | /usuarios/me | Perfil y eliminación de cuenta con todos sus datos | 03, 04 |
| GET | /categorias | Categorías con ángulos requeridos y usos sugeridos | 06, 33 |
| GET / POST / DELETE | /etiquetas-uso | Usos predefinidos y personalizados | 31, 32 |
| POST | /prendas/analizar | Foto → categoría, color, usos sugeridos | 08, 10, 34 |
| GET / POST | /prendas | Listar con filtros (grupo, uso_id, color, temporada, marca, estado, favorita, q, orden) y crear | 05, 12, 35 |
| GET / PATCH / DELETE | /prendas/{id} | Detalle, edición (estado: activa, lavandería, archivada) y eliminación | 11, 13 |
| PUT | /prendas/{id}/usos | Asignar usos | 31 |
| PATCH | /prendas/lote/usos | Cambio de uso en lote | 35 |
| POST / DELETE | /prendas/{id}/imagenes | Subir foto por ángulo (multipart `angulo`, `archivo`) | 06, 09 |
| GET | /imagenes/{id}?variante=original\|sin_fondo\|miniatura | Foto privada | RNF-04 |
| GET | /prendas/{id}/historial | Historial de uso de la prenda | 15 |
| GET / POST / PATCH / DELETE | /outfits | Outfits con posición en el lienzo | 18, 19 |
| POST | /outfits/{id}/usar | Marcar como usado hoy | 20 |
| GET / POST / DELETE | /usos | Historial por fechas | 14, 16 |
| GET / POST / DELETE | /planificaciones | Outfits para días futuros | 21 |
| GET | /estadisticas/closet | Más y menos usadas, olvidadas, costo por uso, por categoría y color | 17 |
| POST | /recomendaciones/outfits | Outfits por ocasión, clima, uso y prenda base | 23–26, 36 |
| GET | /recomendaciones/combina/{prenda_id} | Qué combina con una prenda | 22 |
| POST | /recomendaciones/{id}/feedback | Me gusta / no me gusta | 27 |
| POST | /recomendaciones/{id}/guardar | Guardar recomendación como outfit | 19 |
| GET | /clima/actual | Clima de la ciudad del usuario | 24 |
| GET / POST / PATCH / DELETE | /viajes | Viajes | 37 |
| GET / PUT | /viajes/{id}/cantidades[/sugeridas] | Cantidad de prendas por tipo | 38 |
| POST | /viajes/{id}/clima | Actualizar pronóstico del destino | 39 |
| POST | /viajes/{id}/maleta/recomendar | Maleta automática o mixta | 40, 42, 45 |
| PUT | /viajes/{id}/prendas | Selección manual (con prendas fijas) | 41, 42 |
| GET | /viajes/{id}/outfits-posibles | Outfits posibles, huérfanas y faltantes | 41 |
| PUT | /viajes/{id}/outfits | Outfits por día y momento | 43 |
| PATCH | /viajes/{id}/empaque | Lista de empaque y accesorios | 44 |
| POST | /viajes/{id}/duplicar, /viajes/{id}/finalizar | Plantillas y registro de uso al regresar | 46 |
| GET | /viajes/{id}/exportar.pdf | Lista de empaque y outfits por día en PDF | 47 |
| GET | /metrics | Métricas para Prometheus (no se publica en internet) | RNF-01, RNF-06 |

## Ejemplo

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"correo":"demo@closetia.co","contrasena":"Demo12345"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

curl -s -X POST localhost:8000/api/v1/recomendaciones/outfits -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"ocasion":"trabajo","temperatura":14}'
```

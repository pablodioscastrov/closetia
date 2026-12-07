# Resultados de la prueba de carga (k6)

Script: `tests/carga/closetia.k6.js` (`make carga`). Sistema completo con `docker compose up`
(API con 2 workers, PostgreSQL 16, Redis, RustFS, servicio de IA) en un solo PC de desarrollo,
con los datos de `scripts/cargar_demo.py`.

Escenarios (1 min 55 s en total):

- **consultas**: sube a 20 usuarios virtuales que listan prendas, outfits, usos, estadísticas y categorías.
- **imagenes_y_ia**: 3 usuarios que envían fotos a `/prendas/analizar` y piden recomendaciones de outfits.

## Resultados (3 de diciembre de 2026)

| Métrica | Resultado | Umbral (RNF) | Estado |
|---|---|---|---|
| Peticiones totales | 6 410 (≈ 60 por segundo) | — | — |
| Errores HTTP | 0,00 % | < 1 % (RNF-06) | Cumple |
| Consultas, percentil 95 | 246 ms | < 500 ms (RNF-01) | Cumple |
| Análisis de imagen y recomendaciones, percentil 95 | 323 ms | < 5 s (RNF-01) | Cumple |
| Latencia máxima observada | 2,51 s (primer análisis, carga en frío del modelo) | — | — |
| Validaciones (`check`) | 6 409 / 6 409 | 100 % | Cumple |

## Observaciones

- El análisis de imagen usa una foto pequeña; con fotos reales de celular (≈ 1600 px tras la
  compresión del cliente) el tiempo crece, pero la remoción de fondo y el color se calculan en segundo
  plano, de modo que el usuario no espera ese procesamiento.
- Para repetir la medición en el servidor desplegado:
  `BASE_URL=https://api.su-dominio.com k6 run tests/carga/closetia.k6.js`.

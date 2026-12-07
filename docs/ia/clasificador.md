# Clasificador de prendas: entrenamiento y evaluación (secciones 7.1 y 7.4)

## Configuración

| Aspecto | Valor |
|---|---|
| Modelo | MobileNetV3-Small preentrenado en ImageNet (*transfer learning*) |
| Dataset | Fashion Product Images (Small), Kaggle — 44 441 imágenes de catálogo |
| Clases | 20 categorías de ClosetIA (mapeo en `training/preparar_fashion_product_images.py`) |
| Imágenes usadas | 16 198 (máximo 1 500 por clase); división 70 % / 15 % / 15 % con semilla fija (42) |
| Clases descartadas | `blazer` (8 imágenes) y `enterizo` (16): datos insuficientes; siguen disponibles para clasificación manual |
| Preprocesamiento | Relleno blanco a cuadrado + 224×224 (idéntico en entrenamiento y en el servicio) |
| Aumento de datos | Recorte aleatorio (75–100 %), volteo horizontal, variación de brillo/contraste/saturación |
| Desbalance | Pérdida de entropía cruzada con pesos inversos a la frecuencia de cada clase |
| Entrenamiento | 12 épocas, lote 32, AdamW. Épocas 1–6: solo la cabeza (lr 1e-3). Épocas 7–12: ajuste fino de los últimos 4 bloques (lr 1e-4) |
| Hardware | CPU Intel Core (8 hilos), sin GPU — ≈ 45 minutos |
| Exportación | ONNX opset 18, un solo archivo de 6,4 MB; salidas: `logits` y `embedding` normalizado |
| Registro de experimentos | MLflow (`ai-service/mlruns/`, ver con `mlflow ui`) |

## Curva de entrenamiento (exactitud en validación)

| Época | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Exactitud | 72,9 % | 78,3 % | 82,1 % | 83,3 % | 83,4 % | 82,0 % | 87,2 % | 88,9 % | 88,3 % | 89,4 % | 89,7 % | 90,5 % |

La primera fase se estanca alrededor del 83 %; al descongelar las últimas capas (época 7) el modelo
gana casi 4 puntos de inmediato y sigue mejorando hasta el 90,5 %.

## Resultados en el conjunto de prueba (2 429 imágenes no vistas)

| Métrica | Valor |
|---|---|
| **Exactitud (accuracy)** | **90,8 %** |
| Precisión (promedio macro) | 85,6 % |
| Recall (promedio macro) | 87,3 % |
| F1 (promedio macro) | 86,2 % |
| F1 (promedio ponderado) | 90,8 % |
| Línea base: heurística de silueta y color (mismo conjunto de prueba) | 13,4 % |
| Modelo ONNX a través del servicio de IA (mismo conjunto) | 90,8 % — igual que en PyTorch: la exportación y el preprocesamiento son consistentes |

Por clase:

| Clase | Precisión | Recall | F1 | Imágenes de prueba |
|---|---|---|---|---|
| sandalia | 0,98 | 1,00 | 0,99 | 209 |
| cinturón | 0,98 | 0,99 | 0,99 | 121 |
| medias | 0,97 | 0,98 | 0,98 | 107 |
| bolso | 0,98 | 0,96 | 0,97 | 233 |
| ropa interior | 0,98 | 0,96 | 0,97 | 205 |
| tenis | 0,99 | 0,95 | 0,97 | 219 |
| gorra | 0,92 | 0,97 | 0,95 | 36 |
| zapato | 0,90 | 0,96 | 0,93 | 100 |
| short | 0,90 | 0,94 | 0,92 | 88 |
| camisa | 0,88 | 0,95 | 0,91 | 221 |
| jean | 0,89 | 0,90 | 0,89 | 80 |
| pantalón | 0,97 | 0,81 | 0,88 | 77 |
| camiseta | 0,93 | 0,83 | 0,87 | 236 |
| pantaloneta deportiva | 0,77 | 0,96 | 0,85 | 48 |
| vestido | 0,74 | 0,93 | 0,83 | 72 |
| top | 0,84 | 0,80 | 0,82 | 235 |
| saco | 0,70 | 0,73 | 0,71 | 51 |
| falda | 0,61 | 0,65 | 0,63 | 17 |
| chaqueta | 0,56 | 0,65 | 0,60 | 37 |
| sudadera | 0,62 | 0,57 | 0,59 | 37 |

Matriz de confusión: [`matriz_confusion.png`](matriz_confusion.png). Reporte completo: [`metricas.json`](metricas.json).

## Errores frecuentes

Los errores se concentran entre prendas que se parecen visualmente, no entre categorías lejanas:

- **camiseta → top** (21 casos) y **top → vestido** (19), **top → camiseta** (10): en el dataset "Tops"
  son prendas superiores femeninas muy parecidas a camisetas, y algunos tops largos parecen vestidos.
- **tenis → zapato** (11): calzado casual oscuro sin marcas deportivas.
- **sudadera ↔ chaqueta ↔ saco**: las tres son prendas de abrigo con mangas largas; además son clases
  pequeñas (37–51 imágenes de prueba).
- **pantalón → jean / pantaloneta deportiva** (7 y 7): pantalones azules o de sudadera.

Ninguna confusión es grave para el usuario: la app muestra la sugerencia con su confianza y alternativas,
y siempre permite corregirla (RF-08).

## Sesgos y limitaciones

1. **Fotos de catálogo vs. fotos reales.** El dataset tiene fotos de estudio con fondo blanco, buena luz
   y la prenda centrada. Las fotos tomadas con el celular (ropa colgada, sobre la cama, con sombras) son
   distintas; se espera una exactitud menor. Mitigación: remoción de fondo antes de clasificar, aumento
   de datos y la tabla `correcciones_ia`, que guarda cada corrección del usuario para reentrenar con fotos
   reales (fine-tuning con fotos propias, sección 13).
2. **Sesgo de mercado y género.** Las imágenes vienen de una tienda india (Myntra): estilos, tallas y
   modelos no representan necesariamente la ropa en Colombia; "top", "falda" y "vestido" son casi solo
   ropa femenina y "camisa" mayormente masculina.
3. **Clases pequeñas.** Chaqueta, sudadera, saco y falda tienen pocas imágenes y el F1 más bajo (≈ 0,6).
4. **Categorías sin modelo.** blazer, enterizo, blusa, abrigo, bota, vestido de baño, ropa térmica y las
   variantes deportivas de medias y ropa interior no tienen datos de entrenamiento: el usuario las elige
   manualmente.
5. **Imágenes pequeñas.** La versión *small* del dataset trae imágenes de 60×80 px que se escalan a 224;
   la versión completa (≈ 25 GB) daría más detalle (estampados, texturas).

## Reproducir

Ver [`ai-service/models/README.md`](../../ai-service/models/README.md).

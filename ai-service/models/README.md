# Modelos

Coloque aquí el clasificador entrenado para que el servicio lo use automáticamente:

- `clasificador.onnx` — exportado por `training/train_classifier.py`
- `clasificador.clases.json` — lista de slugs de categoría en el orden de las salidas

Si no existen, el servicio usa la heurística de silueta y color (`metodo_clasificacion: "heuristico"`).
Para usar el modelo ONNX instale `onnxruntime` (construya la imagen con `--build-arg CON_EXTRAS=1`).

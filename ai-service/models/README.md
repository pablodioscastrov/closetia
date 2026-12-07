# Modelos

- `clasificador.onnx` — MobileNetV3-Small entrenado con `training/train_classifier.py` (un solo archivo, ~6 MB)
- `clasificador.clases.json` — slugs de categoría en el orden de las salidas del modelo

El servicio los carga al iniciar (`GET /salud` muestra `"clasificador": "onnx"`). Si se borran, vuelve a
la heurística de silueta y color (`"heuristico"`).

## Reentrenar

```bash
cd ai-service
python -m venv .venv && .venv/bin/pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r requirements.txt -r training/requirements-train.txt
# Dataset: https://www.kaggle.com/datasets/paramaggarwal/fashion-product-images-small -> training/dataset/
.venv/bin/python training/preparar_fashion_product_images.py --csv training/dataset/styles.csv \
    --imagenes training/dataset/images --salida training/datos
.venv/bin/python training/train_classifier.py --datos training/datos --epocas 12
```

Métricas y matriz de confusión: `training/salidas/` (también en MLflow: `mlflow ui` en la carpeta `ai-service`).

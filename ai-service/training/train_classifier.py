"""Entrenamiento del clasificador de prendas con transfer learning (sección 7.1).

Modelo: MobileNetV3-Small preentrenado en ImageNet (ligero, apto para móvil).
Dataset: Fashion Product Images (Kaggle) u otro con una carpeta por clase:

    datos/
      camiseta/ img1.jpg ...
      jean/ ...
      tenis/ ...

Las carpetas deben usar los slugs de categoría del backend (ver backend/app/seed.py).
Use `preparar_fashion_product_images.py` para convertir el CSV de Kaggle a esta estructura.

Ejemplo:
    pip install -r training/requirements-train.txt
    python training/train_classifier.py --datos ./datos --epocas 10

Salida:
    models/clasificador.onnx           (logits + embedding de la penúltima capa)
    models/clasificador.clases.json
    training/salidas/metricas.json y matriz_confusion.png
Registra parámetros y métricas en MLflow (carpeta mlruns/) si está instalado.
"""

import argparse
import json
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, random_split
from torchvision import datasets, models, transforms

RAIZ = Path(__file__).resolve().parents[1]


class CuadradoBlanco:
    """Rellena con blanco hasta un cuadrado sin deformar ni recortar la prenda.

    Debe coincidir con `_preprocesar` de app/vision/clasificador.py, que hace lo mismo en inferencia.
    """

    def __call__(self, img):
        from PIL import Image

        img = img.convert("RGB")
        lado = max(img.size)
        fondo = Image.new("RGB", (lado, lado), (255, 255, 255))
        fondo.paste(img, ((lado - img.width) // 2, (lado - img.height) // 2))
        return fondo


class ConEmbedding(nn.Module):
    """Devuelve (logits, embedding) para que el servicio pueda usar ambos."""

    def __init__(self, base: nn.Module):
        super().__init__()
        self.features, self.pool = base.features, base.avgpool
        self.cabeza = base.classifier

    def forward(self, x):
        x = torch.flatten(self.pool(self.features(x)), 1)
        emb = self.cabeza[:-1](x)
        return self.cabeza[-1](emb), nn.functional.normalize(emb, dim=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", required=True)
    ap.add_argument("--epocas", type=int, default=10)
    ap.add_argument("--lote", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-3)
    args = ap.parse_args()

    entrada = transforms.Compose(
        [
            CuadradoBlanco(),
            transforms.RandomResizedCrop(224, scale=(0.75, 1.0), ratio=(0.9, 1.1)),
            transforms.RandomHorizontalFlip(),
            transforms.ColorJitter(0.2, 0.2, 0.1),  # aumento de datos para fotos reales
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )
    prueba_t = transforms.Compose(
        [
            CuadradoBlanco(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )
    completo = datasets.ImageFolder(args.datos, transform=entrada)
    clases = completo.classes
    n_val = int(len(completo) * 0.15)
    n_test = int(len(completo) * 0.15)
    entren, val, prueba = random_split(
        completo, [len(completo) - n_val - n_test, n_val, n_test], generator=torch.Generator().manual_seed(42)
    )
    val.dataset = prueba.dataset = datasets.ImageFolder(args.datos, transform=prueba_t)

    dispositivo = "cuda" if torch.cuda.is_available() else "cpu"
    base = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.DEFAULT)
    for p in base.features.parameters():
        p.requires_grad = False  # fase 1: solo la cabeza
    base.classifier[-1] = nn.Linear(base.classifier[-1].in_features, len(clases))
    modelo = ConEmbedding(base).to(dispositivo)

    opt = torch.optim.AdamW(filter(lambda p: p.requires_grad, modelo.parameters()), lr=args.lr)
    # Pesos inversos a la frecuencia: el dataset está desbalanceado (de ~130 a 1500 imágenes por clase).
    conteos = torch.bincount(torch.tensor([completo.targets[i] for i in entren.indices]), minlength=len(clases))
    pesos = (conteos.sum() / (len(clases) * conteos.clamp(min=1))).float().to(dispositivo)
    perdida = nn.CrossEntropyLoss(weight=pesos)
    cargar = lambda ds, s: DataLoader(ds, batch_size=args.lote, shuffle=s, num_workers=2)  # noqa: E731

    try:
        import mlflow

        mlflow.start_run(run_name="clasificador-mobilenetv3")
        mlflow.log_params(vars(args) | {"clases": len(clases)})
    except ImportError:
        mlflow = None

    for epoca in range(args.epocas):
        if epoca == args.epocas // 2:  # fase 2: fine-tuning de las últimas capas
            for p in base.features[-4:].parameters():
                p.requires_grad = True
            opt = torch.optim.AdamW(filter(lambda p: p.requires_grad, modelo.parameters()), lr=args.lr / 10)
        modelo.train()
        for x, y in cargar(entren, True):
            x, y = x.to(dispositivo), y.to(dispositivo)
            opt.zero_grad()
            logits, _ = modelo(x)
            loss = perdida(logits, y)
            loss.backward()
            opt.step()
        acc = evaluar(modelo, cargar(val, False), dispositivo)[0]
        print(f"época {epoca + 1}: pérdida={loss.item():.3f} exactitud_val={acc:.3f}")
        if mlflow:
            mlflow.log_metric("exactitud_val", acc, step=epoca)

    acc, y_true, y_pred = evaluar(modelo, cargar(prueba, False), dispositivo)
    guardar_metricas(y_true, y_pred, clases, mlflow)

    modelo.eval().cpu()
    destino = RAIZ / "models"
    destino.mkdir(exist_ok=True)
    torch.onnx.export(
        modelo,
        torch.randn(1, 3, 224, 224),
        destino / "clasificador.onnx",
        input_names=["imagen"],
        output_names=["logits", "embedding"],
        dynamic_axes={"imagen": {0: "lote"}},
        opset_version=18,  # versión nativa del exportador de PyTorch 2.x (bajarla falla)
    )
    # Un solo archivo (sin .onnx.data aparte) para copiarlo y desplegarlo fácilmente (~6 MB).
    import onnx

    ruta_onnx = destino / "clasificador.onnx"
    onnx.save_model(onnx.load(str(ruta_onnx)), str(ruta_onnx), save_as_external_data=False)
    ruta_onnx.with_suffix(".onnx.data").unlink(missing_ok=True)
    (destino / "clasificador.clases.json").write_text(json.dumps(clases, ensure_ascii=False))
    print("Modelo exportado en", destino)


@torch.no_grad()
def evaluar(modelo, cargador, dispositivo):
    modelo.eval()
    y_true, y_pred = [], []
    for x, y in cargador:
        logits, _ = modelo(x.to(dispositivo))
        y_pred += logits.argmax(1).cpu().tolist()
        y_true += y.tolist()
    acc = sum(a == b for a, b in zip(y_true, y_pred)) / max(1, len(y_true))
    return acc, y_true, y_pred


def guardar_metricas(y_true, y_pred, clases, mlflow):
    """Sección 7.4: accuracy, precisión, recall, F1 y matriz de confusión."""
    import matplotlib.pyplot as plt
    from sklearn.metrics import ConfusionMatrixDisplay, classification_report

    salida = Path(__file__).parent / "salidas"
    salida.mkdir(exist_ok=True)
    reporte = classification_report(
        y_true, y_pred, labels=list(range(len(clases))), target_names=clases, output_dict=True, zero_division=0
    )
    (salida / "metricas.json").write_text(json.dumps(reporte, indent=2, ensure_ascii=False))
    fig, ax = plt.subplots(figsize=(10, 10))
    ConfusionMatrixDisplay.from_predictions(y_true, y_pred, display_labels=clases, ax=ax, xticks_rotation=90)
    fig.tight_layout()
    fig.savefig(salida / "matriz_confusion.png", dpi=120)
    print(json.dumps({k: reporte[k] for k in ("accuracy", "macro avg", "weighted avg")}, indent=2))
    if mlflow:
        mlflow.log_metric("exactitud_prueba", reporte["accuracy"])
        mlflow.log_metric("f1_macro", reporte["macro avg"]["f1-score"])
        mlflow.log_artifacts(str(salida))
        mlflow.end_run()


if __name__ == "__main__":
    main()

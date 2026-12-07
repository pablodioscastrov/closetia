"""Carga un usuario de demostración con prendas, fotos sintéticas, usos, outfits y un viaje,
y prueba de extremo a extremo los flujos principales contra la API real.

Uso:
    python scripts/cargar_demo.py                # API en http://localhost:8000
    API_URL=https://mi-api.com python scripts/cargar_demo.py

Usuario creado: demo@closetia.co / Demo12345
"""
import io
import os
import sys
import time
from datetime import date, timedelta

import httpx
from PIL import Image, ImageDraw

API = os.getenv("API_URL", "http://localhost:8000").rstrip("/") + "/api/v1"
CORREO, CLAVE = "demo@closetia.co", "Demo12345"


def foto(forma: str, color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (480, 480), (236, 233, 228))
    d = ImageDraw.Draw(img)
    if forma == "superior":
        d.rectangle([150, 110, 330, 400], fill=color)
        d.polygon([(150, 110), (70, 170), (100, 220), (150, 190)], fill=color)
        d.polygon([(330, 110), (410, 170), (380, 220), (330, 190)], fill=color)
    elif forma == "inferior":
        d.rectangle([170, 50, 310, 110], fill=color)
        d.rectangle([170, 110, 235, 440], fill=color)
        d.rectangle([245, 110, 310, 440], fill=color)
    elif forma == "calzado":
        d.rounded_rectangle([60, 220, 420, 320], 40, fill=color)
        d.rectangle([60, 300, 420, 330], fill=(250, 250, 250))
    else:
        d.ellipse([140, 140, 340, 340], fill=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


PRENDAS = [
    ("Camiseta blanca básica", "camiseta", "superior", (245, 245, 245), 35000),
    ("Camiseta negra", "camiseta", "superior", (25, 25, 25), 35000),
    ("Camisa azul claro", "camisa", "superior", (140, 185, 225), 90000),
    ("Camiseta roja estampada", "camiseta", "superior", (190, 35, 45), 45000),
    ("Camiseta deportiva verde", "camiseta-deportiva", "superior", (40, 200, 90), 60000),
    ("Saco gris", "saco", "superior", (125, 125, 125), 110000),
    ("Jean azul", "jean", "inferior", (75, 105, 150), 150000),
    ("Pantalón negro", "pantalon", "inferior", (30, 30, 35), 130000),
    ("Pantalón beige", "pantalon", "inferior", (215, 195, 160), 120000),
    ("Pantaloneta deportiva", "pantaloneta-deportiva", "inferior", (30, 30, 30), 50000),
    ("Tenis blancos", "tenis", "calzado", (245, 245, 245), 250000),
    ("Zapatos café", "zapato", "calzado", (105, 65, 40), 280000),
    ("Medias blancas", "medias", "otro", (245, 245, 245), 15000),
    ("Bóxer negro", "ropa-interior", "otro", (25, 25, 25), 20000),
]


def main() -> int:
    c = httpx.Client(timeout=60)
    r = c.post(f"{API}/auth/registro", json={"correo": CORREO, "contrasena": CLAVE, "nombre": "Usuario Demo",
                                             "ciudad": "Armenia", "acepta_tratamiento_datos": True})
    if r.status_code == 409:
        r = c.post(f"{API}/auth/login", json={"correo": CORREO, "contrasena": CLAVE})
        r.raise_for_status()
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        print("El usuario demo ya existía; se eliminará y se creará de nuevo.")
        c.delete(f"{API}/usuarios/me").raise_for_status()
        r = c.post(f"{API}/auth/registro", json={"correo": CORREO, "contrasena": CLAVE, "nombre": "Usuario Demo",
                                                 "ciudad": "Armenia", "acepta_tratamiento_datos": True})
    r.raise_for_status()
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    cats = {x["slug"]: x for x in c.get(f"{API}/categorias").json()}

    # 1. Análisis con IA de una foto (RF-08)
    a = c.post(f"{API}/prendas/analizar", files={"archivo": ("t.jpg", foto("calzado", (240, 240, 240)), "image/jpeg")})
    print("Análisis IA ->", a.status_code, a.json().get("categoria_sugerida"), a.json().get("color_principal"))

    ids = {}
    for nombre, slug, forma, color, precio in PRENDAS:
        p = c.post(f"{API}/prendas", json={"nombre": nombre, "categoria_id": cats[slug]["id"], "precio": precio})
        p.raise_for_status()
        pid = p.json()["id"]
        ids[nombre] = pid
        angulos = cats[slug]["angulos_requeridos"][:2]
        for ang in angulos:
            c.post(f"{API}/prendas/{pid}/imagenes", data={"angulo": ang},
                   files={"archivo": ("f.jpg", foto(forma, color), "image/jpeg")}).raise_for_status()
    print(f"Prendas creadas: {len(ids)}")
    time.sleep(1)
    det = c.get(f"{API}/prendas/{ids['Camiseta roja estampada']}").json()
    print("Color detectado en segundo plano (camiseta roja):", det["color_principal"], det["color_hex"])

    # 2. Historial de uso y outfit manual
    hoy = date.today()
    for d, nombres in ((10, ["Camiseta blanca básica", "Jean azul", "Tenis blancos"]),
                       (5, ["Camiseta negra", "Jean azul", "Tenis blancos"]),
                       (2, ["Camisa azul claro", "Pantalón beige", "Zapatos café"])):
        c.post(f"{API}/usos", json={"fecha": (hoy - timedelta(days=d)).isoformat(),
                                    "prendas_ids": [ids[n] for n in nombres]}).raise_for_status()
    o = c.post(f"{API}/outfits", json={"nombre": "Oficina", "ocasion": "trabajo", "items": [
        {"prenda_id": ids["Camisa azul claro"]}, {"prenda_id": ids["Pantalón negro"]}, {"prenda_id": ids["Zapatos café"]}]})
    o.raise_for_status()

    # 3. Recomendaciones (RF-23 a RF-27)
    for ocasion, temp in (("casual", 22), ("trabajo", 14), ("deporte", 24)):
        r = c.post(f"{API}/recomendaciones/outfits", json={"ocasion": ocasion, "temperatura": temp, "cantidad": 2})
        r.raise_for_status()
        nombres = {v: k for k, v in ids.items()}
        for rec in r.json()["recomendaciones"]:
            print(f"[{ocasion} {temp}°C] {[nombres[i] for i in rec['prendas_ids']]} -> {rec['explicacion'][0]}")
        rec_id = r.json()["recomendaciones"][0]["id"]
        c.post(f"{API}/recomendaciones/{rec_id}/feedback", json={"valoracion": 1}).raise_for_status()
    combina = c.get(f"{API}/recomendaciones/combina/{ids['Jean azul']}").json()
    print("Qué combina con el jean:", [nombres[s["prenda_id"]] for s in combina["sugerencias"][:4]])

    # 4. Viaje con maleta cápsula (RF-37 a RF-46)
    inicio = hoy + timedelta(days=5)
    v = c.post(f"{API}/viajes", json={"nombre": "Fin de semana en Bogotá", "destino": "Bogotá", "tipo": "ciudad",
                                      "fecha_inicio": inicio.isoformat(), "fecha_fin": (inicio + timedelta(days=3)).isoformat(),
                                      "actividades": ["museos", "cena"], "modo": "mixto"})
    v.raise_for_status()
    vid = v.json()["id"]
    c.put(f"{API}/viajes/{vid}/prendas", json={"prendas": [{"prenda_id": ids["Jean azul"], "fija": True}]}).raise_for_status()
    m = c.post(f"{API}/viajes/{vid}/maleta/recomendar")
    m.raise_for_status()
    rec = m.json()["clima_resumen"]["ultima_recomendacion"]
    print("Maleta IA:", [nombres[p["prenda_id"]] for p in m.json()["prendas"]])
    print(f"  outfits posibles: {rec['outfits_posibles']}, versatilidad: {rec['versatilidad']}, huérfanas: {rec['huerfanas']}")
    ev = c.get(f"{API}/viajes/{vid}/outfits-posibles").json()
    print("Evaluación manual de la maleta: outfits posibles =", ev["outfits_posibles"])
    est = c.get(f"{API}/estadisticas/closet").json()
    print("Estadísticas: más usada =", est["mas_usadas"][0]["nombre"], "| total prendas =", est["total_prendas"])
    print(f"\nListo. Inicia sesión en la app con {CORREO} / {CLAVE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

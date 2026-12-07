from datetime import date, timedelta

from tests.conftest import foto_jpeg, registrar

API = "/api/v1"


def _cat(cliente, slug):
    return next(c for c in cliente.get(f"{API}/categorias").json() if c["slug"] == slug)


def _usos(cliente, auth):
    return {e["slug"]: e["id"] for e in cliente.get(f"{API}/etiquetas-uso", headers=auth).json()}


def _prenda(cliente, auth, nombre, slug, color=None, **extra):
    datos = {"nombre": nombre, "categoria_id": _cat(cliente, slug)["id"], **extra}
    if color:
        datos["color_hex"], datos["color_principal"] = color
    r = cliente.post(f"{API}/prendas", json=datos, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


# ---------- Autenticación (RF-01 a RF-04) ----------
def test_registro_login_refresh_logout(cliente):
    auth = registrar(cliente)
    assert (
        cliente.post(
            f"{API}/auth/registro",
            json={
                "correo": "ana@example.com",
                "contrasena": "Clave1234",
                "nombre": "A",
                "acepta_tratamiento_datos": True,
            },
        ).status_code
        == 409
    )
    r = cliente.post(f"{API}/auth/login", json={"correo": "ANA@example.com", "contrasena": "Clave1234"})
    assert r.status_code == 200
    refresh = r.json()["refresh_token"]
    assert cliente.post(f"{API}/auth/refresh", json={"refresh_token": refresh}).status_code == 200
    assert (
        cliente.post(f"{API}/auth/login", json={"correo": "ana@example.com", "contrasena": "mala123x"}).status_code
        == 401
    )
    assert cliente.post(f"{API}/auth/logout", headers=auth).status_code == 204
    assert cliente.get(f"{API}/usuarios/me", headers=auth).status_code == 401
    assert cliente.post(f"{API}/auth/refresh", json={"refresh_token": refresh}).status_code == 401


def test_registro_exige_consentimiento_y_clave_segura(cliente):
    base = {"correo": "b@example.com", "nombre": "B"}
    assert (
        cliente.post(
            f"{API}/auth/registro", json={**base, "contrasena": "Clave1234", "acepta_tratamiento_datos": False}
        ).status_code
        == 422
    )
    assert (
        cliente.post(
            f"{API}/auth/registro", json={**base, "contrasena": "12345678", "acepta_tratamiento_datos": True}
        ).status_code
        == 422
    )


def test_perfil(cliente, auth):
    r = cliente.patch(
        f"{API}/usuarios/me", json={"ciudad": "Bogotá", "preferencias": {"estilo": "casual"}}, headers=auth
    )
    assert r.json()["ciudad"] == "Bogotá" and r.json()["preferencias"]["estilo"] == "casual"
    assert cliente.get(f"{API}/usuarios/me").status_code == 401


# ---------- Prendas (RF-05 a RF-13, RF-31 a RF-35) ----------
def test_crud_prenda_y_usos_por_defecto(cliente, auth):
    p = _prenda(cliente, auth, "Tenis blancos", "tenis", ("#f5f5f5", "blanco"), precio=200000)
    assert {e["slug"] for e in p["etiquetas_uso"]} == {"deportivo", "diario"}
    assert "suela" in p["angulos_faltantes"]
    r = cliente.patch(f"{API}/prendas/{p['id']}", json={"estado": "lavanderia", "favorita": True}, headers=auth)
    assert r.json()["estado"] == "lavanderia" and r.json()["favorita"]
    assert cliente.delete(f"{API}/prendas/{p['id']}", headers=auth).status_code == 204
    assert cliente.get(f"{API}/prendas/{p['id']}", headers=auth).status_code == 404


def test_prendas_aisladas_entre_usuarios(cliente, auth):
    p = _prenda(cliente, auth, "Jean", "jean")
    otro = registrar(cliente, "otro@example.com")
    assert cliente.get(f"{API}/prendas/{p['id']}", headers=otro).status_code == 404
    assert cliente.get(f"{API}/prendas", headers=otro).json()["total"] == 0


def test_filtros_combinados_y_lote(cliente, auth):
    usos = _usos(cliente, auth)
    gym = _prenda(cliente, auth, "Camiseta dry fit", "camiseta", etiquetas_uso_ids=[usos["deportivo"]])
    _prenda(cliente, auth, "Camiseta negra", "camiseta", ("#141414", "negro"))
    _prenda(cliente, auth, "Jean azul", "jean", ("#506e96", "azul denim"))
    r = cliente.get(f"{API}/prendas", params={"grupo": "superior", "uso_id": usos["deportivo"]}, headers=auth).json()
    assert r["total"] == 1 and r["items"][0]["id"] == gym["id"]
    assert cliente.get(f"{API}/prendas", params={"q": "negra"}, headers=auth).json()["total"] == 1
    assert cliente.get(f"{API}/prendas", params={"color": "denim"}, headers=auth).json()["total"] == 1
    r = cliente.patch(
        f"{API}/prendas/lote/usos",
        json={"prendas_ids": [gym["id"]], "agregar": [usos["salir"]], "quitar": [usos["deportivo"]]},
        headers=auth,
    )
    assert r.json()["actualizadas"] == 1
    assert [e["slug"] for e in cliente.get(f"{API}/prendas/{gym['id']}", headers=auth).json()["etiquetas_uso"]] == [
        "salir"
    ]


def test_usos_personalizados(cliente, auth):
    r = cliente.post(f"{API}/etiquetas-uso", json={"nombre": "Senderismo"}, headers=auth)
    assert r.status_code == 201 and r.json()["slug"] == "senderismo"
    assert cliente.post(f"{API}/etiquetas-uso", json={"nombre": "senderismo"}, headers=auth).status_code == 409
    otro = registrar(cliente, "o@example.com")
    assert all(e["slug"] != "senderismo" for e in cliente.get(f"{API}/etiquetas-uso", headers=otro).json())


def test_imagenes_por_angulo(cliente, auth, ia_falsa):
    p = _prenda(cliente, auth, "Camiseta roja", "camiseta")
    r = cliente.post(
        f"{API}/prendas/{p['id']}/imagenes",
        data={"angulo": "frente"},
        files={"archivo": ("f.jpg", foto_jpeg(), "image/jpeg")},
        headers=auth,
    )
    assert r.status_code == 201, r.text
    img_id = r.json()["id"]
    detalle = cliente.get(f"{API}/prendas/{p['id']}", headers=auth).json()
    # La tarea en segundo plano ya corrió (TestClient la ejecuta al terminar la respuesta)
    assert detalle["color_principal"] == "rojo" and detalle["imagenes"][0]["analizada"]
    assert "frente" not in detalle["angulos_faltantes"]
    r = cliente.get(f"{API}/imagenes/{img_id}", params={"variante": "original"}, headers=auth)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    otro = registrar(cliente, "x@example.com")
    assert cliente.get(f"{API}/imagenes/{img_id}", headers=otro).status_code == 404
    # Reemplazar el mismo ángulo no duplica
    cliente.post(
        f"{API}/prendas/{p['id']}/imagenes",
        data={"angulo": "frente"},
        files={"archivo": ("f.jpg", foto_jpeg(), "image/jpeg")},
        headers=auth,
    )
    assert len(cliente.get(f"{API}/prendas/{p['id']}", headers=auth).json()["imagenes"]) == 1


def test_imagen_invalida(cliente, auth):
    p = _prenda(cliente, auth, "X", "camiseta")
    r = cliente.post(
        f"{API}/prendas/{p['id']}/imagenes",
        data={"angulo": "frente"},
        files={"archivo": ("x.jpg", b"<?php echo 1; ?>", "image/jpeg")},
        headers=auth,
    )
    assert r.status_code == 400
    r = cliente.post(
        f"{API}/prendas/{p['id']}/imagenes",
        data={"angulo": "techo"},
        files={"archivo": ("x.jpg", foto_jpeg(), "image/jpeg")},
        headers=auth,
    )
    assert r.status_code == 422


def test_analizar_con_y_sin_ia(cliente, auth, ia_falsa):
    r = cliente.post(f"{API}/prendas/analizar", files={"archivo": ("f.jpg", foto_jpeg(), "image/jpeg")}, headers=auth)
    assert r.status_code == 200
    assert r.json()["categoria_sugerida"]["slug"] == "camiseta"
    assert r.json()["usos_sugeridos"][0]["slug"] == "diario"


def test_analizar_ia_caida(cliente, auth):
    r = cliente.post(f"{API}/prendas/analizar", files={"archivo": ("f.jpg", foto_jpeg(), "image/jpeg")}, headers=auth)
    assert r.status_code == 503


# ---------- Outfits e historial (RF-14 a RF-21) ----------
def test_outfits_usos_y_estadisticas(cliente, auth):
    c = _prenda(cliente, auth, "Camiseta", "camiseta", precio=40000)
    j = _prenda(cliente, auth, "Jean", "jean", precio=120000)
    t = _prenda(cliente, auth, "Tenis", "tenis")
    o = cliente.post(
        f"{API}/outfits",
        json={
            "nombre": "Diario",
            "ocasion": "casual",
            "items": [{"prenda_id": c["id"], "x": 0.5, "y": 0.2}, {"prenda_id": j["id"]}, {"prenda_id": t["id"]}],
        },
        headers=auth,
    )
    assert o.status_code == 201, o.text
    oid = o.json()["id"]
    assert cliente.post(f"{API}/outfits/{oid}/usar", json={}, headers=auth).status_code == 201
    ayer = (date.today() - timedelta(days=1)).isoformat()
    assert cliente.post(f"{API}/usos", json={"fecha": ayer, "prendas_ids": [c["id"]]}, headers=auth).status_code == 201
    det = cliente.get(f"{API}/prendas/{c['id']}", headers=auth).json()
    assert det["veces_usada"] == 2 and det["ultimo_uso"] == date.today().isoformat()
    assert len(cliente.get(f"{API}/prendas/{c['id']}/historial", headers=auth).json()) == 2
    est = cliente.get(f"{API}/estadisticas/closet", headers=auth).json()
    assert est["mas_usadas"][0]["id"] == c["id"]
    assert est["costo_por_uso"][0]["costo_por_uso"] == 20000
    manana = (date.today() + timedelta(days=1)).isoformat()
    assert (
        cliente.post(f"{API}/planificaciones", json={"fecha": manana, "outfit_id": oid}, headers=auth).status_code
        == 201
    )
    orden = cliente.get(f"{API}/prendas", params={"orden": "mas_usadas"}, headers=auth).json()["items"]
    assert orden[0]["id"] == c["id"]


def test_outfit_con_prenda_ajena(cliente, auth):
    otro = registrar(cliente, "z@example.com")
    ajena = _prenda(cliente, otro, "Ajena", "camiseta")
    r = cliente.post(f"{API}/outfits", json={"nombre": "x", "items": [{"prenda_id": ajena["id"]}]}, headers=auth)
    assert r.status_code == 400


# ---------- Recomendaciones (RF-22 a RF-27) ----------
def test_recomendaciones_feedback_y_guardar(cliente, auth, ia_falsa):
    for n, s in (("Camiseta", "camiseta"), ("Jean", "jean"), ("Tenis", "tenis")):
        _prenda(cliente, auth, n, s)
    r = cliente.post(f"{API}/recomendaciones/outfits", json={"ocasion": "casual", "usar_clima": False}, headers=auth)
    assert r.status_code == 200, r.text
    rec = r.json()["recomendaciones"][0]
    assert len(rec["prendas_ids"]) == 3
    assert (
        cliente.post(f"{API}/recomendaciones/{rec['id']}/feedback", json={"valoracion": 1}, headers=auth).status_code
        == 201
    )
    o = cliente.post(f"{API}/recomendaciones/{rec['id']}/guardar", json={"nombre": "IA"}, headers=auth)
    assert o.status_code == 201 and o.json()["origen"] == "ia"


def test_recomendaciones_contingencia_sin_ia(cliente, auth):
    for n, s in (("Camiseta", "camiseta"), ("Jean", "jean"), ("Tenis", "tenis")):
        _prenda(cliente, auth, n, s)
    r = cliente.post(f"{API}/recomendaciones/outfits", json={"usar_clima": False}, headers=auth)
    assert r.status_code == 200
    assert r.json()["recomendaciones"][0]["motor"] == "contingencia"


def test_recomendaciones_excluyen_lavanderia(cliente, auth, ia_falsa):
    a = _prenda(cliente, auth, "Camiseta", "camiseta")
    _prenda(cliente, auth, "Jean", "jean")
    cliente.patch(f"{API}/prendas/{a['id']}", json={"estado": "lavanderia"}, headers=auth)
    r = cliente.post(f"{API}/recomendaciones/outfits", json={"usar_clima": False}, headers=auth)
    assert all(a["id"] not in x["prendas_ids"] for x in r.json()["recomendaciones"])


# ---------- Viajes (RF-37 a RF-47) ----------
def test_flujo_viaje(cliente, auth, ia_falsa):
    c = _prenda(cliente, auth, "Camiseta", "camiseta")
    j = _prenda(cliente, auth, "Jean", "jean")
    t = _prenda(cliente, auth, "Tenis", "tenis")
    inicio = date.today() + timedelta(days=10)
    r = cliente.post(
        f"{API}/viajes",
        json={
            "nombre": "Cartagena",
            "destino": "Cartagena",
            "tipo": "playa",
            "fecha_inicio": inicio.isoformat(),
            "fecha_fin": (inicio + timedelta(days=4)).isoformat(),
            "actividades": ["playa", "correr"],
            "modo": "mixto",
        },
        headers=auth,
    )
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["dias"] == 5 and v["noches"] == 4
    claves = {x["clave"]: x["cantidad"] for x in v["cantidades"]}
    assert claves["interior"] == 6 and claves["calzado"] == 3  # 2 + 1 por actividad deportiva
    vid = v["id"]
    r = cliente.put(
        f"{API}/viajes/{vid}/prendas", json={"prendas": [{"prenda_id": c["id"], "fija": True}]}, headers=auth
    )
    assert r.json()["prendas"][0]["fija"]
    r = cliente.post(f"{API}/viajes/{vid}/maleta/recomendar", headers=auth)
    assert r.status_code == 200, r.text
    assert {p["prenda_id"] for p in r.json()["prendas"]} == {c["id"], j["id"], t["id"]}
    assert cliente.get(f"{API}/viajes/{vid}/outfits-posibles", headers=auth).json()["outfits_posibles"] == 1
    r = cliente.put(
        f"{API}/viajes/{vid}/outfits",
        json={
            "outfits": [
                {"fecha": inicio.isoformat(), "momento_del_dia": "manana", "prendas_ids": [c["id"], j["id"], t["id"]]}
            ]
        },
        headers=auth,
    )
    assert r.status_code == 200
    fuera = cliente.put(
        f"{API}/viajes/{vid}/outfits",
        json={"outfits": [{"fecha": (inicio - timedelta(days=1)).isoformat(), "prendas_ids": [c["id"]]}]},
        headers=auth,
    )
    assert fuera.status_code == 422
    r = cliente.patch(
        f"{API}/viajes/{vid}/empaque",
        json={"prendas": {str(c["id"]): True}, "accesorios": [{"nombre": "Bloqueador"}]},
        headers=auth,
    )
    assert r.json()["accesorios"][0]["nombre"] == "Bloqueador"
    # RF-47: exportar lista de empaque y outfits a PDF
    pdf = cliente.get(f"{API}/viajes/{vid}/exportar.pdf", headers=auth)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    assert cliente.get(f"{API}/viajes/{vid}/exportar.pdf").status_code == 401
    assert cliente.post(f"{API}/viajes/{vid}/duplicar", headers=auth).status_code == 201
    r = cliente.post(f"{API}/viajes/{vid}/finalizar", json={}, headers=auth)
    assert r.json()["estado"] == "finalizado"
    assert cliente.get(f"{API}/prendas/{c['id']}", headers=auth).json()["veces_usada"] == 1
    assert cliente.post(f"{API}/viajes/{vid}/finalizar", json={}, headers=auth).status_code == 409


def test_viaje_fechas_invalidas(cliente, auth):
    r = cliente.post(
        f"{API}/viajes",
        json={"nombre": "x", "destino": "y", "fecha_inicio": "2027-01-10", "fecha_fin": "2027-01-05"},
        headers=auth,
    )
    assert r.status_code == 422


def test_eliminar_cuenta_borra_todo(cliente, auth, ia_falsa):
    import os
    import shutil
    from pathlib import Path

    raiz = Path(os.environ["STORAGE_DIR"])
    shutil.rmtree(raiz, ignore_errors=True)
    raiz.mkdir()
    p = _prenda(cliente, auth, "Camiseta", "camiseta")
    cliente.post(
        f"{API}/prendas/{p['id']}/imagenes",
        data={"angulo": "frente"},
        files={"archivo": ("f.jpg", foto_jpeg(), "image/jpeg")},
        headers=auth,
    )
    assert any(raiz.rglob("*.jpg"))
    assert cliente.delete(f"{API}/usuarios/me", headers=auth).status_code == 204
    assert not any(raiz.rglob("*.jpg")) and not any(raiz.rglob("*.png"))
    assert (
        cliente.post(f"{API}/auth/login", json={"correo": "ana@example.com", "contrasena": "Clave1234"}).status_code
        == 401
    )


def test_metricas_prometheus(cliente, auth):
    cliente.get(f"{API}/prendas", headers=auth)
    r = cliente.get("/metrics")
    assert r.status_code == 200
    assert 'closetia_http_peticiones_total{metodo="GET",ruta="/api/v1/prendas",codigo="200"}' in r.text
    assert "closetia_http_duracion_segundos_bucket" in r.text

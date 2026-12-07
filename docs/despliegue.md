# Despliegue

## Opción A: VPS con Docker (recomendada para la sustentación)

Un servidor con 2 GB de RAM (DigitalOcean, Hetzner, AWS Lightsail, Oracle Free Tier):

```bash
git clone <repo> closetia && cd closetia
cp .env.example .env    # cambie TODAS las claves; genere JWT_SECRETO aleatorio
docker compose up -d --build
```

HTTPS con Caddy (certificado automático de Let's Encrypt). Archivo `infra/Caddyfile`:

```
api.su-dominio.com {
    reverse_proxy localhost:8000
}
```

```bash
docker run -d --name caddy --network host -v $PWD/infra/Caddyfile:/etc/caddy/Caddyfile -v caddy_data:/data caddy:2
```

En producción no publique los puertos 5432, 8001, 9000 ni 9001 (quítelos de `docker-compose.yml` o
bloquéelos con el firewall) y defina `ENTORNO=produccion` y `CORS_ORIGENES` con su dominio.

## Opción B: Render (plataforma administrada)

`infra/render.yaml` define la API, el servicio de IA y PostgreSQL. En Render: *New → Blueprint* y elija el
repositorio. Para las fotos use un bucket S3 (AWS, Cloudflare R2 o Backblaze) y configure
`STORAGE_BACKEND=s3`, `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` y `S3_BUCKET`.

## App móvil

```bash
cd mobile
flutter build apk --release --dart-define=API_URL=https://api.su-dominio.com
```

### Firma propia (Play Store)

```bash
keytool -genkey -v -keystore android/app/upload-keystore.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload
```

Cree `android/key.properties` (no lo suba al repositorio):

```
storePassword=...
keyPassword=...
keyAlias=upload
storeFile=upload-keystore.jks
```

y en `android/app/build.gradle.kts` agregue la configuración `signingConfigs { create("release") { ... } }`
leyendo ese archivo (guía oficial: <https://docs.flutter.dev/deployment/android#sign-the-app>). Para Play
Store genere `flutter build appbundle`.

## Entornos

| Variable | Desarrollo | Producción |
|---|---|---|
| `ENTORNO` | desarrollo | produccion |
| `JWT_SECRETO` | valor por defecto | aleatorio de 48+ caracteres |
| `CORS_ORIGENES` | `*` | dominio propio |
| `API_URL` (app) | `http://10.0.2.2:8000` | `https://api.su-dominio.com` |

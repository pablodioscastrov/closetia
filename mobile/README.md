# ClosetIA — app móvil (Flutter)

## Primera vez

```bash
cd mobile
./setup.sh            # genera android/ e ios/ con tu versión de Flutter y configura permisos
```

## Ejecutar

```bash
# Emulador de Android (el backend corre en tu PC con docker compose)
flutter run --dart-define=API_URL=http://10.0.2.2:8000

# Celular real conectado por USB o en la misma red Wi-Fi
flutter run --dart-define=API_URL=http://192.168.1.10:8000   # IP de tu PC
```

La dirección del servidor también se puede cambiar dentro de la app (ícono de servidor en la pantalla de inicio de sesión).

## Generar el APK instalable

```bash
flutter build apk --release --dart-define=API_URL=https://tu-backend.com
# Resultado: build/app/outputs/flutter-apk/app-release.apk
```

Por defecto Flutter firma el release con la llave de depuración, suficiente para instalarlo en un celular
de pruebas. Para publicar en Play Store cree una llave propia (ver `docs/despliegue.md`).

## Estructura

```
lib/
  api/          cliente HTTP (JWT + refresh), modelos y repositorio con caché sin conexión
  estado/       providers de Riverpod
  pantallas/    closet, prenda (formulario, detalle, captura por ángulos), outfits y creador,
                recomendaciones, historial, estadísticas, viajes, perfil
  widgets/      componentes comunes (imagen privada de prenda, tarjetas, selector de prendas)
test/           pruebas de modelos
```

## Pruebas

```bash
flutter analyze
flutter test
```

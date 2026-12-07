#!/usr/bin/env bash
# Genera las carpetas de plataforma (android/ios) con la versión de Flutter instalada
# y ajusta permisos de cámara, galería e internet. Ejecútelo una sola vez:
#   cd mobile && ./setup.sh
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v flutter >/dev/null; then
  echo "Flutter no está instalado. Vea https://docs.flutter.dev/get-started/install" >&2
  exit 1
fi

# No sobrescribe lib/, test/ ni pubspec.yaml: solo crea lo que falta.
flutter create . --platforms=android,ios --org co.edu.uniquindio --project-name closetia >/dev/null
flutter pub get

python3 - <<'PY'
import pathlib, re

m = pathlib.Path("android/app/src/main/AndroidManifest.xml")
xml = m.read_text()
permisos = [
    '<uses-permission android:name="android.permission.INTERNET"/>',
    '<uses-permission android:name="android.permission.CAMERA"/>',
]
for p in permisos:
    if p not in xml:
        xml = xml.replace("<application", p + "\n    <application", 1)
# Permite http:// hacia el backend local durante el desarrollo (en producción use HTTPS).
if "usesCleartextTraffic" not in xml:
    xml = xml.replace("<application", '<application\n        android:usesCleartextTraffic="true"', 1)
xml = re.sub(r'android:label="[^"]*"', 'android:label="ClosetIA"', xml, count=1)
m.write_text(xml)

plist = pathlib.Path("ios/Runner/Info.plist")
if plist.exists():
    txt = plist.read_text()
    extras = {
        "NSCameraUsageDescription": "ClosetIA usa la cámara para fotografiar tus prendas.",
        "NSPhotoLibraryUsageDescription": "ClosetIA usa tu galería para agregar fotos de tus prendas.",
    }
    for clave, valor in extras.items():
        if clave not in txt:
            txt = txt.replace("<dict>", f"<dict>\n\t<key>{clave}</key>\n\t<string>{valor}</string>", 1)
    txt = re.sub(r"(<key>CFBundleDisplayName</key>\s*<string>)[^<]*", r"\1ClosetIA", txt)
    plist.write_text(txt)
print("Permisos configurados.")
PY

echo
echo "Listo. Ahora:"
echo "  flutter run --dart-define=API_URL=http://10.0.2.2:8000          # emulador Android"
echo "  flutter build apk --release --dart-define=API_URL=http://IP-DE-TU-PC:8000"

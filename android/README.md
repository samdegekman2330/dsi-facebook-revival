# Android app — DSi Facebook Server (prototype)

Root-only (Magisk), sideload/F-Droid route, geen Play Store, geen Google
Play Services, geen proprietary SDKs.

- **minSdk 26 (Android 8.0 Oreo)**, targetSdk 34. Reden: oude spare
  rooted telefoons, foreground service + notification channels stabiel,
  Chaquopy Python haalbaar.
- Foreground service met notificatie start/stop, wake lock, batterij
  whitelist knop. Zonder root weigert de server te starten.
- Bindt hoge poorten 8053/8080/8443; root (Magisk su) zet iptables
  NAT-redirects 53->8053, 80->8080, 443->8443, omdat het app-proces
  zelf geen lage poorten mag binden. Alleen LAN/hotspot, nooit open
  internet. DSi DNS naar telefoon LAN IP (app toont IP).
- Dummy login: alleen SHA-256 hash opgeslagen. Instagram wachtwoord
  wordt niet opgeslagen of gelogd; session in private app storage.
- Eigen certs worden op toestel gegenereerd, geen keys in APK/repo.
- Testfoto: alleen test/kat, geen persoonlijke foto's.

## Bouwen

Vereist JDK 17 + Android SDK platform 34 + build-tools 34, plus de
cross-gebouwde instagrapi-3 wheels in `rust-cross/dist/` (zie
`rust-cross/README.md`; wheels zijn build artifacts, niet in git).

```sh
cd android
CHAQUOPY_BUILD_PYTHON=/pad/naar/python3.11 gradle assembleDebug
# APK: app/build/outputs/apk/debug/app-debug.apk
```

Alleen `armeabi-v7a`: de cross-wheels (pydantic-core, Pillow 13,
pycryptodomex, curl_cffi, cffi) bestaan alleen voor die ABI.

Python servercode in `app/src/main/python/` is kopie van repo-root
serverbestanden; synchroniseer met `scripts/sync_android_python.sh`
in repo-root na serverwijzigingen.

## F-Droid

Metadata in `fastlane/metadata/android/en-US/` en voorbeeld
`fdroid.yml`. F-Droid bouwt vanaf source; Chaquopy haalt Python
packages bij build, geen runtime downloads in app.

## Prototype status

APK 0.2.2 (versionCode 4) met instagrapi 3.2.26 via cross-gebouwde
wheels. Volledige keten bewezen 2026-12-31 op Moto G3 (osprey,
Android 12/crDroid, Magisk root): Instagram session op toestel
aangemaakt, DSi-upload met approved dummy login, backend upload +
Facebook-crosspost, Instagram-post verwijderd, foto in done.
Eerlijke limieten: alleen armeabi-v7a test-APK, root vereist,
sideload (F-Droid later, nog niet ingediend), scherm-uit 30 min
achtergrondtest nog niet gedaan, server stoppen vereist nog
force-stop van de app.

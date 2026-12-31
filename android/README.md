# Android app — DSi Facebook Server (prototype)

Root-only (Magisk), sideload/F-Droid route, geen Play Store, geen Google
Play Services, geen proprietary SDKs.

- **minSdk 26 (Android 8.0 Oreo)**, targetSdk 34. Reden: oude spare
  rooted telefoons, foreground service + notification channels stabiel,
  Chaquopy Python haalbaar.
- Foreground service met notificatie start/stop, wake lock, batterij
  whitelist knop. Zonder root weigert de server te starten.
- Bindt DNS 53 / HTTP 80 / HTTPS 443. Alleen LAN/hotspot, nooit open
  internet. DSi DNS naar telefoon LAN IP (app toont IP).
- Dummy login: alleen SHA-256 hash opgeslagen. Instagram wachtwoord
  wordt niet opgeslagen of gelogd; session in private app storage.
- Eigen certs worden op toestel gegenereerd, geen keys in APK/repo.
- Testfoto: alleen test/kat, geen persoonlijke foto's.

## Bouwen

Vereist JDK 17 + Android SDK platform 34 + build-tools 34.

```sh
cd android
CHAQUOPY_BUILD_PYTHON=/pad/naar/python3.11 gradle assembleDebug
# APK: app/build/outputs/apk/debug/app-debug.apk
```

Python servercode in `app/src/main/python/` is kopie van repo-root
serverbestanden; synchroniseer met `scripts/sync_android_python.sh`
in repo-root na serverwijzigingen.

## F-Droid

Metadata in `fastlane/metadata/android/en-US/` en voorbeeld
`fdroid.yml`. F-Droid bouwt vanaf source; Chaquopy haalt Python
packages bij build, geen runtime downloads in app.

## Prototype status

Debug APK gebouwd met Gradle assembleDebug (JDK17, SDK34, Chaquopy
Python 3.11, instagrapi 1.16.30 omdat 3.x pydantic-core geen Android
wheel heeft; share_to_facebook via extra_data fallback). Niet getest
op echte geroote telefoon of met echte DSi. F-Droid metadata staat
klaar, nog niet ingediend.

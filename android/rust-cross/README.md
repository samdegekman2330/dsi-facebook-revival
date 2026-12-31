# Cross-built wheels for instagrapi 3 on Chaquopy (armeabi-v7a)

instagrapi 3.2.26 needs native dependencies that Chaquopy/PyPI do not
publish for `cp311 / armeabi-v7a`: pydantic-core (Rust), Pillow 13,
pycryptodomex >= 3.23, curl_cffi and cffi. This folder holds the
cross-build scripts used to produce Chaquopy-style wheels
(`cp311-cp311-android_24_armeabi_v7a`, plain `.so` names, WHEEL
`Build: 0`) into `dist/`. The wheels themselves are build artifacts
and are **not** committed to git; build them yourself or drop
equivalent wheels into `dist/` before building the APK.
`android/app/build.gradle` points Chaquopy pip `--find-links` at
`android/rust-cross/dist`.

## Versions

- instagrapi 3.2.26, pydantic 2.12.5, pydantic-core 2.41.5
- Pillow 13.0.0, pycryptodomex 3.24.2
- curl_cffi 0.18.0, cffi 2.1.1, certifi >= 2026.10.19

Wheel SHA256 of the builds tested on-device (2026-12-31):

- `pydantic_core-2.41.5-0-...whl` `a5238112fa76d15defa40066476b04c0d2201ba67b1d85e9b565eab955f5e95c`
- `pillow-13.0.0-0-...whl` `79f700e19805d0dbb3a75abf4f9c925902a733d83294866a6540268036c0ee3c`
- `pycryptodomex-3.24.2-0-...whl` `70686ac36fb8c3711348bbcdd34c6fd7d7544a57f674634683bdb2ec9f2b815d`
- `cffi-2.1.1-0-...whl` `96b89b18c54befb6df36d5796c6c675448782a2e8fb4f2f1d5771e991430c577`
- `curl_cffi-0.18.0-0-...whl` `f599f2a3568767ab01af1639f6f43fd1d7aa4e9127be96e999f992eb42828ced`

## Toolchain / prerequisites

The scripts assume a prepared working tree next to them (not in git):

- `tools/android-ndk-r27c` — Android NDK r27c,
  linker `armv7a-linux-androideabi24-clang`
- `tools/venv` — host CPython 3.11 (3.11.18 used), plus maturin for
  pydantic-core; `tools/rustup` + `tools/cargo` with Rust target
  `armv7-linux-androideabi`
- `target/` — Chaquopy `target-3.11.6-0-armeabi-v7a.zip` unpacked:
  headers in `target/include/python3.11`, `libpython3.11.so` in
  `target/jniLibs/armeabi-v7a`, and a generated
  `target/cross-lib/_sysconfigdata__android_arm-linux-androideabi.py`
  for PyO3 cross builds
- `downloads/` — upstream sdists (pydantic-core, Pillow,
  pycryptodomex, cffi, curl_cffi, libjpeg-turbo, freetype); the
  scripts verify/use pinned versions, check the script headers
- `src/`, `src-pillow-crypto/`, `src-curl/` — unpacked sources

Scripts:

- `build.sh` — pydantic-core via maturin
  (`PYO3_CROSS=1`, `ANDROID_API_LEVEL=24`)
- `build-pillow-pycryptodomex.sh` — Pillow (static libjpeg-turbo +
  freetype) and pycryptodomex; note Cryptodome `.so` files are
  ctypes-loaded plain libraries without `PyInit_*`, which is why the
  app extracts them to the filesystem at runtime
  (`_ensure_native_libs` in `android_main.py`)
- `build-curl-cffi.sh` — cffi (static libffi, memfd_create patch for
  API < 30) and curl_cffi (static libcurl-impersonate/BoringSSL)

## Runtime status

Proven on a Moto G3 (osprey, Android 12, Magisk root) on
2026-12-31 with APK 0.2.2: Instagram session creation on-device with
instagrapi 3.2.26, DSi upload with approved dummy login, backend
photo upload with Facebook crosspost, Instagram post deleted after
the crosspost wait, photo moved to `done/`.

Honest limits: only `armeabi-v7a` wheels/APK exist (no arm64-v8a or
x86_64), root is required, sideload only for now (F-Droid later,
needs reproducible wheel builds), screen-off 30-minute background
test not yet done.

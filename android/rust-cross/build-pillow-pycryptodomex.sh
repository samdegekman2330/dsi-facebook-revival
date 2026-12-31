#!/usr/bin/env bash
# Cross-build pycryptodomex and Pillow as Chaquopy-compatible
# wheels: Python 3.11, armeabi-v7a, API 24 tag (runs on minSdk 26), NDK r27c.
# Sequential, -j2 (RAM is limited). No phone install, no GitHub push.
# Usage: ./build-pillow-pycryptodomex.sh [all|pycryptodomex|pillow]  (default all)
#
# STATUS 2026-12-31: Sam explicitly chose "Cross-build rest deps ook",
# approving download/extract/cross-build of the Pillow sdist despite the
# execution-risk warning on it. Pillow links static libjpeg-turbo + freetype
# (built here, -j2) instead of Chaquopy's old chaquopy-libjpeg 1.5.3 /
# chaquopy-freetype 2.9.1 shared libs, so the wheel has no Requires-Dist
# for them; zlib is the NDK/bionic libz.so, as in Chaquopy's Pillow 11.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
MODE="${1:-all}"
case "$MODE" in all|pycryptodomex|pillow) ;; *) echo "usage: $0 [all|pycryptodomex|pillow]" >&2; exit 2;; esac

PYCRYPTODOMEX_VER=3.24.2
PYCRYPTODOMEX_SHA256=e4dbc29e2575365d15e272f769329106277649aea081e2119cf43d66950f8f8f
PYCRYPTODOMEX_URL=https://files.pythonhosted.org/packages/f3/c2/f5855412372e47d635599a97c00cfcf9fc40accac9436a11bf9ded19f859/pycryptodomex-3.24.2.tar.gz
PILLOW_VER=13.0.0
PILLOW_SHA256=cdcd1ba258178f7356d74170c9a81ba4eab6a5d55748bc402a5a2a6fe6be3510
PILLOW_URL=https://files.pythonhosted.org/packages/source/P/pillow/pillow-13.0.0.tar.gz
LIBJPEG_TURBO_VER=3.1.2
# sha256 matches the GitHub release asset digest for 3.1.2.
LIBJPEG_TURBO_SHA256=8f0012234b464ce50890c490f18194f913a7b1f4e6a03d6644179fa0f867d0cf
LIBJPEG_TURBO_URL=https://github.com/libjpeg-turbo/libjpeg-turbo/releases/download/3.1.2/libjpeg-turbo-3.1.2.tar.gz
FREETYPE_VER=2.14.1
# sha256 of the tarball as downloaded from download.savannah.gnu.org (https).
FREETYPE_SHA256=174d9e53402e1bf9ec7277e22ec199ba3e55a6be2c0740cb18c0ee9850fc8c34
FREETYPE_URL=https://download.savannah.gnu.org/releases/freetype/freetype-2.14.1.tar.gz

NDKBIN="$ROOT/tools/android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64/bin"
TARGET_CC="$NDKBIN/armv7a-linux-androideabi24-clang"
TARGET_CXX="$NDKBIN/armv7a-linux-androideabi24-clang++"
PYINC="$ROOT/target/include/python3.11"
PYLIBDIR="$ROOT/target/jniLibs/armeabi-v7a"
VENV="$ROOT/tools/venv-pillow-crypto"
SRCROOT="$ROOT/src-pillow-crypto"
DIST="$ROOT/dist"
mkdir -p "$DIST" downloads "$SRCROOT"

SYSROOT="$ROOT/tools/android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64/sysroot"

build_pillow() {
  echo "== Pillow $PILLOW_VER: toolchain =="
  "$TARGET_CC" --version | head -1
  "$ROOT/tools/venv/bin/python3.11" --version
  test -f "$PYINC/Python.h"
  test -f "$PYLIBDIR/libpython3.11.so"
  test -f "$SYSROOT/usr/include/zlib.h"
  test -f "$SYSROOT/usr/lib/arm-linux-androideabi/24/libz.so"

  echo "== host build venv (setuptools/wheel/pybind11) =="
  if [ ! -x "$VENV/bin/python" ]; then
    "$ROOT/tools/uvbin/uv" venv --python "$ROOT/tools/venv/bin/python3.11" "$VENV"
  fi
  "$ROOT/tools/uvbin/uv" pip install --python "$VENV/bin/python" "setuptools>=77,<85" wheel pybind11
  "$VENV/bin/python" -c "import setuptools, wheel, pybind11, sys; print(sys.version); print('setuptools', setuptools.__version__); print('wheel', wheel.__version__); print('pybind11', pybind11.__version__)"

  echo "== download Pillow + static deps (sha256 pinned) =="
  [ -f "downloads/pillow-$PILLOW_VER.tar.gz" ] || curl -fsSL -o "downloads/pillow-$PILLOW_VER.tar.gz" "$PILLOW_URL"
  [ -f "downloads/libjpeg-turbo-$LIBJPEG_TURBO_VER.tar.gz" ] || curl -fsSL -o "downloads/libjpeg-turbo-$LIBJPEG_TURBO_VER.tar.gz" "$LIBJPEG_TURBO_URL"
  [ -f "downloads/freetype-$FREETYPE_VER.tar.gz" ] || curl -fsSL -o "downloads/freetype-$FREETYPE_VER.tar.gz" "$FREETYPE_URL"
  echo "$PILLOW_SHA256  downloads/pillow-$PILLOW_VER.tar.gz" | sha256sum -c -
  echo "$LIBJPEG_TURBO_SHA256  downloads/libjpeg-turbo-$LIBJPEG_TURBO_VER.tar.gz" | sha256sum -c -
  echo "$FREETYPE_SHA256  downloads/freetype-$FREETYPE_VER.tar.gz" | sha256sum -c -

  DEPS="$SRCROOT/deps-install"
  rm -rf "$DEPS" "$SRCROOT/libjpeg-turbo-$LIBJPEG_TURBO_VER" "$SRCROOT/freetype-$FREETYPE_VER" \
         "$SRCROOT/libjpeg-build" "$SRCROOT/freetype-build" "$SRCROOT/pillow-$PILLOW_VER"
  mkdir -p "$DEPS"
  tar xzf "downloads/libjpeg-turbo-$LIBJPEG_TURBO_VER.tar.gz" -C "$SRCROOT"
  tar xzf "downloads/freetype-$FREETYPE_VER.tar.gz" -C "$SRCROOT"
  tar xzf "downloads/pillow-$PILLOW_VER.tar.gz" -C "$SRCROOT"

  # Static deps, -j2. WITH_SIMD=0: generic armeabi-v7a has no guaranteed NEON
  # (Moto G3 does, but the wheel should not assume it); JPEG speed is fine here.
  # Freetype optional libs all off (no zlib/bzip2/png/harfbuzz/brotli), matching
  # Chaquopy Pillow 11's _imagingft DT_NEEDED (no libz/libpng there).
  echo "== cross-build static libjpeg-turbo $LIBJPEG_TURBO_VER (-j2, no SIMD) =="
  cmake -S "$SRCROOT/libjpeg-turbo-$LIBJPEG_TURBO_VER" -B "$SRCROOT/libjpeg-build" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER="$TARGET_CC" -DCMAKE_AR="$NDKBIN/llvm-ar" -DCMAKE_RANLIB="$NDKBIN/llvm-ranlib" \
    -DCMAKE_C_FLAGS="-O2 -fPIC" -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY \
    -DCMAKE_INSTALL_PREFIX="$DEPS" -DCMAKE_INSTALL_LIBDIR=lib \
    -DENABLE_SHARED=OFF -DENABLE_STATIC=ON -DWITH_SIMD=0 -DWITH_TURBOJPEG=OFF -DWITH_JAVA=OFF
  cmake --build "$SRCROOT/libjpeg-build" --parallel 2
  cmake --install "$SRCROOT/libjpeg-build"

  echo "== cross-build static freetype $FREETYPE_VER (-j2) =="
  cmake -S "$SRCROOT/freetype-$FREETYPE_VER" -B "$SRCROOT/freetype-build" \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_C_COMPILER="$TARGET_CC" -DCMAKE_AR="$NDKBIN/llvm-ar" -DCMAKE_RANLIB="$NDKBIN/llvm-ranlib" \
    -DCMAKE_C_FLAGS="-O2 -fPIC" -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY \
    -DCMAKE_INSTALL_PREFIX="$DEPS" -DCMAKE_INSTALL_LIBDIR=lib \
    -DBUILD_SHARED_LIBS=OFF \
    -DFT_DISABLE_ZLIB=ON -DFT_DISABLE_BZIP2=ON -DFT_DISABLE_PNG=ON \
    -DFT_DISABLE_HARFBUZZ=ON -DFT_DISABLE_BROTLI=ON
  cmake --build "$SRCROOT/freetype-build" --parallel 2
  cmake --install "$SRCROOT/freetype-build"

  ls -lh "$DEPS/lib/libjpeg.a" "$DEPS/lib/libfreetype.a"
  test -f "$DEPS/include/jpeglib.h"
  test -f "$DEPS/include/freetype2/ft2build.h"
  "$NDKBIN/llvm-readelf" -h "$DEPS/lib/libjpeg.a" | grep -E "Class:|Machine:" | sort | uniq -c
  "$NDKBIN/llvm-readelf" -h "$DEPS/lib/libfreetype.a" | grep -E "Class:|Machine:" | sort | uniq -c

  echo "== cross-build Pillow $PILLOW_VER (build_ext -j2, Chaquopy feature set) =="
  # Feature set matches Chaquopy Pillow 11: jpeg+zlib+freetype on;
  # tiff/raqm/lcms/webp/jpeg2000/imagequant/xcb/avif off (no _imagingcms/_webp).
  export CC="$TARGET_CC"
  export CXX="$TARGET_CXX"
  export AR="$NDKBIN/llvm-ar"
  export RANLIB="$NDKBIN/llvm-ranlib"
  export STRIP="$NDKBIN/llvm-strip"
  # Chaquopy Python headers first, then NDK sysroot (zlib.h); never host headers.
  export CFLAGS="-O2 -fPIC -fwrapv -DNDEBUG -Wall -I$PYINC -I$SYSROOT/usr/include"
  export CPPFLAGS="-I$PYINC -I$SYSROOT/usr/include"
  # --no-as-needed forces DT_NEEDED libpython3.11.so (Chaquopy style);
  # --exclude-libs,ALL hides static libjpeg/freetype symbols from exports.
  export LDFLAGS="-L$PYLIBDIR -L$SYSROOT/usr/lib/arm-linux-androideabi/24 -Wl,--no-as-needed -lpython3.11 -lm -ldl -Wl,--exclude-libs,ALL"
  export LDSHARED="$TARGET_CC -shared"
  export _PYTHON_HOST_PLATFORM=android_24_armeabi_v7a
  export MAX_CONCURRENCY=2
  # No host pkg-config / platform guessing: only our static deps + sysroot zlib.
  export PKG_CONFIG=/nonexistent-pkg-config
  export JPEG_ROOT="$DEPS"
  export FREETYPE_ROOT="$DEPS"
  unset ANDROID_ROOT || true
  RAW="$SRCROOT/raw-pillow"
  rm -rf "$RAW"
  mkdir -p "$RAW"
  # build_clib first: Pillow's pil_imaging_mode static lib must exist before
  # build_ext links _imaging against -lpil_imaging_mode.
  ( cd "$SRCROOT/pillow-$PILLOW_VER" && \
    "$VENV/bin/python" setup.py build_clib build_ext -j2 --disable-platform-guessing \
      --enable-jpeg --enable-zlib --enable-freetype \
      --disable-tiff --disable-raqm --disable-lcms --disable-webp \
      --disable-jpeg2000 --disable-imagequant --disable-xcb --disable-avif \
      bdist_wheel --dist-dir "$RAW" )
  ls -lh "$RAW"

  echo "== repack Pillow as Chaquopy wheel (plain .so names, Build: 0, cp311 tag) =="
  OUT="$DIST/pillow-$PILLOW_VER-0-cp311-cp311-android_24_armeabi_v7a.whl"
  "$VENV/bin/python" - "$RAW" "$OUT" "$NDKBIN/llvm-strip" \
    "$SRCROOT/libjpeg-turbo-$LIBJPEG_TURBO_VER/LICENSE.md" \
    "$SRCROOT/freetype-$FREETYPE_VER/docs/FTL.TXT" \
    "$SRCROOT/freetype-$FREETYPE_VER/docs/GPLv2.TXT" <<'PY'
import base64, csv, hashlib, io, pathlib, re, subprocess, sys, tempfile, zipfile
raw_dir, out, strip = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
licenses = [("libjpeg-turbo-LICENSE.md", pathlib.Path(sys.argv[4])),
            ("freetype-FTL.TXT", pathlib.Path(sys.argv[5])),
            ("freetype-GPLv2.TXT", pathlib.Path(sys.argv[6]))]
raw = next(raw_dir.glob("*.whl"))
print("raw wheel:", raw.name)
zin = zipfile.ZipFile(raw)
items = []
for info in zin.infolist():
    name, data = info.filename, zin.read(info.filename)
    if name.endswith(".dist-info/RECORD"):
        continue
    name = re.sub(r"\.(abi3|cpython-[^.]+)\.so$", ".so", name)
    if name.endswith(".so"):
        with tempfile.NamedTemporaryFile(suffix=".so", delete=False) as f:
            f.write(data); tmp = f.name
        subprocess.run([strip, tmp], check=True)
        data = pathlib.Path(tmp).read_bytes(); pathlib.Path(tmp).unlink()
    if name.endswith(".dist-info/WHEEL"):
        txt = data.decode()
        txt = re.sub(r"^Tag:.*$", "Tag: cp311-cp311-android_24_armeabi_v7a", txt, flags=re.M)
        if re.search(r"^Build:", txt, flags=re.M):
            txt = re.sub(r"^Build:.*$", "Build: 0", txt, flags=re.M)
        else:
            txt = txt.rstrip("\n") + "\nBuild: 0\n"
        data = txt.encode()
        print("WHEEL:\n" + txt)
    if name.endswith(".dist-info/METADATA"):
        txt = data.decode()
        assert "chaquopy-libjpeg" not in txt and "chaquopy-freetype" not in txt, \
            "static deps must not add chaquopy Requires-Dist"
        # Static libjpeg-turbo/freetype license files ride along in the wheel.
        add = "".join(f"License-File: licenses/{n}\n" for n, _ in licenses)
        if "License-File:" in txt:
            txt = re.sub(r"^(License-File:.*\n)", r"\1" + add, txt, count=1, flags=re.M)
        else:
            txt = re.sub(r"^(Version:.*\n)", r"\1" + add, txt, count=1, flags=re.M)
        data = txt.encode()
    items.append((name, data, info))
distinfo = next(n.split("/")[0] for n, _, _ in items if n.endswith(".dist-info/METADATA"))
for lic_name, lic_path in licenses:
    items.append((f"{distinfo}/licenses/{lic_name}", lic_path.read_bytes(), None))
rows = []
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name, data, info in items:
        zi = zipfile.ZipInfo(name, date_time=info.date_time if info else (2026, 12, 31, 0, 0, 0))
        zi.external_attr = info.external_attr if info else 0o644 << 16
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, data)
        h = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        rows.append([name, f"sha256={h}", str(len(data))])
    rows.append([f"{distinfo}/RECORD", "", ""])
    buf = io.StringIO(); csv.writer(buf, lineterminator="\n").writerows(rows)
    z.writestr(f"{distinfo}/RECORD", buf.getvalue())
print("wrote", out)
PY
  sha256sum "$OUT"; ls -lh "$OUT"

  echo "== validate Pillow wheel / RECORD / ELF / DT_NEEDED / PyInit =="
  "$VENV/bin/python" - "$OUT" "$NDKBIN" <<'PY'
import base64, csv, hashlib, io, pathlib, subprocess, sys, tempfile, zipfile
whl, ndkbin = pathlib.Path(sys.argv[1]), sys.argv[2]
z = zipfile.ZipFile(whl)
assert z.testzip() is None, "zip CRC failure"
names = z.namelist()
record_name = next(n for n in names if n.endswith(".dist-info/RECORD"))
rows = list(csv.reader(io.StringIO(z.read(record_name).decode())))
seen = set()
for name, hashv, size in rows:
    seen.add(name)
    if name == record_name:
        assert hashv == "" and size == ""
        continue
    data = z.read(name)
    assert int(size) == len(data), name
    h = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    assert hashv == f"sha256={h}", name
assert seen == set(names), (seen ^ set(names))
meta = z.read(next(n for n in names if n.endswith(".dist-info/METADATA"))).decode()
print("\n".join(l for l in meta.splitlines()
                if l.startswith(("Name:", "Version:", "Requires-Python:", "License-File:", "Requires-Dist:"))))
assert "\nName: pillow\n" in "\n" + meta
assert "\nVersion: 13.0.0\n" in "\n" + meta
assert "chaquopy-libjpeg" not in meta and "chaquopy-freetype" not in meta
wheel_txt = z.read(next(n for n in names if n.endswith(".dist-info/WHEEL"))).decode()
print(wheel_txt)
assert "Tag: cp311-cp311-android_24_armeabi_v7a" in wheel_txt
assert "Build: 0" in wheel_txt
sos = sorted(n for n in names if n.endswith(".so"))
expected = ["PIL/_imaging.so", "PIL/_imagingft.so", "PIL/_imagingmath.so",
            "PIL/_imagingmorph.so", "PIL/_imagingtk.so"]
assert sos == expected, sos
print(f"{len(names)} files, {len(sos)} extension .so: {sos}")
allowed_needed = {"libz.so", "libpython3.11.so", "libm.so", "libdl.so", "libc.so"}
for so in sos:
    data = z.read(so)
    with tempfile.NamedTemporaryFile(suffix=".so", delete=False) as f:
        f.write(data); tmp = f.name
    file_out = subprocess.check_output(["file", tmp], text=True)
    assert "ELF 32-bit LSB" in file_out and "ARM" in file_out and "EABI5" in file_out, (so, file_out)
    assert "stripped" in file_out, (so, file_out)
    dyn = subprocess.check_output([f"{ndkbin}/llvm-readelf", "-d", tmp], text=True)
    needed = [l.split("[")[1].rstrip("]") for l in dyn.splitlines() if "NEEDED" in l]
    assert "libpython3.11.so" in needed, (so, needed)
    assert set(needed) <= allowed_needed, (so, needed)
    assert not any("jpeg" in n or "freetype" in n for n in needed), (so, needed)
    if so == "PIL/_imaging.so":
        assert "libz.so" in needed, needed
    syms = subprocess.check_output([f"{ndkbin}/llvm-nm", "-D", tmp], text=True)
    mod = pathlib.Path(so).stem
    assert f" T PyInit_{mod}" in syms, (so, [l for l in syms.splitlines() if "PyInit" in l])
    undef = [l.split()[-1] for l in syms.splitlines() if " U " in l]
    assert not any(s.startswith(("jpeg_", "FT_")) for s in undef), (so, undef)
    exported = [l.split()[-1] for l in syms.splitlines() if " T " in l]
    # Pillow's own jpeg_buffer_dest/src are fine; libjpeg/freetype static
    # symbols must be hidden by --exclude-libs,ALL.
    bad = [s for s in exported if s.startswith("FT_")
           or (s.startswith("jpeg_") and s not in ("jpeg_buffer_dest", "jpeg_buffer_src"))]
    assert not bad, (so, bad)
    print(f"{so}: ARM EABI5 stripped, NEEDED={needed}, PyInit_{mod} exported, "
          f"no undef/exported jpeg_/FT_ symbols")
    pathlib.Path(tmp).unlink()
print("VALIDATION OK", whl.name)
PY
  echo "DONE (pillow)"
}

if [ "$MODE" = "pillow" ]; then
  build_pillow
  exit 0
fi


echo "== toolchain =="
"$TARGET_CC" --version | head -1
"$ROOT/tools/venv/bin/python3.11" --version
test -f "$PYINC/Python.h"
test -f "$PYLIBDIR/libpython3.11.so"

echo "== host build venv (setuptools/wheel only) =="
if [ ! -x "$VENV/bin/python" ]; then
  "$ROOT/tools/uvbin/uv" venv --python "$ROOT/tools/venv/bin/python3.11" "$VENV"
fi
"$ROOT/tools/uvbin/uv" pip install --python "$VENV/bin/python" "setuptools>=77,<85" wheel
"$VENV/bin/python" -c "import setuptools, wheel, sys; print(sys.version); print('setuptools', setuptools.__version__); print('wheel', wheel.__version__)"

echo "== download pycryptodomex $PYCRYPTODOMEX_VER =="
if [ ! -f "downloads/pycryptodomex-$PYCRYPTODOMEX_VER.tar.gz" ]; then
  curl -fsSL -o "downloads/pycryptodomex-$PYCRYPTODOMEX_VER.tar.gz" "$PYCRYPTODOMEX_URL"
fi
echo "$PYCRYPTODOMEX_SHA256  downloads/pycryptodomex-$PYCRYPTODOMEX_VER.tar.gz" | sha256sum -c -

echo "== extract + cross patches =="
rm -rf "$SRCROOT/pycryptodomex-$PYCRYPTODOMEX_VER"
tar xzf "downloads/pycryptodomex-$PYCRYPTODOMEX_VER.tar.gz" -C "$SRCROOT"
# Host python is 64-bit; armeabi-v7a is 32-bit. compiler_opt.py derives
# SYS_BITS from struct.calcsize("P") on the host, which would select the
# 64-bit bignum/mont paths. Force 32.
"$VENV/bin/python" - "$SRCROOT/pycryptodomex-$PYCRYPTODOMEX_VER/compiler_opt.py" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
old = 'system_bits = 8 * struct.calcsize("P")'
n = s.count(old)
assert n >= 1, n
p.write_text(s.replace(old, 'system_bits = 32  # armeabi-v7a cross-build'))
print(f"patched SYS_BITS host-size derivation in {n} place(s) -> 32")
PY

echo "== cross-build pycryptodomex (sequential package, -j2) =="
export CC="$TARGET_CC"
export CXX="$TARGET_CXX"
export AR="$NDKBIN/llvm-ar"
export RANLIB="$NDKBIN/llvm-ranlib"
export STRIP="$NDKBIN/llvm-strip"
# Chaquopy headers first so Python.h/pyconfig.h are the Android ones, not host.
export CFLAGS="-O2 -fPIC -fwrapv -DNDEBUG -Wall -I$PYINC"
export CPPFLAGS="-I$PYINC"
# pycryptodomex setup.py deliberately drops python from libraries; Chaquopy
# extensions need DT_NEEDED libpython3.11.so, so force it via LDFLAGS.
export LDFLAGS="-L$PYLIBDIR -Wl,--no-as-needed -lpython3.11 -lm -ldl"
export LDSHARED="$TARGET_CC -shared"
export _PYTHON_HOST_PLATFORM=android_24_armeabi_v7a
RAW="$SRCROOT/raw-dist"
rm -rf "$RAW" "$SRCROOT/pycryptodomex-$PYCRYPTODOMEX_VER/build"
mkdir -p "$RAW"
( cd "$SRCROOT/pycryptodomex-$PYCRYPTODOMEX_VER" && \
  "$VENV/bin/python" setup.py build_ext -j2 bdist_wheel --dist-dir "$RAW" )
ls -lh "$RAW"

echo "== repack as Chaquopy wheel (plain .so names, Build: 0, cp311 tag) =="
OUT="$DIST/pycryptodomex-$PYCRYPTODOMEX_VER-0-cp311-cp311-android_24_armeabi_v7a.whl"
"$VENV/bin/python" - "$RAW" "$OUT" "$NDKBIN/llvm-strip" <<'PY'
import base64, csv, hashlib, io, pathlib, re, subprocess, sys, tempfile, zipfile
raw_dir, out, strip = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
raw = next(raw_dir.glob("*.whl"))
print("raw wheel:", raw.name)
zin = zipfile.ZipFile(raw)
items = []  # (arcname, bytes, ZipInfo)
for info in zin.infolist():
    name, data = info.filename, zin.read(info.filename)
    if name.endswith(".dist-info/RECORD"):
        continue
    # _MD5.abi3.so / _MD5.cpython-311-*.so -> _MD5.so (Chaquopy style)
    name = re.sub(r"\.(abi3|cpython-[^.]+)\.so$", ".so", name)
    if name.endswith(".so"):
        with tempfile.NamedTemporaryFile(suffix=".so", delete=False) as f:
            f.write(data); tmp = f.name
        subprocess.run([strip, tmp], check=True)
        data = pathlib.Path(tmp).read_bytes(); pathlib.Path(tmp).unlink()
    if name.endswith(".dist-info/WHEEL"):
        txt = data.decode()
        txt = re.sub(r"^Tag:.*$", "Tag: cp311-cp311-android_24_armeabi_v7a", txt, flags=re.M)
        if re.search(r"^Build:", txt, flags=re.M):
            txt = re.sub(r"^Build:.*$", "Build: 0", txt, flags=re.M)
        else:
            txt = txt.rstrip("\n") + "\nBuild: 0\n"
        data = txt.encode()
        print("WHEEL:\n" + txt)
    items.append((name, data, info))
distinfo = next(n.split("/")[0] for n, _, _ in items if n.endswith(".dist-info/METADATA"))
rows = []
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name, data, info in items:
        zi = zipfile.ZipInfo(name, date_time=info.date_time)
        zi.external_attr = info.external_attr
        zi.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(zi, data)
        h = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
        rows.append([name, f"sha256={h}", str(len(data))])
    rows.append([f"{distinfo}/RECORD", "", ""])
    buf = io.StringIO(); csv.writer(buf, lineterminator="\n").writerows(rows)
    z.writestr(f"{distinfo}/RECORD", buf.getvalue())
print("wrote", out)
PY
sha256sum "$OUT"; ls -lh "$OUT"

echo "== validate wheel / RECORD / ELF / DT_NEEDED / PyInit =="
"$VENV/bin/python" - "$OUT" "$NDKBIN" <<'PY'
import base64, csv, hashlib, io, pathlib, subprocess, sys, tempfile, zipfile
whl, ndkbin = pathlib.Path(sys.argv[1]), sys.argv[2]
z = zipfile.ZipFile(whl)
assert z.testzip() is None, "zip CRC failure"
names = z.namelist()
record_name = next(n for n in names if n.endswith(".dist-info/RECORD"))
rows = list(csv.reader(io.StringIO(z.read(record_name).decode())))
seen = set()
for name, hashv, size in rows:
    seen.add(name)
    if name == record_name:
        assert hashv == "" and size == ""
        continue
    data = z.read(name)
    assert int(size) == len(data), name
    h = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
    assert hashv == f"sha256={h}", name
assert seen == set(names), (seen ^ set(names))
meta = z.read(next(n for n in names if n.endswith(".dist-info/METADATA"))).decode()
print("\n".join(l for l in meta.splitlines() if l.startswith(("Name:", "Version:", "Requires-Python:"))))
print(z.read(next(n for n in names if n.endswith(".dist-info/WHEEL"))).decode())
sos = sorted(n for n in names if n.endswith(".so"))
print(f"{len(names)} files, {len(sos)} extension .so")
for so in sos:
    data = z.read(so)
    with tempfile.NamedTemporaryFile(suffix=".so", delete=False) as f:
        f.write(data); tmp = f.name
    file_out = subprocess.check_output(["file", tmp], text=True)
    assert "ELF 32-bit LSB" in file_out and "ARM" in file_out and "EABI5" in file_out, (so, file_out)
    dyn = subprocess.check_output([f"{ndkbin}/llvm-readelf", "-d", tmp], text=True)
    needed = [l.split("[")[1].rstrip("]") for l in dyn.splitlines() if "NEEDED" in l]
    assert "libpython3.11.so" in needed, (so, needed)
    assert not any("x86" in n for n in needed), (so, needed)
    syms = subprocess.check_output([f"{ndkbin}/llvm-nm", "-D", tmp], text=True)
    # Cryptodome .so are ctypes-loaded plain libraries, not CPython extension
    # modules: FAKE_INIT is empty on non-Windows, so no PyInit_* by design.
    # Chaquopy's own pycryptodomex-3.21.0 wheel is identical in this respect.
    assert "PyInit" not in syms, so
    print(f"{so}: ARM EABI5, NEEDED={needed}, no PyInit (ctypes lib, as Chaquopy 3.21)")
    pathlib.Path(tmp).unlink()
print("VALIDATION OK", whl.name)
PY

if [ "$MODE" = "all" ]; then
  build_pillow
fi
echo "DONE ($MODE)"

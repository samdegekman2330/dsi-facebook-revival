#!/usr/bin/env bash
# Cross-build cffi 2.1.1 + curl_cffi 0.18.0 Chaquopy-style wheels
# Python 3.11, armeabi-v7a, Android API 24 (runs on minSdk 26), NDK r27c.
# Everything static except libpython3.11.so + Android system libs:
#   libffi 3.4.6 (static, into _cffi_backend.so)
#   libcurl-impersonate 2.5.0 superbuild (curl 8.23.0, BoringSSL, nghttp2,
#   ngtcp2, nghttp3, brotli, zstd, zlib; no c-ares/libidn2 on Android)
#   merged into one mega archive like the upstream Android release, then
#   whole-archive linked into curl_cffi/_wrapper.so with static libc++.
# Run: ./build-curl-cffi.sh 2>&1 | tee build-curl-cffi.log
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
API=24
JOBS="${JOBS:-2}"
export ANDROID_NDK_HOME="$ROOT/tools/android-ndk-r27c"
NDKBIN="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
SYSROOT="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/sysroot"
CC="$NDKBIN/armv7a-linux-androideabi${API}-clang"
CXX="$NDKBIN/armv7a-linux-androideabi${API}-clang++"
export CC CXX AS="$CC" AR="$NDKBIN/llvm-ar" RANLIB="$NDKBIN/llvm-ranlib" \
       STRIP="$NDKBIN/llvm-strip" CFLAGS="-fPIC" CXXFLAGS="-fPIC"
PYINC="$ROOT/target/include/python3.11"
PYLIBDIR="$ROOT/target/jniLibs/armeabi-v7a"
SRC="$ROOT/src-curl"
mkdir -p downloads dist "$SRC/out"

fetch() { # file url sha256
  if [ ! -f "downloads/$1" ]; then curl -fL --retry 3 -o "downloads/$1" "$2"; fi
  echo "$3  downloads/$1" | sha256sum -c -
}
fetch curl_cffi-0.18.0.tar.gz \
  https://files.pythonhosted.org/packages/source/c/curl_cffi/curl_cffi-0.18.0.tar.gz \
  d36a8547aa595d36da1c4b6ae1403060c0fc88483a37d2624c3e6c686da89574
fetch cffi-2.1.1.tar.gz \
  https://files.pythonhosted.org/packages/source/c/cffi/cffi-2.1.1.tar.gz \
  dd31f52ea1086513bb9df30f8fcee9b8918323ae067a3d5b78bc826a000712be
fetch curl-impersonate-2.5.0.tar.gz \
  https://github.com/lexiforest/curl-impersonate/archive/refs/tags/v2.5.0.tar.gz \
  8f00750a7c5c5e552a43d02821c5559a9eead8e83255650365fc04e8a0caf98d
fetch libffi-3.4.6.tar.gz \
  https://github.com/libffi/libffi/releases/download/v3.4.6/libffi-3.4.6.tar.gz \
  b0dea9df23c863a7a50e825440f3ebffabd65df1497108e5d437747843895a4e

# Host venv: ninja for the superbuild, host cffi 2.1.1 to emit _wrapper.c
export UV_CACHE_DIR="$ROOT/tools/uv-cache"
if [ ! -x tools/venv-curl/bin/python ]; then
  tools/uvbin/uv venv --python 3.11 tools/venv-curl
fi
tools/uvbin/uv pip install --python tools/venv-curl/bin/python \
  ninja setuptools wheel "cffi==2.1.1" pycparser
HOSTPY="$ROOT/tools/venv-curl/bin/python"
export PATH="$ROOT/tools/venv-curl/bin:$PATH"

for d in curl_cffi-0.18.0 cffi-2.1.1 curl-impersonate-2.5.0 libffi-3.4.6; do
  [ -d "$SRC/$d" ] || tar xzf "downloads/$d.tar.gz" -C "$SRC"
done

# --- libffi 3.4.6 static ---------------------------------------------------
# Patch: prefer memfd_create via raw syscall for closure trampolines
# (libc only exposes it from API 30; kernel syscall exists on API 24+).
# libffi falls back to TMPDIR temp files if the exec mmap fails.
"$HOSTPY" - <<'PY'
import pathlib
p = pathlib.Path("src-curl/libffi-3.4.6/src/closures.c"); s = p.read_text()
if "syscall(__NR_memfd_create" not in s:
    old = "#ifdef  HAVE_SYS_MEMFD_H\n#include <sys/memfd.h>\n#endif\n"
    new = old + """
#if defined(__ANDROID__) && !defined(HAVE_MEMFD_CREATE)
#include <sys/syscall.h>
#ifndef MFD_CLOEXEC
#define MFD_CLOEXEC 0x0001U
#endif
static int memfd_create(const char *name, unsigned int flags)
{ return (int)syscall(__NR_memfd_create, name, flags); }
#define HAVE_MEMFD_CREATE 1
#endif
"""
    assert old in s
    p.write_text(s.replace(old, new, 1)); print("patched libffi closures.c (memfd syscall)")
PY
mkdir -p "$SRC/libffi-build"
if [ ! -f "$SRC/libffi-build/Makefile" ]; then
  (cd "$SRC/libffi-build" && CFLAGS="-fPIC -O2" ../libffi-3.4.6/configure \
    --host=armv7a-linux-androideabi --prefix="$SRC/libffi-install" \
    --enable-static --disable-shared --disable-docs \
    --disable-multi-os-directory)
fi
make -C "$SRC/libffi-build" -j1
make -C "$SRC/libffi-build" install

# --- libcurl-impersonate 2.5.0 superbuild (all deps static) ----------------
cmake -S "$SRC/curl-impersonate-2.5.0" -B "$SRC/impersonate-build" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$SRC/impersonate-install" \
  -DCMAKE_SYSTEM_NAME=Android -DCMAKE_ANDROID_NDK="$ANDROID_NDK_HOME" \
  -DCMAKE_ANDROID_ARCH_ABI=armeabi-v7a -DCMAKE_SYSTEM_VERSION=$API \
  -DANDROID_ABI=armeabi-v7a -DANDROID_PLATFORM=android-$API \
  -DSUBJOBS="$JOBS" -DCURL_IMPERSONATE_VERSION=2.5.0 -DUSE_LIBIDN2=OFF
cmake --build "$SRC/impersonate-build" --parallel "$JOBS"
cmake --install "$SRC/impersonate-build" --strip
cmake -P "$SRC/impersonate-build/CollectLicenses.cmake" || true

# Merge deps into one mega archive, same list/order as upstream Android
# release packaging (no libcares/libidn2 on Android). Result is a valid
# IMPERSONATE_BUILD_DIR for curl_cffi's scripts/build.py.
MEGA="$SRC/impersonate-mega"
mkdir -p "$MEGA/include"
cp -R "$SRC/impersonate-install/include/curl" "$MEGA/include/"
DEPLIB="$SRC/impersonate-build/deps/install/lib"
LIBS="libcurl-impersonate.a libz.a libzstd.a libbrotlidec.a libbrotlicommon.a
      libbrotlienc.a libnghttp2.a libnghttp3.a libngtcp2.a
      libngtcp2_crypto_boringssl.a libssl.a libcrypto.a"
ARCHIVES=""
for l in $LIBS; do
  if [ "$l" = libcurl-impersonate.a ]; then ARCHIVES="$ARCHIVES $SRC/impersonate-install/lib/$l";
  else ARCHIVES="$ARCHIVES $DEPLIB/$l"; fi
done
# shellcheck disable=SC2086
"$CC" -r -o "$MEGA/libcurl-impersonate.full.o" \
  -Wl,--whole-archive $ARCHIVES -Wl,--no-whole-archive
rm -f "$MEGA/libcurl-impersonate.a"
"$AR" rcs "$MEGA/libcurl-impersonate.a" "$MEGA/libcurl-impersonate.full.o"
rm -f "$MEGA/libcurl-impersonate.full.o"
cat > "$MEGA/libcurl-impersonate.pc" <<EOF
prefix=$MEGA
libdir=\${prefix}
includedir=\${prefix}/include
Name: libcurl-impersonate
Description: libcurl-impersonate 2.5.0 static mega archive (armeabi-v7a)
Version: 8.23.0
Libs: -L\${libdir} -lcurl-impersonate
Libs.private: -lm -ldl
Cflags: -I\${includedir} -DCURL_STATICLIB
EOF
ls -lh "$MEGA/libcurl-impersonate.a"

# --- _cffi_backend.so -------------------------------------------------------
"$CC" -O2 -fPIC -ffunction-sections -fdata-sections \
  -DFFI_BUILDING=1 -DUSE__THREAD -DHAVE_SYNC_SYNCHRONIZE \
  -I"$PYINC" -I"$SRC/libffi-install/include" \
  -c "$SRC/cffi-2.1.1/src/c/_cffi_backend.c" -o "$SRC/out/_cffi_backend.o"
"$CC" -shared -Wl,--gc-sections -Wl,-soname,_cffi_backend.so \
  -o "$SRC/out/_cffi_backend.so" "$SRC/out/_cffi_backend.o" \
  "$SRC/libffi-install/lib/libffi.a" \
  -L"$PYLIBDIR" -lpython3.11 -lm -ldl
"$STRIP" "$SRC/out/_cffi_backend.so"

# --- curl_cffi/_wrapper.so --------------------------------------------------
"$HOSTPY" - <<'PY'
from cffi import FFI
from pathlib import Path
root = Path("src-curl/curl_cffi-0.18.0")
ffi = FFI()
ffi.set_source("curl_cffi._wrapper", '#include "shim.h"', source_extension=".c",
               include_dirs=[str(root/"include"), str(root/"ffi")],
               sources=[str(root/"ffi/shim.c")])
ffi.cdef((root/"ffi/cdef.c").read_text())
ffi.emit_c_code("src-curl/out/_wrapper.c")
print("emitted src-curl/out/_wrapper.c")
PY
"$CC" -O2 -fPIC -ffunction-sections -fdata-sections \
  -I"$PYINC" -I"$SRC/curl_cffi-0.18.0/include" -I"$SRC/curl_cffi-0.18.0/ffi" \
  -c "$SRC/out/_wrapper.c" -o "$SRC/out/_wrapper.o"
"$CC" -O2 -fPIC -ffunction-sections -fdata-sections \
  -I"$PYINC" -I"$SRC/curl_cffi-0.18.0/include" -I"$SRC/curl_cffi-0.18.0/ffi" \
  -c "$SRC/curl_cffi-0.18.0/ffi/shim.c" -o "$SRC/out/shim.o"
# Static libc++/libc++abi instead of upstream -lc++ (which would need
# libc++_shared.so, not bundled by Chaquopy). BoringSSL is C++.
"$CXX" -shared -nostdlib++ -Wl,--gc-sections -Wl,-soname,_wrapper.so \
  -o "$SRC/out/_wrapper.so" "$SRC/out/_wrapper.o" "$SRC/out/shim.o" \
  -Wl,--whole-archive "$MEGA/libcurl-impersonate.a" -Wl,--no-whole-archive \
  -Wl,--start-group \
    "$SYSROOT/usr/lib/arm-linux-androideabi/libc++_static.a" \
    "$SYSROOT/usr/lib/arm-linux-androideabi/libc++abi.a" \
  -Wl,--end-group \
  -L"$PYLIBDIR" -lpython3.11 -lm -ldl
"$STRIP" "$SRC/out/_wrapper.so"
ls -lh "$SRC/out/_cffi_backend.so" "$SRC/out/_wrapper.so"

# --- assemble + validate wheels ---------------------------------------------
"$HOSTPY" - <<'PY'
import base64, csv, hashlib, io, pathlib, re, struct, subprocess, zipfile

ROOT = pathlib.Path.cwd(); SRC = ROOT/"src-curl"
TAG = "cp311-cp311-android_24_armeabi_v7a"
NDKBIN = ROOT/"tools/android-ndk-r27c/toolchains/llvm/prebuilt/linux-x86_64/bin"

def metadata(pkginfo):
    lines = [l for l in pkginfo.read_text().splitlines()
             if not l.startswith("Dynamic:")]
    return ("\n".join(lines) + "\n").encode()

def make_wheel(filename, distinfo, files):
    """files: dict arcname -> bytes. Adds METADATA/WHEEL/RECORD via caller."""
    record_name = f"{distinfo}/RECORD"
    rows = []
    out = ROOT/"dist"/filename
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            data = files[name]
            zi = zipfile.ZipInfo(name, date_time=(2026, 12, 31, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, data)
            digest = base64.urlsafe_b64encode(
                hashlib.sha256(data).digest()).rstrip(b"=").decode()
            rows.append((name, f"sha256={digest}", str(len(data))))
        rows.append((record_name, "", ""))
        buf = io.StringIO(); csv.writer(buf, lineterminator="\n").writerows(rows)
        zi = zipfile.ZipInfo(record_name, date_time=(2026, 12, 31, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        z.writestr(zi, buf.getvalue())
    print("wrote", out, out.stat().st_size,
          "sha256", hashlib.sha256(out.read_bytes()).hexdigest())
    return out

def distinfo_files(distinfo, pkginfo, entry_points, top_level, licenses):
    files = {
        f"{distinfo}/METADATA": metadata(pkginfo),
        f"{distinfo}/WHEEL": (
            "Wheel-Version: 1.0\nGenerator: build-curl-cffi.sh\n"
            "Root-Is-Purelib: false\nBuild: 0\n"
            f"Tag: {TAG}\n").encode(),
        f"{distinfo}/entry_points.txt": entry_points.read_bytes(),
        f"{distinfo}/top_level.txt": (top_level + "\n").encode(),
    }
    for arc, path in licenses.items():
        files[f"{distinfo}/licenses/{arc}"] = path.read_bytes()
    return files

# cffi wheel
cffi_src = SRC/"cffi-2.1.1"
files = {f"cffi/{p.name}": p.read_bytes()
         for p in sorted((cffi_src/"src/cffi").iterdir()) if p.is_file()}
files["_cffi_backend.so"] = (SRC/"out/_cffi_backend.so").read_bytes()
files.update(distinfo_files(
    "cffi-2.1.1.dist-info", cffi_src/"PKG-INFO",
    cffi_src/"src/cffi.egg-info/entry_points.txt", "cffi",
    {"LICENSE": cffi_src/"LICENSE",
     "LICENSE-libffi": SRC/"libffi-3.4.6/LICENSE"}))
cffi_wheel = make_wheel(f"cffi-2.1.1-0-{TAG}.whl", "cffi-2.1.1.dist-info", files)

# curl_cffi wheel
cc_src = SRC/"curl_cffi-0.18.0"
files = {}
for p in sorted((cc_src/"curl_cffi").rglob("*")):
    if p.is_file() and p.suffix in (".py", ".typed"):
        files[str(p.relative_to(cc_src))] = p.read_bytes()
files["curl_cffi/_wrapper.so"] = (SRC/"out/_wrapper.so").read_bytes()
licenses = {"LICENSE": cc_src/"LICENSE",
            "LICENSE-curl-impersonate": SRC/"curl-impersonate-2.5.0/LICENSE"}
licdir = SRC/"impersonate-build/licenses"
if licdir.is_dir():
    for p in sorted(licdir.iterdir()):
        if p.is_file():
            licenses[p.name] = p
files.update(distinfo_files(
    "curl_cffi-0.18.0.dist-info", cc_src/"PKG-INFO",
    cc_src/"curl_cffi.egg-info/entry_points.txt", "curl_cffi", licenses))
cc_wheel = make_wheel(f"curl_cffi-0.18.0-0-{TAG}.whl",
                      "curl_cffi-0.18.0.dist-info", files)

# validation: zip/RECORD, ELF ARM EABI5, DT_NEEDED, PyInit exports
ALLOWED = {"libpython3.11.so", "libc.so", "libm.so", "libdl.so", "liblog.so"}
for wheel, soname, pyinit in [
        (cffi_wheel, "_cffi_backend.so", "PyInit__cffi_backend"),
        (cc_wheel, "curl_cffi/_wrapper.so", "PyInit__wrapper")]:
    z = zipfile.ZipFile(wheel)
    assert z.testzip() is None, wheel
    rec = [n for n in z.namelist() if n.endswith("/RECORD")][0]
    rows = list(csv.reader(io.StringIO(z.read(rec).decode())))
    assert {r[0] for r in rows} == set(z.namelist()), (wheel, "RECORD names")
    for name, digest, size in rows:
        if not digest:
            continue
        data = z.read(name)
        want = "sha256=" + base64.urlsafe_b64encode(
            hashlib.sha256(data).digest()).rstrip(b"=").decode()
        assert digest == want and int(size) == len(data), (wheel, name)
    so = z.read(soname)
    assert so[:4] == b"\x7fELF" and so[4] == 1 and so[5] == 1, "ELF32 LE"
    e_machine, = struct.unpack_from("<H", so, 18)
    e_flags, = struct.unpack_from("<I", so, 36)
    assert e_machine == 40, f"e_machine={e_machine} (want ARM=40)"
    assert e_flags & 0xFF000000 == 0x05000000, f"e_flags={e_flags:#x} (want EABI5)"
    tmp = SRC/"out"/pathlib.Path(soname).name
    needed = re.findall(r"Shared library: \[([^\]]+)\]",
                        subprocess.check_output(
                            [str(NDKBIN/"llvm-readelf"), "-d", str(tmp)],
                            text=True))
    assert set(needed) <= ALLOWED, (soname, needed)
    dyn = subprocess.check_output([str(NDKBIN/"llvm-nm"), "-D", str(tmp)],
                                  text=True)
    assert re.search(rf" T {pyinit}$", dyn, re.M), (soname, pyinit)
    undef = sorted(set(re.findall(r" U (\S+)$", dyn, re.M)))
    print(f"OK {wheel.name}: {len(z.namelist())} files, {soname} "
          f"{len(so)} bytes ARM EABI5, DT_NEEDED={needed}, {pyinit} exported, "
          f"{len(undef)} undefined symbols")
print("ALL VALIDATION PASSED")
PY
sha256sum dist/cffi-2.1.1-0-cp311-cp311-android_24_armeabi_v7a.whl \
          dist/curl_cffi-0.18.0-0-cp311-cp311-android_24_armeabi_v7a.whl

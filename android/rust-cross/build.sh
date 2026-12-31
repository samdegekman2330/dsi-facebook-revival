#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export RUSTUP_HOME="$PWD/tools/rustup" CARGO_HOME="$PWD/tools/cargo"
export PATH="$PWD/tools/cargo/bin:$PWD/tools/venv/bin:$PATH"
export ANDROID_NDK_HOME="$PWD/tools/android-ndk-r27c" ANDROID_NDK_ROOT="$ANDROID_NDK_HOME"
export ANDROID_API_LEVEL=24
NDKBIN="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
export CARGO_TARGET_ARMV7_LINUX_ANDROIDEABI_LINKER="$NDKBIN/armv7a-linux-androideabi24-clang"
export CC_armv7_linux_androideabi="$NDKBIN/armv7a-linux-androideabi24-clang"
export CXX_armv7_linux_androideabi="$NDKBIN/armv7a-linux-androideabi24-clang++"
export AR_armv7_linux_androideabi="$NDKBIN/llvm-ar"
export RANLIB_armv7_linux_androideabi="$NDKBIN/llvm-ranlib"
export PYO3_CROSS=1 PYO3_CROSS_PYTHON_VERSION=3.11
export PYO3_CROSS_LIB_DIR="$PWD/target/cross-lib"
export PYO3_CROSS_INCLUDE_DIR="$PWD/target/include/python3.11"
cd src/pydantic_core-2.41.5
maturin build --release --target armv7-linux-androideabi \
  -i ../../tools/venv/bin/python3.11 --compatibility off --out ../../dist -j 4

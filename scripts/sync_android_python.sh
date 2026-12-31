#!/bin/sh
# Kopieer server-Python naar Android app (voorkom drift na wijzigingen)
set -eu
cd "$(dirname "$0")/.."
cp server.py server_tls.py ssl3_rc4.py server_mocks.py android/app/src/main/python/
cp scripts/instagram_backend.py scripts/make_containers.py android/app/src/main/python/
echo "Android Python gesynchroniseerd"

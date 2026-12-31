#!/bin/sh
# Wrapper rond scripts/setup.py. Alle argumenten gaan door:
#   ./scripts/setup.sh
#   ./scripts/setup.sh --from-github
#   ./scripts/setup.sh --dry-run
set -eu
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
exec "$PYTHON" scripts/setup.py "$@"

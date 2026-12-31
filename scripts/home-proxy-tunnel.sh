#!/bin/sh
# Reverse SSH tunnel: VPS 127.0.0.1:13128 -> thuis proxy 127.0.0.1:3128
# Draai dit op een THUISapparaat (thin client/Pi/PC), niet op de VPS.
# Proxy thuis (tinyproxy/squid) moet alleen localhost/LAN luisteren,
# nooit publiek. Zie SELF-HOSTING.md optie A.
#
# Pas aan via env of hieronder, zet geen echte adressen in git:
#   VPS_HOST=user@jouw-vps.example ./scripts/home-proxy-tunnel.sh
set -eu
VPS_HOST="${VPS_HOST:-user@jouw-vps.example}"
REMOTE_PORT="${REMOTE_PORT:-13128}"
PROXY_HOST="${PROXY_HOST:-127.0.0.1}"
PROXY_PORT="${PROXY_PORT:-3128}"

echo "Tunnel: VPS 127.0.0.1:${REMOTE_PORT} -> ${PROXY_HOST}:${PROXY_PORT} via ${VPS_HOST}"
echo "Backend op VPS: INSTA_PROXY=http://127.0.0.1:${REMOTE_PORT}"
exec ssh -N \
  -R "127.0.0.1:${REMOTE_PORT}:${PROXY_HOST}:${PROXY_PORT}" \
  -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  "$VPS_HOST"

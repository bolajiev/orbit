#!/usr/bin/env bash
# Start Orbit API + dashboard inside a container or Sprite.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export ORBIT_DATA_DIR="${ORBIT_DATA_DIR:-/data/orbit}"
mkdir -p "$ORBIT_DATA_DIR"

# Fly.io volumes are mounted root-owned. When started as root in a container,
# fix ownership of the durable data directory once, then drop to the non-root
# `orbit` user before launching either process.
if [ "$(id -u)" = "0" ] && id orbit >/dev/null 2>&1; then
  chown -R orbit:orbit "$ORBIT_DATA_DIR" 2>/dev/null || true
  exec setpriv --reuid=orbit --regid=orbit --init-groups "$0" "$@"
fi

API_PORT=8010
DASH_PORT="${ORBIT_DASHBOARD_PORT:-3010}"
API_PID=""
DASH_PID=""
cleanup() {
  for pid in "$DASH_PID" "$API_PID"; do
    if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[orbit] starting API on 127.0.0.1:${API_PORT} (data: ${ORBIT_DATA_DIR})"
PYTHON_BIN="${ORBIT_PYTHON:-}"
if [ -z "$PYTHON_BIN" ]; then
  if [ -x "$ROOT/.venv/bin/python" ]; then
    PYTHON_BIN="$ROOT/.venv/bin/python"
  else
    PYTHON_BIN="python3"
  fi
fi
"$PYTHON_BIN" -m uvicorn agent.main:app --host 127.0.0.1 --port "$API_PORT" --proxy-headers &
API_PID=$!

echo "[orbit] starting dashboard on 0.0.0.0:${DASH_PORT}"
if [ -f "$ROOT/apps/dashboard/server.js" ]; then
  (cd "$ROOT/apps/dashboard" && HOSTNAME=0.0.0.0 PORT="$DASH_PORT" exec node server.js) &
elif [ -f "$ROOT/apps/dashboard/.next/standalone/server.js" ]; then
  (cd "$ROOT/apps/dashboard/.next/standalone" && HOSTNAME=0.0.0.0 PORT="$DASH_PORT" exec node server.js) &
else
  (cd "$ROOT/apps/dashboard" && ORBIT_API_URL="http://127.0.0.1:${API_PORT}" exec node node_modules/next/dist/bin/next start -p "$DASH_PORT" -H 0.0.0.0) &
fi
DASH_PID=$!

wait -n "$API_PID" "$DASH_PID"

#!/usr/bin/env bash
# Start Orbit API + dashboard inside a container or Sprite.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

export ORBIT_DATA_DIR="${ORBIT_DATA_DIR:-/data/orbit}"
mkdir -p "$ORBIT_DATA_DIR"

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
(cd "$ROOT/apps/dashboard" && ORBIT_API_URL="http://127.0.0.1:${API_PORT}" exec node node_modules/next/dist/bin/next start -p "$DASH_PORT" -H 0.0.0.0) &
DASH_PID=$!

wait -n "$API_PID" "$DASH_PID"

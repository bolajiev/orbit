#!/usr/bin/env bash
# Start Orbit API and dashboard for local development.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "Missing .venv. Run scripts/bootstrap.sh first." >&2
  exit 1
fi
if [ ! -d "$ROOT/apps/dashboard/node_modules" ]; then
  echo "Missing dashboard dependencies. Run scripts/bootstrap.sh first." >&2
  exit 1
fi

API_PID=""
DASH_PID=""
cleanup() {
  for pid in "$DASH_PID" "$API_PID"; do
    if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Starting Orbit API on http://127.0.0.1:8010 …"
ORBIT_DATA_DIR="${ORBIT_DATA_DIR:-$ROOT/data}" \
ORBIT_PLANNER_MODE="${ORBIT_PLANNER_MODE:-heuristic}" \
"$ROOT/.venv/bin/python" -m uvicorn agent.main:app --host 127.0.0.1 --port 8010 &
API_PID=$!

echo "Starting Orbit dashboard on http://localhost:3010 …"
(cd "$ROOT/apps/dashboard" && ORBIT_API_URL="http://127.0.0.1:8010" exec ./node_modules/.bin/next dev -p 3010) &
DASH_PID=$!

echo ""
echo "Orbit is starting. Open http://localhost:3010"
echo "Seed a demo account with: .venv/bin/python scripts/seed_demo.py"
echo "Press Ctrl+C to stop."
wait

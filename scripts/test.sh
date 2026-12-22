#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

echo "== Backend tests (unit + integration) =="
.venv/bin/pytest tests/unit tests/integration -q

echo "== Dashboard typecheck =="
(cd apps/dashboard && npm run typecheck)

if [ ! -d apps/dashboard/.next ] || [ "${ORBIT_REBUILD_DASHBOARD:-0}" = "1" ]; then
  echo "== Dashboard production build =="
  (cd apps/dashboard && npm run build)
fi

if [ "${ORBIT_SKIP_E2E:-0}" = "1" ]; then
  echo "ORBIT_SKIP_E2E=1 — skipping Playwright browser tests."
  exit 0
fi

if ss -tln 2>/dev/null | grep -qE ':(8010|3010|8099)\b'; then
  echo "Ports 8010, 3010 or 8099 are already in use. Stop dev servers before running E2E." >&2
  exit 1
fi

TMP="$(mktemp -d /tmp/orbit-e2e-XXXXXX)"
export ORBIT_E2E_GATEWAY_URL="http://127.0.0.1:8099"
export ORBIT_DASHBOARD_URL="http://127.0.0.1:3010"
STUB_PID=""
API_PID=""
DASH_PID=""
cleanup() {
  for pid in "$DASH_PID" "$API_PID" "$STUB_PID"; do
    if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi
  done
  wait 2>/dev/null || true
  rm -rf "$TMP"
}
trap cleanup EXIT

echo "== Starting E2E gateway stub, API and dashboard =="
python3 tests/e2e/gateway_stub.py --port 8099 >"$TMP/gateway.log" 2>&1 &
STUB_PID=$!

ORBIT_DATA_DIR="$TMP/data" \
ORBIT_APP_ENV=test \
ORBIT_PLANNER_MODE=heuristic \
ORBIT_CONNECTOR_LIST_URL="http://127.0.0.1:8099/gateway/list" \
ORBIT_RESEARCH_TIMEOUT_SECONDS=15 \
ORBIT_SESSION_SECRET="e2e-session-secret-0123456789abcdef0123456789abcdef" \
ORBIT_INTERNAL_TOKEN="e2e-internal-token" \
"$ROOT/.venv/bin/python" -m uvicorn agent.main:app --host 127.0.0.1 --port 8010 >"$TMP/api.log" 2>&1 &
API_PID=$!

(cd apps/dashboard && exec ./node_modules/.bin/next start -p 3010) >"$TMP/dashboard.log" 2>&1 &
DASH_PID=$!

ready=0
for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8010/api/health >/dev/null 2>&1 && curl -fsS http://127.0.0.1:3010/login >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 0.5
done
if [ "$ready" != "1" ]; then
  echo "E2E servers failed to start." >&2
  echo "--- API log ---" >&2; cat "$TMP/api.log" >&2 || true
  echo "--- Dashboard log ---" >&2; cat "$TMP/dashboard.log" >&2 || true
  exit 1
fi

echo "== Playwright E2E tests =="
(cd tests/e2e && npx playwright test "$@")

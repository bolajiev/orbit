#!/usr/bin/env bash
# One-time local bootstrap: Python venv, backend deps, dashboard deps + build.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

echo "== Python virtualenv =="
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  uv venv "$ROOT/.venv" --python python3.12
fi
uv pip install --python "$ROOT/.venv/bin/python" \
  "fastapi>=0.115" "uvicorn[standard]>=0.30" "pydantic>=2.7" "pydantic-settings>=2.3" \
  "httpx>=0.27" "bcrypt>=4.1" "croniter>=3.0" "beautifulsoup4>=4.12" \
  "pytest>=8.0" "pytest-asyncio>=0.23"

echo "== Dashboard dependencies =="
(cd "$ROOT/apps/dashboard" && npm install --no-audit --no-fund)
(cd "$ROOT/apps/dashboard" && npm run build)

echo "== E2E test dependencies =="
(cd "$ROOT/tests/e2e" && npm install --no-audit --no-fund)
if [ -z "${ORBIT_CHROMIUM_PATH:-}" ]; then
  echo "Installing Playwright Chromium (or set ORBIT_CHROMIUM_PATH to an existing Chromium/Chrome binary)…"
  (cd "$ROOT/tests/e2e" && npx playwright install chromium) || echo "Playwright browser install failed — install a browser before running E2E." >&2
fi

if [ ! -f "$ROOT/.env" ] && [ -f "$ROOT/.env.example" ]; then
  cp "$ROOT/.env.example" "$ROOT/.env"
  echo "Copied .env.example to .env. Review ORBIT_* settings before production use."
fi

echo ""
echo "Bootstrap complete. Next:"
echo "  scripts/dev.sh                 # start API + dashboard"
echo "  .venv/bin/python scripts/seed_demo.py"
echo "  scripts/test.sh                # backend tests + typecheck + Playwright E2E"

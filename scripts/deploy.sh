#!/usr/bin/env bash
# Deploy Orbit INSIDE a Fly.io Sprites 2 Sprite (or compatible Ubuntu VM).
#
# Run from the Orbit repository root inside the Sprite, after copying/cloning
# the repo there and creating .env from .env.example:
#
#   bash scripts/deploy.sh
#
# This script is idempotent. It verifies the durable data directory, installs
# dependencies, builds the dashboard, symlinks the repo to /opt/orbit (for the
# default Sprite Automation command), and registers the HTTP service.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

if [ ! -f "$ROOT/.env" ]; then
  echo "Missing .env. Copy .env.example to .env and set ORBIT_* values first." >&2
  exit 1
fi

echo "== Checking toolchain =="
python3 --version
if ! python3 -c "import sys; assert sys.version_info >= (3, 12)" 2>/dev/null; then
  echo "Python 3.12+ is required (install it or use a Sprite image that provides it)." >&2
  exit 1
fi
node --version
npm --version

echo "== Preparing durable data directory =="
# Read ORBIT_DATA_DIR from .env without executing shell syntax from it.
ENV_DATA_DIR="$(grep -E '^ORBIT_DATA_DIR=' "$ROOT/.env" | tail -1 | cut -d= -f2- | tr -d '"' | tr -d "'" || true)"
DATA_DIR="${ORBIT_DATA_DIR:-${ENV_DATA_DIR:-/data/orbit}}"
if mkdir -p "$DATA_DIR" 2>/dev/null; then
  echo "Using durable data directory: $DATA_DIR"
else
  sudo mkdir -p "$DATA_DIR"
  sudo chown -R "$(id -un):$(id -gn)" "$DATA_DIR"
  echo "Using durable data directory (via sudo): $DATA_DIR"
fi
touch "$DATA_DIR/.write-test" && rm -f "$DATA_DIR/.write-test"
echo "Durable path is writable: $DATA_DIR"

echo "== Installing backend dependencies =="
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  python3 -m venv "$ROOT/.venv"
fi
"$ROOT/.venv/bin/python" -m pip install --upgrade pip >/dev/null
"$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements.txt" >/dev/null

echo "== Installing and building dashboard =="
(cd "$ROOT/apps/dashboard" && npm install --no-audit --no-fund)
(cd "$ROOT/apps/dashboard" && npm run build && cp -r .next/static .next/standalone/.next/static && cp -r public .next/standalone/public)

echo "== Linking /opt/orbit (default automation command path) =="
if [ "$ROOT" != "/opt/orbit" ]; then
  if [ -w /opt ] || [ ! -e /opt/orbit ]; then
    sudo ln -sfn "$ROOT" /opt/orbit 2>/dev/null || ln -sfn "$ROOT" /opt/orbit || true
  fi
fi

echo "== Registering Sprite HTTP service on port 3010 =="
if command -v sprite-env >/dev/null 2>&1; then
  # Base Sprite image: service starts at boot and wakes on HTTP requests.
  if sprite-env service register http --port 3010 --protocol http -- "$ROOT/scripts/start_prod.sh" 2>/tmp/orbit_service_register.err; then
    echo "Registered Sprite service 'http' on port 3010."
  else
    echo "Service registration returned an error (it may already exist):"
    cat /tmp/orbit_service_register.err || true
    echo "Inspect with: sprite-env service list"
  fi
else
  echo "sprite-env not found (not inside a Sprite?). Start with: $ROOT/scripts/start_prod.sh"
fi

cat <<EOF

Orbit deployment steps remaining:
  1. Start/restart the service if needed:  sprite-env service restart http  (or start_prod.sh)
  2. Make the Sprite URL reachable in your browser (private to org admins by default):
       fly sprites config update -o <org> <sprite> --url-auth public
     or open the private Sprite URL while signed in to Fly.io.
  3. Connect a real Sprites Connector in the Fly.io dashboard and grant this Sprite access:
       sprite-env connectors list
       sprite-env connectors find github
  4. Generate real connector evidence inside the Sprite:
       $ROOT/.venv/bin/python $ROOT/scripts/connector_proof.py --provider github
  5. Register/verify Sprite Automations credentials in .env
     (ORBIT_SPRITE_NAME + scoped ORBIT_SPRITES_TOKEN) and restart the service.
  6. Smoke test: curl -fsS http://127.0.0.1:3010/api/health
EOF

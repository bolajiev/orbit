#!/usr/bin/env sh
# Runs inside a Fly.io Sprite as the action of a Sprites Automation.
# Usage: /opt/orbit/scripts/run_schedule.sh <schedule_id>
# The internal trigger token is read from the runtime's 0600 token file and is
# never embedded in the automation command or logs.
set -eu

SCHEDULE_ID="$1"
DATA_DIR="${ORBIT_DATA_DIR:-/data/orbit}"
TOKEN_FILE="${ORBIT_INTERNAL_TOKEN_FILE:-$DATA_DIR/.internal_token}"
API_URL="${ORBIT_INTERNAL_API_URL:-http://127.0.0.1:8010}"

if [ ! -r "$TOKEN_FILE" ]; then
  echo "Orbit internal token file is not readable: $TOKEN_FILE" >&2
  exit 2
fi

TOKEN="$(cat "$TOKEN_FILE")"
curl -fsS -X POST "$API_URL/api/internal/schedules/$SCHEDULE_ID/trigger" \
  -H "X-Orbit-Internal: $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}' >/dev/null

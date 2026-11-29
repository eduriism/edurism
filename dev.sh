#!/usr/bin/env bash
# Run Edurism locally: backend (FastAPI, :8000, auto-reload) + frontend (Vite, :5173).
#
#   ./dev.sh             # with Bedrock (intake + on-demand translation), AWS profile "edurism"
#   ./dev.sh --no-ai     # without AWS: intake off (the start screen offers the map instead)
#
# AWS credentials come from the named profile (~/.aws/credentials, [edurism] by default;
# override with AWS_PROFILE=...). Nothing secret is read or written by this script.
# One-time setup: backend/.venv (pip install -r backend/requirements-dev.txt) and
# frontend/node_modules (npm ci); this script creates frontend/.env.local if it is missing.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

AI=1
[ "${1:-}" = "--no-ai" ] && AI=0

[ -x "$ROOT/backend/.venv/bin/uvicorn" ] || {
  echo "dev.sh: backend/.venv missing. Run: cd backend && python3.11 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt" >&2
  exit 1
}
[ -d "$ROOT/frontend/node_modules" ] || {
  echo "dev.sh: frontend/node_modules missing. Run: cd frontend && npm ci" >&2
  exit 1
}
[ -f "$ROOT/frontend/.env.local" ] || echo "VITE_API_BASE_URL=http://127.0.0.1:8000" > "$ROOT/frontend/.env.local"

if [ "$AI" = 1 ]; then
  export AWS_PROFILE="${AWS_PROFILE:-edurism}"
  export AWS_REGION="${AWS_REGION:-eu-west-1}"
  export BEDROCK_MODEL_ID="${BEDROCK_MODEL_ID:-eu.anthropic.claude-haiku-5-5}"
  # No DynamoDB locally: on-demand translations are cached in memory.
  export LOCAL_TRANSLATION_CACHE=true
else
  export BEDROCK_MODEL_ID=""
fi

cleanup() { kill 0 2>/dev/null || true; }
trap cleanup EXIT INT TERM

(cd "$ROOT/backend" && .venv/bin/uvicorn app.main:app --reload --port 8000) &
(cd "$ROOT/frontend" && npm run dev -- --port 5173 --strictPort) &
echo "dev.sh: frontend http://localhost:5173  backend http://127.0.0.1:8000 (Ctrl+C stops both)"
wait

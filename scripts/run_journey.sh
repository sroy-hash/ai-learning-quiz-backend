#!/bin/bash
# The full journey: demo database, API, worker and website on their own ports, then the browser test.
#
#   scripts/run_journey.sh          with a stand-in for the AI model (about a minute; also used by CI)
#   scripts/run_journey.sh real     with the AI provider from .env (slow on a laptop)
#
# Needs DATABASE_URL and JWT_SECRET (from .env or the environment), and a local PostgreSQL with pgvector.
# It deletes and recreates only the database ai_learning_demo_journey. JOURNEY_KEEP=1 leaves everything running.
set -u
cd "$(dirname "$0")/.." || exit 1
MODE="${1:-stand-in}"
PYTHON="${PYTHON:-python}"
[ -x .venv/bin/python ] && PYTHON=.venv/bin/python
LOGS="${JOURNEY_LOGS:-$(mktemp -d)}"
API_PORT=8099
WEB_PORT=5199
AI_PORT=11599
PIDS=""
command -v node > /dev/null || { echo "Node.js is not on the PATH."; exit 1; }

stop() {
  [ "${JOURNEY_KEEP:-0}" = 1 ] && { echo "Still running: $PIDS"; return; }
  for pid in $PIDS; do kill "$pid" 2>/dev/null; done
}
trap stop EXIT

wait_for() { # url, name
  for _ in $(seq 1 60); do
    curl -sf -o /dev/null "$1" && return
    sleep 1
  done
  echo "$2 did not start; see $LOGS"
  exit 1
}

export ENVIRONMENT=dev
export CORS_ORIGINS="http://127.0.0.1:$WEB_PORT" FRONTEND_URL="http://127.0.0.1:$WEB_PORT"
export UPLOAD_DIR="$LOGS/uploads"
export RATE_LIMIT_PER_MINUTE=600 # one test plays several people much faster than a person would
export SMTP_HOST=""
if [ "$MODE" != real ]; then
  "$PYTHON" tests/fake_ollama.py "$AI_PORT" > "$LOGS/ai.log" 2>&1 &
  PIDS="$PIDS $!"
  export LLM_PROVIDER=ollama EMBEDDING_PROVIDER=ollama JUDGE_PROVIDER=ollama
  export OLLAMA_HOST="http://127.0.0.1:$AI_PORT" OLLAMA_EMBEDDING_DIMENSIONS=1536 UPLOAD_AI_INJECTION_CHECK=true
  wait_for "$OLLAMA_HOST/" "The stand-in model"
fi

"$PYTHON" -m scripts.demo_data --reset --database ai_learning_demo_journey || exit 1
DATABASE_URL="$("$PYTHON" -m scripts.demo_data --print-url --database ai_learning_demo_journey)" || exit 1
export DATABASE_URL

"$PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port "$API_PORT" > "$LOGS/api.log" 2>&1 &
PIDS="$PIDS $!"
"$PYTHON" -m app.worker > "$LOGS/worker.log" 2>&1 &
PIDS="$PIDS $!"
cd frontend || exit 1
VITE_DATA_MODE=live VITE_API_BASE_URL="http://127.0.0.1:$API_PORT/api/v1" \
  node node_modules/vite/bin/vite.js build --outDir "$LOGS/web" --emptyOutDir > "$LOGS/build.log" 2>&1 || { echo "Build failed; see $LOGS/build.log"; exit 1; }
node node_modules/vite/bin/vite.js preview --outDir "$LOGS/web" --host 127.0.0.1 --port "$WEB_PORT" --strictPort > "$LOGS/web.log" 2>&1 &
PIDS="$PIDS $!"
wait_for "http://127.0.0.1:$API_PORT/api/v1/health" API
wait_for "http://127.0.0.1:$WEB_PORT/" Website

[ "$MODE" = real ] && export AI_WAIT_MS="${AI_WAIT_MS:-900000}" JOURNEY_WORKERS="${JOURNEY_WORKERS:-1}"
export API_URL="http://127.0.0.1:$API_PORT"
export PLAYWRIGHT_OUTPUT="${PLAYWRIGHT_OUTPUT:-$LOGS/browser}"
node node_modules/@playwright/test/cli.js test -c playwright.live.config.ts ${JOURNEY_ARGS:-}
RESULT=$?
echo "Logs: $LOGS"
exit $RESULT

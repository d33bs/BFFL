#!/usr/bin/env bash
set -euo pipefail

API_HOST="${BFLB_HOST:-127.0.0.1}"
API_PORT="${BFLB_PORT:-9081}"
BFF_WEB_PORT="${BFF_WEB_PORT:-9001}"
if [[ -z "${BFLB_CONFIG:-}" && -f "config/rxrx19a.yaml" ]]; then
  export BFLB_CONFIG="config/rxrx19a.yaml"
fi

# shellcheck disable=SC1091
source scripts/setup_node_env.sh

port_in_use() {
  local port="$1"
  lsof -nP -iTCP:"${port}" -sTCP:LISTEN >/dev/null 2>&1
}

next_free_port() {
  local start_port="$1"
  local port="$start_port"
  while port_in_use "$port"; do
    port=$((port + 1))
  done
  echo "$port"
}

# Keep API pinned for BioFile Finder Localhost datasource compatibility.
if port_in_use "$API_PORT"; then
  echo "API port ${API_PORT} is already in use."
  echo "BioFile Finder Localhost expects this API port."
  echo "Stop the process using ${API_PORT}, or explicitly set BFLB_PORT and configure BFF to match."
  exit 1
fi
BFF_WEB_PORT="$(next_free_port "$BFF_WEB_PORT")"

echo "Running diff checks and auto-reindex where needed..."
bash scripts/bootstrap_manifests.sh
echo "Diff checks complete."

if [ ! -d "external/biofile-finder/.git" ]; then
  echo "BioFile Finder repo not found. Running clone step..."
  bash scripts/clone_biofile_finder.sh
fi

if [ ! -d "external/biofile-finder/node_modules" ]; then
  echo "BioFile Finder dependencies not found. Running install step..."
  bash scripts/install_biofile_finder.sh
fi

cat <<MSG
Starting BFFL full stack...

Backend API:
- http://${API_HOST}:${API_PORT}/file-explorer-service/health
- http://${API_HOST}:${API_PORT}/docs

Frontend (BFF web):
- http://${API_HOST}:${BFF_WEB_PORT}
Open this in your browser for the frontend experience: http://${API_HOST}:${BFF_WEB_PORT}

Runtime config override: ${BFLB_CONFIG:-none}
Config discovery glob: ${BFLB_CONFIG_GLOB:-config/*.yaml}
Press Ctrl+C to stop both services.
MSG

uv run uvicorn biofile_local_browser.api:app --host "$API_HOST" --port "$API_PORT" &
API_PID=$!

cleanup() {
  echo "Stopping services..."
  kill "$API_PID" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

cd external/biofile-finder
npm --prefix packages/web run start -- --port "$BFF_WEB_PORT"

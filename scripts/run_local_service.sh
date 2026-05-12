#!/usr/bin/env bash
set -euo pipefail

HOST="${BFLB_HOST:-127.0.0.1}"
PORT="${BFLB_PORT:-9081}"
CONFIG="${BFLB_CONFIG:-config/local.yaml}"

cat <<MSG
Starting BFFL local service...

Access URLs:
- Health: http://${HOST}:${PORT}/file-explorer-service/health
- Files:  http://${HOST}:${PORT}/file-explorer-service/files
- Schema: http://${HOST}:${PORT}/file-explorer-service/schema
- API docs: http://${HOST}:${PORT}/docs

Runtime config: ${CONFIG}
If BFLB_API_KEY is set, send header: x-api-key: <value>
MSG

exec uv run uvicorn biofile_local_browser.api:app --host "$HOST" --port "$PORT"

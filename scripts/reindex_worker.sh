#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

INTERVAL="${BFLB_REINDEX_INTERVAL:-300}"
LOG_DIR=".bffl"
LOG_FILE="$LOG_DIR/reindex-worker.log"
PID_FILE="$LOG_DIR/reindex-worker.pid"

mkdir -p "$LOG_DIR"

if [[ "${1:-}" == "start" ]]; then
  if [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "reindex worker already running (pid $(cat "$PID_FILE"))"
    exit 0
  fi

  nohup bash -lc '
    while true; do
      date "+%Y-%m-%d %H:%M:%S | INFO | reindex-worker | diff check + bootstrap start"
      bash scripts/bootstrap_manifests.sh
      date "+%Y-%m-%d %H:%M:%S | INFO | reindex-worker | sleep '${INTERVAL}'s"
      sleep '${INTERVAL}'
    done
  ' >>"$LOG_FILE" 2>&1 &

  echo "$!" > "$PID_FILE"
  echo "reindex worker started (pid $!, interval ${INTERVAL}s, log $LOG_FILE)"
  exit 0
fi

if [[ "${1:-}" == "stop" ]]; then
  if [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    kill "$(cat "$PID_FILE")"
    rm -f "$PID_FILE"
    echo "reindex worker stopped"
  else
    echo "reindex worker is not running"
  fi
  exit 0
fi

if [[ "${1:-}" == "status" ]]; then
  if [[ -f "$PID_FILE" ]] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "reindex worker running (pid $(cat "$PID_FILE"))"
  else
    echo "reindex worker not running"
  fi
  exit 0
fi

echo "usage: scripts/reindex_worker.sh {start|stop|status}"
exit 1

#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-dev}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

PY=""
if [[ -x ".venv/bin/python" ]]; then
  PY=".venv/bin/python"
else
  if command -v python3 >/dev/null 2>&1; then
    python3 -m venv .venv
    PY=".venv/bin/python"
  elif command -v python >/dev/null 2>&1; then
    python -m venv .venv
    PY=".venv/bin/python"
  else
    echo "python3/python not found" >&2
    exit 1
  fi
fi

"$PY" -m pip install -r requirements.txt >/dev/null

mkdir -p out
PID_FILE="out/app.pid"
LOG_FILE="out/app.log"

is_running() {
  if [[ -f "$PID_FILE" ]]; then
    local pid
    pid="$(cat "$PID_FILE" || true)"
    if [[ -n "$pid" ]] && kill -0 "$pid" >/dev/null 2>&1; then
      return 0
    fi
  fi
  return 1
}

case "$MODE" in
  dev)
    exec "$PY" -u main.py --config config.yaml
    ;;
  prod)
    if is_running; then
      echo "already running (pid $(cat "$PID_FILE"))"
      exit 0
    fi
    nohup "$PY" -u main.py --config config.yaml >"$LOG_FILE" 2>&1 &
    echo $! >"$PID_FILE"
    echo "started (pid $!)"
    ;;
  stop)
    if is_running; then
      pid="$(cat "$PID_FILE")"
      kill "$pid" || true
      rm -f "$PID_FILE"
      echo "stopped"
    else
      echo "not running"
    fi
    ;;
  status)
    if is_running; then
      echo "running (pid $(cat "$PID_FILE"))"
    else
      echo "not running"
    fi
    ;;
  *)
    echo "usage: ./start.sh dev|prod|stop|status" >&2
    exit 2
    ;;
esac

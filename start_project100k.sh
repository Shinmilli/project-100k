#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="${PROJECT_DIR:-$HOME/project-100k}"
cd "$PROJECT_DIR"
if [[ ! -x ".venv/bin/uvicorn" ]]; then
  echo "ERROR: .venv/bin/uvicorn not found. Run bash install_project100k.sh first."
  exit 1
fi
exec .venv/bin/uvicorn main:app --reload --host 127.0.0.1 --port 8000

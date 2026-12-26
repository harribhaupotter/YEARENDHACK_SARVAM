#!/usr/bin/env bash
# Starts the site with the project's own Python, so it works from any folder and without activating anything.
# Usage: ./run.sh [port]
set -e
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || python3 -m venv .venv
.venv/bin/python -c "import numpy, fastapi, uvicorn, yaml, httpx" 2>/dev/null || .venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python -m uvicorn app.main:app --port "${1:-8001}"

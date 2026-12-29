#!/usr/bin/env bash
# Starts the site with a Python that has everything it needs. Works from any folder, with nothing to activate.
# Usage: ./run.sh [port]
set -e
cd "$(dirname "$0")"
ready() { [ -x "$1/bin/python" ] && "$1/bin/python" -c "import dotenv, fastapi, httpx, numpy, onnxruntime, uvicorn, websockets, yaml" 2>/dev/null; }

env=.venv
if ! ready $env; then
  env=.venv-game  # onnxruntime, which hears laughs and whispers, has no build for Python 3.15 yet
  if ! ready $env; then
    command -v uv >/dev/null || { echo "Install uv first: https://docs.astral.sh/uv/"; exit 1; }
    echo "First start: setting up a Python for the game. This takes about a minute."
    [ -x $env/bin/python ] || uv venv --python ">=3.11,<3.15" $env || { echo "Run this once, then start again: uv python install 3.13"; exit 1; }
    uv pip install -p $env -r requirements.txt
  fi
fi
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Made a settings file, .env. Add your SARVAM_API_KEY and TTS_MODEL there to hear live voices."
fi
port="${1:-8001}"
echo "Open http://127.0.0.1:$port in your browser. Press Ctrl+C to stop."
exec $env/bin/python -m uvicorn app.main:app --port "$port"

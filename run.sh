#!/usr/bin/env bash
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$ROOT/BACKEND"
FRONTEND="$ROOT/FRONTEND"

# ── Backend setup ──────────────────────────────────────────────
if [ ! -d "$BACKEND/.venv" ]; then
  echo "[backend] Creating virtualenv..."
  python3 -m venv "$BACKEND/.venv"
fi

source "$BACKEND/.venv/bin/activate"

echo "[backend] Installing dependencies..."
pip install -q -r "$BACKEND/requirements.txt"

if [ ! -f "$BACKEND/.env" ]; then
  cp "$BACKEND/.env.example" "$BACKEND/.env"
  echo "[backend] Created .env from .env.example"
fi

# ── Frontend setup ─────────────────────────────────────────────
if [ ! -d "$FRONTEND/node_modules" ]; then
  echo "[frontend] Installing npm dependencies..."
  npm --prefix "$FRONTEND" install
fi

# ── Free ports if already in use ──────────────────────────────
for PORT in 8077 5174; do
  PID=$(lsof -ti tcp:"$PORT" 2>/dev/null || true)
  if [ -n "$PID" ]; then
    echo "[run] Killing process on port $PORT (PID $PID)..."
    kill -9 $PID 2>/dev/null || true
  fi
done

# ── Launch both ────────────────────────────────────────────────
echo ""
echo "  Backend  → http://localhost:8077"
echo "  Frontend → http://localhost:5174"
echo ""
echo "  Press Ctrl+C to stop both."
echo ""

trap 'kill 0' INT TERM

uvicorn app.main:app --reload --port 8077 --app-dir "$BACKEND" &
npm --prefix "$FRONTEND" run dev &

wait

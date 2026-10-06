#!/bin/bash
# scripts/dev.sh
set -e

# Change directory to the workspace root
cd "$(dirname "$0")/.."

# Activate virtualenv if it exists
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

# Ensure a JWT secret exists (config.py has no default on purpose).
if ! grep -q "^JWT_SECRET=" .env 2>/dev/null; then
    echo "JWT_SECRET=$(openssl rand -hex 32)" >> .env
    echo "Generated JWT_SECRET into .env"
fi

PREVIEW_PORT="${PREVIEW_PORT:-8001}"

# Apply migrations
alembic upgrade head

# Trap signals to cleanly stop child processes
trap "kill -TERM \$BACKEND_PID \$FRONTEND_PID \$PREVIEW_PID 2>/dev/null; exit 0" SIGINT SIGTERM

echo "Starting FastAPI backend on port 8000..."
uvicorn backend.trivia.main:app --reload --reload-dir backend/trivia --port 8000 &
BACKEND_PID=$!

echo "Starting preview app (dedicated origin) on port ${PREVIEW_PORT}..."
uvicorn backend.trivia.preview_app:app --reload --reload-dir backend/trivia --port "$PREVIEW_PORT" &
PREVIEW_PID=$!

echo "Starting Next.js frontend on port 3000..."
(cd frontend && NEXT_PUBLIC_PREVIEW_ORIGIN="http://127.0.0.1:${PREVIEW_PORT}" npm run dev -- -p 3000) &
FRONTEND_PID=$!

# Wait for background jobs
wait -n $BACKEND_PID $FRONTEND_PID $PREVIEW_PID

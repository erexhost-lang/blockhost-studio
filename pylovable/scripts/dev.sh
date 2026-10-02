#!/bin/bash
# scripts/dev.sh
set -e

# Change directory to the workspace root
cd "$(dirname "$0")/.."

# Activate virtualenv if it exists
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

# Apply migrations
alembic upgrade head

# Trap signals to cleanly stop child processes
trap "kill -TERM \$BACKEND_PID \$FRONTEND_PID 2>/dev/null; exit 0" SIGINT SIGTERM

echo "Starting FastAPI backend on port 8000..."
uvicorn backend.trivia.main:app --reload --reload-dir backend/trivia --port 8000 &
BACKEND_PID=$!

echo "Starting Next.js frontend on port 3000..."
(cd frontend && npm run dev -- -p 3000) &
FRONTEND_PID=$!

# Wait for background jobs
wait -n $BACKEND_PID $FRONTEND_PID

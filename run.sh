#!/bin/bash
# tGD-Agent launcher: starts backend (:8000) and frontend (:3000)
# Usage: bash run.sh
set -e
cd "$(dirname "$0")"

# Start backend
bash start_backend.sh &
BACK_PID=$!
echo "Backend started (pid $BACK_PID)"

# Wait for backend to be ready
for i in {1..20}; do
  if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
    echo "✅ Backend ready on :8000"
    break
  fi
  sleep 1
done

# Start frontend
cd frontend
npx next dev --port 3000 2>&1

# Cleanup
kill $BACK_PID 2>/dev/null || true

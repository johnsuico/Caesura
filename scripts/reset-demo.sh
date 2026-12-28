#!/usr/bin/env bash
# One-command demo reset (Linux/macOS): wipe volumes, rebuild, migrate, seed.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "Tearing down containers and volumes..."
docker compose down -v

echo "Building and starting stack..."
docker compose up -d --build

echo "Waiting for backend health..."
for i in $(seq 1 60); do
  if curl -fsS http://localhost:8000/api/health/ >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "Seeding demo data..."
docker compose exec -T backend python manage.py seed_demo --reset

echo "Done. Frontend: http://localhost:4200  Backend: http://localhost:8000/api/"

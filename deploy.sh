#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Simple Issue Tracker - Deployment Script for VPS
# ==============================================================================

echo ">>> [1/4] Checking environment configuration..."
if [ ! -f .env ]; then
    echo "ERROR: .env file not found! Copying .env.example..."
    cp .env.example .env
    echo "Please configure .env with real production secrets and domain, then re-run deploy.sh."
    exit 1
fi

echo ">>> [2/4] Pulling latest images & building app container..."
docker compose build app

echo ">>> [3/5] Starting PostgreSQL database..."
docker compose up -d postgres

echo ">>> [4/5] Running Alembic database migrations..."
docker compose run --rm app alembic upgrade head

echo ">>> [5/5] Starting Application and Caddy..."
docker compose up -d

echo "=========================================================="
echo " Deployment completed successfully!"
echo " Health check: http://localhost:8000/health"
echo "=========================================================="

#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Simple Issue Tracker - Deployment Script for VPS
# Run from the repository root on the server: ./deploy.sh
# ==============================================================================

env_value() {
    # Read one KEY=value from .env without executing the file
    { grep -E "^$1=" .env || true; } | tail -n1 | cut -d= -f2- | sed -e 's/^["'\'']//' -e 's/["'\'']$//'
}

echo ">>> [1/5] Checking environment configuration..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "ERROR: .env was missing, a copy of .env.example has been created."
    echo "Fill in real secrets, DOMAIN and ENVIRONMENT=production, then re-run ./deploy.sh."
    exit 1
fi
if [ "$(env_value ENVIRONMENT)" != "production" ]; then
    echo "ERROR: set ENVIRONMENT=production in .env (enables Secure cookies and secret checks)."
    exit 1
fi
if [ -z "$(env_value DOMAIN)" ] || [ "$(env_value DOMAIN)" = "localhost" ]; then
    echo "ERROR: set DOMAIN in .env to the public domain pointing at this server."
    exit 1
fi

echo ">>> [2/5] Building app image..."
docker compose build app

echo ">>> [3/5] Starting PostgreSQL..."
docker compose up -d --wait postgres

echo ">>> [4/5] Backing up and migrating the database..."
if [ -n "$(docker compose exec -T postgres psql -U "$(env_value POSTGRES_USER)" -d "$(env_value POSTGRES_DB)" -tAc "SELECT 1 FROM information_schema.tables WHERE table_name='alembic_version'" 2>/dev/null)" ]; then
    ./backup.sh
else
    echo "    Fresh database, skipping pre-migration backup."
fi
docker compose run --rm app alembic upgrade head

echo ">>> [5/5] Starting application and Caddy..."
docker compose up -d --wait

echo "=========================================================="
echo " Deployment completed."
docker compose exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health', timeout=4).read().decode())"
echo " Public URL: https://$(env_value DOMAIN)"
echo "=========================================================="

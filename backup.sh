#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Simple Issue Tracker - Comprehensive Backup Script (Database & Uploads)
# ==============================================================================

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
DB_BACKUP_FILE="${BACKUP_DIR}/issue_tracker_db_${TIMESTAMP}.sql.gz"
UPLOADS_BACKUP_FILE="${BACKUP_DIR}/issue_tracker_uploads_${TIMESTAMP}.tar.gz"

mkdir -p "${BACKUP_DIR}"

echo ">>> Starting system backup at $(date)..."

# Source environment variables if available
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

POSTGRES_USER="${POSTGRES_USER:-postgres}"
POSTGRES_DB="${POSTGRES_DB:-issue_tracker}"

# 1. Backup PostgreSQL Database
echo ">>> 1/2 Dumping PostgreSQL database..."
docker compose exec -T postgres pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" | gzip > "${DB_BACKUP_FILE}"
echo "    Database backup: ${DB_BACKUP_FILE} ($(du -h "${DB_BACKUP_FILE}" | cut -f1))"

# 2. Backup Uploads Storage Volume
echo ">>> 2/2 Archiving attachments storage..."
if docker compose ps app >/dev/null 2>&1; then
    docker compose exec -T app tar -czf - -C /data uploads 2>/dev/null > "${UPLOADS_BACKUP_FILE}" || \
    docker run --rm -v simple-issue-tracker_uploads_data:/data alpine tar -czf - -C /data . > "${UPLOADS_BACKUP_FILE}"
elif [ -d "data/uploads" ]; then
    tar -czf "${UPLOADS_BACKUP_FILE}" -C data uploads
else
    echo "    (Warning: uploads storage not found, skipping archive)"
fi

if [ -f "${UPLOADS_BACKUP_FILE}" ]; then
    echo "    Uploads backup: ${UPLOADS_BACKUP_FILE} ($(du -h "${UPLOADS_BACKUP_FILE}" | cut -f1))"
fi

# Rotate backups: keep only last 14 days of backups
find "${BACKUP_DIR}" -type f -name "issue_tracker_*.gz" -mtime +14 -delete || true

echo ">>> Backup completed successfully at $(date)."
echo ""
echo "=== RESTORE INSTRUCTIONS ==="
echo "1. Restore Database:"
echo "   gunzip < ${DB_BACKUP_FILE} | docker compose exec -T postgres psql -U ${POSTGRES_USER} -d ${POSTGRES_DB}"
echo "2. Restore Uploads Volume:"
echo "   docker run --rm -i -v simple-issue-tracker_uploads_data:/data alpine tar -xzf - -C /data < ${UPLOADS_BACKUP_FILE}"

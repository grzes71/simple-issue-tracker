#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Simple Issue Tracker - Backup Script (database + uploads)
# Run from the repository root. Optional off-site copy: set BACKUP_RCLONE_REMOTE
# in .env (e.g. "ovh-s3:issue-tracker-backups") and configure rclone once.
# ==============================================================================

cd "$(dirname "$0")"

env_value() {
    # Read one KEY=value from .env without executing the file
    [ -f .env ] || return 0
    { grep -E "^$1=" .env || true; } | tail -n1 | cut -d= -f2- | sed -e 's/^["'\'']//' -e 's/["'\'']$//'
}

BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
POSTGRES_USER="$(env_value POSTGRES_USER)"; POSTGRES_USER="${POSTGRES_USER:-postgres}"
POSTGRES_DB="$(env_value POSTGRES_DB)"; POSTGRES_DB="${POSTGRES_DB:-issue_tracker}"
RCLONE_REMOTE="${BACKUP_RCLONE_REMOTE:-$(env_value BACKUP_RCLONE_REMOTE)}"

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
DB_BACKUP_FILE="${BACKUP_DIR}/issue_tracker_db_${TIMESTAMP}.sql.gz"
UPLOADS_BACKUP_FILE="${BACKUP_DIR}/issue_tracker_uploads_${TIMESTAMP}.tar.gz"

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"
umask 077

echo ">>> Backup started at $(date)"

echo ">>> 1/3 Dumping PostgreSQL database..."
docker compose exec -T postgres pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --clean --if-exists | gzip > "${DB_BACKUP_FILE}"
echo "    ${DB_BACKUP_FILE} ($(du -h "${DB_BACKUP_FILE}" | cut -f1))"

echo ">>> 2/3 Archiving attachments..."
docker compose run --rm --no-deps -T --entrypoint tar app -czf - -C /data uploads > "${UPLOADS_BACKUP_FILE}"
echo "    ${UPLOADS_BACKUP_FILE} ($(du -h "${UPLOADS_BACKUP_FILE}" | cut -f1))"

echo ">>> 3/3 Rotation and off-site copy..."
find "${BACKUP_DIR}" -type f -name "issue_tracker_*.gz" -mtime +"${RETENTION_DAYS}" -delete
if [ -n "${RCLONE_REMOTE}" ]; then
    rclone copy "${BACKUP_DIR}" "${RCLONE_REMOTE}" --include "issue_tracker_*_${TIMESTAMP}.*"
    echo "    Copied to ${RCLONE_REMOTE}"
else
    echo "    BACKUP_RCLONE_REMOTE not set: backups are only on this server."
fi

echo ">>> Backup completed at $(date)"
echo ""
echo "=== RESTORE ==="
echo "Database: gunzip < ${DB_BACKUP_FILE} | docker compose exec -T postgres psql -U ${POSTGRES_USER} -d ${POSTGRES_DB}"
echo "Uploads:  docker compose run --rm --no-deps -T --entrypoint tar app -xzf - -C /data < ${UPLOADS_BACKUP_FILE}"

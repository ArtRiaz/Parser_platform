#!/bin/bash
# Database backup script

set -e

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/backup_${TIMESTAMP}.sql"

mkdir -p "$BACKUP_DIR"

echo "Creating database backup..."

# Use pg_dump if DATABASE_URL is set
if [ -n "$DATABASE_URL" ]; then
    pg_dump "$DATABASE_URL" > "$BACKUP_FILE"
    echo "Backup created: $BACKUP_FILE"
else
    echo "ERROR: DATABASE_URL not set"
    exit 1
fi





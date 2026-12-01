#!/bin/sh
# Back up the production database and all stored files (uploads and generated PDFs).
# Run on the server from the project folder:   sh deploy/backup.sh /path/to/backups
# Restore notes are in README.md ("Backups and restore").
set -eu
DEST="${1:?usage: backup.sh <backup folder>}"
STAMP="$(date +%Y%m%d-%H%M%S)"
COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env.production"
mkdir -p "$DEST"

# 1. Database: a consistent custom-format dump (readable by pg_restore).
$COMPOSE exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$DEST/cbm-db-$STAMP.dump"

# 2. Files volume: papers, posters, logos, cover images and generated PDFs.
$COMPOSE run --rm --no-deps -v "$(cd "$DEST" && pwd)":/backup --entrypoint sh api \
  -c "tar -czf /backup/cbm-files-$STAMP.tar.gz -C /data ."

echo "Backup written: $DEST/cbm-db-$STAMP.dump and $DEST/cbm-files-$STAMP.tar.gz"

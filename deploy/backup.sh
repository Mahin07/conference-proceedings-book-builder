#!/bin/sh
# Back up the production database and all stored files (uploads and generated PDFs).
# Run on the server from the project folder:   sh deploy/backup.sh /path/to/backups
# Restore steps: docs/DEPLOYMENT.md, section "Backups and restore".
set -eu
DEST="${1:?usage: backup.sh <backup folder>}"
STAMP="$(date +%Y%m%d-%H%M%S)"
COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env.production"
mkdir -p "$DEST"

# 1. Database: a consistent custom-format dump (readable by pg_restore).
$COMPOSE exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$DEST/cbm-db-$STAMP.dump"

# 2. Files volume: papers, posters, logos, cover images and generated PDFs.
#    The archive is streamed out of the container and written by this shell, because the
#    container runs as an unprivileged user that cannot write into the (usually root-owned)
#    backup folder on the host.
$COMPOSE run --rm --no-deps -T --entrypoint tar api -czf - -C /data . > "$DEST/cbm-files-$STAMP.tar.gz"
gzip -t "$DEST/cbm-files-$STAMP.tar.gz"   # fail loudly on a truncated archive

echo "Backup written: $DEST/cbm-db-$STAMP.dump and $DEST/cbm-files-$STAMP.tar.gz"

# 3. Optional retention: with BACKUP_KEEP_DAYS=N, backups in this folder older than N days are
#    removed, only after the new backup above succeeded. Unset (the default) keeps everything.
if [ -n "${BACKUP_KEEP_DAYS:-}" ]; then
  case "$BACKUP_KEEP_DAYS" in
    ''|*[!0-9]*|0) echo "BACKUP_KEEP_DAYS must be a whole number of days (1 or more); nothing removed." >&2; exit 1 ;;
  esac
  find "$DEST" -maxdepth 1 -type f \( -name 'cbm-db-*.dump' -o -name 'cbm-files-*.tar.gz' \) \
    -mtime +"$BACKUP_KEEP_DAYS" -print -exec rm -f {} +
fi

#!/bin/sh
# Back up the production database and all stored files (uploads and generated PDFs).
# Run on the server from the project folder:   sh deploy/backup.sh /path/to/backups
# Restore steps: docs/DEPLOYMENT.md, section "Backups and restore".
#
# Files are written under temporary names and renamed only when they are complete and checked,
# so a failed run never leaves something that looks like a good backup. Backups hold all user
# data (including password hashes): they are created readable by their owner only.
# CBM_COMPOSE overrides the Compose command (default: the production stack in this folder).
set -eu
DEST="${1:?usage: backup.sh <backup folder>}"
STAMP="$(date +%Y%m%d-%H%M%S)"
COMPOSE="${CBM_COMPOSE:-docker compose -f docker-compose.prod.yml --env-file .env.production}"
DB_FILE="$DEST/cbm-db-$STAMP.dump"
FILES_FILE="$DEST/cbm-files-$STAMP.tar.gz"
umask 077
mkdir -p "$DEST"
trap 'rm -f "$DB_FILE.partial" "$FILES_FILE.partial"' EXIT

# 1. Database: a consistent custom-format dump (readable by pg_restore), then checked by listing
#    its contents with pg_restore inside the database container.
# shellcheck disable=SC2086,SC2016
$COMPOSE exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$DB_FILE.partial"
# shellcheck disable=SC2086
$COMPOSE exec -T db pg_restore --list < "$DB_FILE.partial" > /dev/null

# 2. Files volume: papers, posters, logos, cover images and generated PDFs.
#    The archive is streamed out of the container and written by this shell, because the
#    container runs as an unprivileged user that cannot write into the (usually root-owned)
#    backup folder on the host.
# shellcheck disable=SC2086
$COMPOSE run --rm --no-deps -T --entrypoint tar api -czf - -C /data . > "$FILES_FILE.partial"
gzip -t "$FILES_FILE.partial"   # fail loudly on a truncated archive

mv "$DB_FILE.partial" "$DB_FILE"
mv "$FILES_FILE.partial" "$FILES_FILE"
echo "Backup written: $DB_FILE and $FILES_FILE"

# 3. Optional retention: with BACKUP_KEEP_DAYS=N, backups in this folder older than N days are
#    removed, only after the new backup above succeeded. Unset (the default) keeps everything.
if [ -n "${BACKUP_KEEP_DAYS:-}" ]; then
  case "$BACKUP_KEEP_DAYS" in
    ''|*[!0-9]*|0) echo "BACKUP_KEEP_DAYS must be a whole number of days (1 or more); nothing removed." >&2; exit 1 ;;
  esac
  find "$DEST" -maxdepth 1 -type f \( -name 'cbm-db-*.dump' -o -name 'cbm-files-*.tar.gz' \) \
    -mtime +"$BACKUP_KEEP_DAYS" -print -exec rm -f {} +
fi

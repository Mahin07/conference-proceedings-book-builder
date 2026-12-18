#!/bin/sh
# Upgrade a running server to another version of the code, with a backup and a live check:
#
#   sh deploy/update.sh https://books.example.edu            # newest commit of origin/main
#   sh deploy/update.sh https://books.example.edu v1.1.0     # a tag, branch or commit
#
# Steps: 1. back up the database and files (deploy/backup.sh), 2. switch the code to the new
# version, 3. rebuild and restart (the migrate service upgrades the database first), 4. wait until
# the site is ready and run deploy/smoke-test.sh against it.
#
# If the check fails:
#   * and the new version contains no database migration, the previous version is put back and
#     started again automatically (no data is touched);
#   * and the new version DID change the database, nothing is undone automatically. The script
#     prints the commands to go back; see docs/DEPLOYMENT.md, "Rolling back".
#
# Environment: BACKUP_DIR (default /var/backups/cbm), SMOKE_CURL_OPTS (passed to smoke-test.sh).
set -eu
SITE="${1:-}"
REF="${2:-origin/main}"
if [ -z "$SITE" ]; then echo "usage: $0 https://your-site [git ref]" >&2; exit 2; fi
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/cbm}"
COMPOSE="${CBM_COMPOSE:-docker compose -f docker-compose.prod.yml --env-file .env.production}"
MIGRATIONS="backend/alembic/versions"

log() { echo "$(date -u +%FT%TZ) $*"; }

wait_until_ready() {
  tries=0
  while [ $tries -lt 36 ]; do   # up to 3 minutes
    # shellcheck disable=SC2086
    if curl -sS ${SMOKE_CURL_OPTS:-} --max-time 10 "$SITE/api/health/ready" 2>/dev/null | grep -q '"status":"ready"'; then
      return 0
    fi
    tries=$((tries + 1)); sleep 5
  done
  return 1
}

start_and_check() {  # start_and_check <commit running before> <commit now checked out>
  # shellcheck disable=SC2086
  $COMPOSE up -d --build --remove-orphans || return 1
  # The proxy reads deploy/Caddyfile through a file mount, which "up" does not refresh.
  if ! git diff --quiet "$1" "$2" -- deploy/Caddyfile; then
    log "deploy/Caddyfile changed: restarting the proxy so it reads the new file"
    # shellcheck disable=SC2086
    $COMPOSE restart proxy || return 1
  fi
  wait_until_ready && sh deploy/smoke-test.sh "$SITE"
}

if [ ! -f .env.production ]; then echo ".env.production is missing (see deploy/make-env.sh)" >&2; exit 1; fi
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "Tracked files were changed on this server. Commit, stash or discard those changes first:" >&2
  git status --short --untracked-files=no >&2
  exit 1
fi

OLD="$(git rev-parse HEAD)"
git fetch --quiet --tags origin
NEW="$(git rev-parse --verify --quiet "$REF^{commit}" || true)"
if [ -z "$NEW" ]; then echo "Unknown version: $REF" >&2; exit 1; fi
if [ "$OLD" = "$NEW" ]; then log "Already running $NEW. Nothing to do."; exit 0; fi

log "Updating $(git rev-parse --short "$OLD") -> $(git rev-parse --short "$NEW") ($REF)"
log "1/4 Backing up to $BACKUP_DIR"
sh deploy/backup.sh "$BACKUP_DIR"
echo "$OLD" > .deploy-previous-commit

log "2/4 Switching the code"
git checkout --quiet --detach "$NEW"

log "3/4 Rebuilding and restarting (database migrations run first)"
log "4/4 Checking the live site"
if start_and_check "$OLD" "$NEW"; then
  log "Update finished: now running $(git rev-parse --short "$NEW"). Previous version: $(git rev-parse --short "$OLD")."
  exit 0
fi

log "The new version did not pass its checks."
if git diff --quiet "$OLD" "$NEW" -- "$MIGRATIONS"; then
  log "It contains no database migration, so the previous version is being restored."
  git checkout --quiet --detach "$OLD"
  if start_and_check "$NEW" "$OLD"; then
    log "Previous version $(git rev-parse --short "$OLD") is running again. No data was changed."
  else
    log "The previous version also failed its checks. Look at: $COMPOSE logs --tail 200 api migrate proxy"
  fi
  exit 1
fi

# shellcheck disable=SC2012  # our own timestamped file names
latest_dump="$(ls -t "$BACKUP_DIR"/cbm-db-*.dump 2>/dev/null | head -n 1 || true)"
# shellcheck disable=SC2012
latest_files="$(ls -t "$BACKUP_DIR"/cbm-files-*.tar.gz 2>/dev/null | head -n 1 || true)"
cat <<EOF
The new version changed the database (files under $MIGRATIONS differ), so nothing was undone
automatically. The site is still on the new version. Choose one:

  A. Fix forward: read the logs, fix the cause, run this script again.
       $COMPOSE logs --tail 200 api migrate

  B. Go back to the previous version AND the database/files from the backup taken a few minutes
     ago. This replaces the live database: anything saved on the site since the backup is lost.
     Commands:
       git checkout --detach $OLD
       $COMPOSE stop api web
       $COMPOSE exec -T db sh -c 'dropdb --force -U "\$POSTGRES_USER" "\$POSTGRES_DB" && createdb -U "\$POSTGRES_USER" "\$POSTGRES_DB"'
       $COMPOSE exec -T db sh -c 'pg_restore -U "\$POSTGRES_USER" -d "\$POSTGRES_DB"' < $latest_dump
       $COMPOSE run --rm --no-deps -T --entrypoint tar api -xzf - -C /data < $latest_files
       $COMPOSE up -d --build
       sh deploy/smoke-test.sh $SITE
EOF
exit 1

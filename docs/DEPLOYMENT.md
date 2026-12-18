# Deployment guide

This guide covers a single-server production deployment with Docker Compose, a local trial on
Windows with Docker Desktop, backups, upgrades, monitoring and troubleshooting. For the choice of
cloud provider, costs and the step-by-step plan, see [CLOUD_DEPLOYMENT_PLAN.md](CLOUD_DEPLOYMENT_PLAN.md).

**What has been verified, and where.** The production stack (`docker-compose.prod.yml`) has been
built and tested end to end on Linux (Docker Engine 29, Compose v5) with `SITE_ADDRESS=localhost`.
That covers HTTPS through Caddy's internal certificate, migrations, the API and browser
end-to-end suites, backup and restore, `deploy/smoke-test.sh` and `deploy/update.sh` (including
its rollback). `deploy/server-setup.sh` has been checked but not yet run on a real cloud server,
and no real domain has been used yet. **It has not been run on Windows or Docker Desktop**:
no Windows machine was available. The Windows steps below use the same Compose files and standard
Docker Desktop behaviour, but treat the first Windows run as a trial.

## 1. Requirements

| | Minimum | Notes |
|---|---|---|
| Server | 2 CPU, 4 GB RAM, 20 GB disk + space for uploads | Book generation holds a book in memory (roughly 4× the size of its images/papers). |
| Software | Docker Engine 24+ with Compose v2 | On Windows: Docker Desktop 4.x with the WSL 2 backend. |
| Network | Ports 80 and 443 reachable; a DNS name pointing at the server | Caddy obtains certificates automatically for a real domain. |
| Email (optional) | An SMTP account | For registration, activation, password-reset and staff-invitation emails. Without it, owners copy invitation links by hand. See [EMAIL.md](EMAIL.md). |

## 2. Configuration

On the server, create `.env.production` with new random secrets (generated on the server, never
printed):

```bash
sh deploy/make-env.sh books.example.edu
nano .env.production          # add the email settings and SUPPORT_EMAIL
```

Or copy `.env.production.example` to `.env.production` and fill in every value yourself.
`.env.production` holds secrets: never commit it (Git ignores it), never paste it into chat or
email, and keep it readable only by the administrator (`chmod 600 .env.production`). Every
setting is described in [ENVIRONMENT.md](ENVIRONMENT.md).

| Variable | Required | Purpose |
|---|---|---|
| `SITE_ADDRESS` | yes | The public host name, e.g. `books.example.edu` (or `localhost` for a trial). |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | yes | Database created on first start. Use a long random password. |
| `JWT_SECRET` | yes | At least 32 random characters: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Changing it signs everyone out. |
| `SMTP_*` | no | Outgoing email; check it with `python -m app.send_test_email you@your-domain`. See [EMAIL.md](EMAIL.md). |
| `INVITATION_DAYS` | no | Invitation link lifetime (default 7). |
| `CONFERENCE_SOURCE_*` | no | Read-only conference database, see [CONFERENCE_SOURCE.md](CONFERENCE_SOURCE.md). |
| `LOG_FORMAT`, `LOG_LEVEL` | no | `json` (default in production) or `text`; `INFO`. |
| `ALERT_WEBHOOK_URL` | no | Slack/Teams/Mattermost incoming-webhook URL for alerts. |
| `MIN_FREE_DISK_MB` | no | Readiness fails below this much free space for files (default 500). |

In `.env.production`, write a literal `$` as `$$` (Docker Compose interpolation).

## 3. First start

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.production ps        # all "healthy"/"running"
curl -fsS https://$SITE_ADDRESS/api/health/ready                                 # {"status":"ready",...}
sh deploy/smoke-test.sh https://$SITE_ADDRESS                                    # every line PASS
```

`deploy/smoke-test.sh` checks the live site from outside without signing in or changing data:
readiness, public pages, the HTTP-to-HTTPS redirect, HSTS and other security headers, that the API
docs and payment simulator are hidden, that private data needs a session, and that a webhook with
a wrong signature is refused. On a fresh Ubuntu server, `sudo sh deploy/server-setup.sh` installs
Docker, a swap file, a firewall and automatic security updates first.

The `migrate` service applies all database migrations (`alembic upgrade head`) before the API
starts, every time the stack starts. Migrations never delete data; the PostgreSQL migration test
checks that the models and the migrated schema match.

Create the first platform administrator (interactive; asks for email and password):

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production exec -it \
    -e PLATFORM_ADMIN_BOOTSTRAP_ENABLED=true api python -m app.bootstrap_platform_admin
```

Then sign in at `https://SITE_ADDRESS/admin/login`, create universities (each with an owner), and
the owners invite their staff from **Staff** in the university workspace.

## 4. HTTPS

Caddy (`deploy/Caddyfile`) terminates TLS. With a real DNS name in `SITE_ADDRESS`, it obtains and
renews Let's Encrypt certificates automatically. Ports 80 (for the ACME challenge and redirects) and
443 must be reachable from the internet. Certificates live in the `caddy_data` volume.

- HSTS is sent for one year. Make sure HTTPS works before pointing users at the site.
- Behind another proxy or load balancer that already terminates TLS, set
  `SITE_ADDRESS=http://books.example.edu` (Caddy then serves plain HTTP to that proxy) and raise
  `TRUSTED_PROXY_HOPS` in `docker-compose.prod.yml` to the number of proxies in front of the API,
  so client IPs (used for rate limits) are read correctly. The outer proxy must forward
  `X-Forwarded-For` and serve the site to users over HTTPS.
- Session cookies are `Secure`, so the site only works over HTTPS (or on `localhost`).

## 5. Local trial on Windows with Docker Desktop

1. Install Docker Desktop (WSL 2 backend) and start it. In PowerShell:
   ```powershell
   cd C:\path\to\ConferenceBookManager
   Copy-Item .env.production.example .env.production
   notepad .env.production    # SITE_ADDRESS=localhost, passwords, JWT_SECRET
   docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
   ```
2. Open `https://localhost`. The browser warns about the certificate because Caddy uses its own
   local certificate authority for `localhost`. Either accept the warning for the trial, or trust
   Caddy's root certificate:
   ```powershell
   docker compose -f docker-compose.prod.yml --env-file .env.production cp proxy:/data/caddy/pki/authorities/local/root.crt .\caddy-root.crt
   Import-Certificate -FilePath .\caddy-root.crt -CertStoreLocation Cert:\CurrentUser\Root
   ```
3. Create the platform admin with the `exec -it … bootstrap_platform_admin` command from section 3.

Windows notes:

- If ports 80/443 are taken (IIS, Skype, another web server), stop that service or change the
  `ports:` of the `proxy` service.
- Keep the project inside the WSL file system or a normal NTFS folder; avoid synced folders
  (OneDrive) for Docker volumes.
- `deploy/backup.sh` and `deploy/monitor.sh` are POSIX shell scripts. On Windows, run them from
  WSL or Git Bash, or run the `docker compose … pg_dump` and `tar` commands they contain directly.
- Line endings: the repository's shell scripts must keep LF endings. If Git converts them to CRLF
  (`core.autocrlf=true`), containers can fail with `/bin/sh^M: not found`. Run
  `git config core.autocrlf input` and check the files out again.

## 6. Backups and restore

`sh deploy/backup.sh /path/to/backups` writes a consistent database dump (`pg_dump -Fc`, checked
with `pg_restore --list`) and an archive of every stored file (papers, posters, logos, covers,
generated PDFs, checked with `gzip -t`). Files are renamed into place only when complete, so a
failed run leaves nothing behind, and they are readable by their owner only (they contain password
hashes). With `BACKUP_KEEP_DAYS=N`, backups older than N days in that folder are removed after a
successful run. Run it daily from cron and copy the results to another machine:

```cron
30 2 * * * cd /opt/cbm && BACKUP_KEEP_DAYS=14 sh deploy/backup.sh /var/backups/cbm >> /var/log/cbm-backup.log 2>&1
```

Restore into an **empty** stack (for example on a new server):

```bash
COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env.production"
$COMPOSE up -d db
$COMPOSE exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < cbm-db-STAMP.dump
$COMPOSE run --rm --no-deps -T --entrypoint tar api -xzf - -C /data < cbm-files-STAMP.tar.gz
$COMPOSE up -d
```

`--clean` drops and recreates the restored objects, so only restore into a stack whose current data
you intend to replace. Test a restore on a spare machine at least once.

To replace the data of a **running** site with a backup (for example after a failed upgrade, see
section 7), stop the app, recreate the database empty, then restore. Everything saved after that
backup is lost:

```bash
$COMPOSE stop api web
$COMPOSE exec -T db sh -c 'dropdb --force -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
$COMPOSE exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < cbm-db-STAMP.dump
$COMPOSE run --rm --no-deps -T --entrypoint tar api -xzf - -C /data < cbm-files-STAMP.tar.gz
$COMPOSE up -d
sh deploy/smoke-test.sh https://$SITE_ADDRESS
```

These commands were tested on the production stack: the row counts matched and sign-in worked.

## 7. Upgrading

```bash
sh deploy/update.sh https://$SITE_ADDRESS                # newest commit of origin/main
sh deploy/update.sh https://$SITE_ADDRESS v1.1.0         # or a tag, branch or commit
```

`deploy/update.sh` backs up the database and files (to `BACKUP_DIR`, default `/var/backups/cbm`),
switches the code, rebuilds, lets the `migrate` service upgrade the database, restarts the proxy if
`deploy/Caddyfile` changed, waits until the site is ready and runs `deploy/smoke-test.sh`. It
refuses to start if tracked files were edited on the server.

The manual equivalent:

```bash
sh deploy/backup.sh /var/backups/cbm                     # always back up first
git pull                                                 # or unpack the new release
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.production restart proxy   # only if deploy/Caddyfile changed
sh deploy/smoke-test.sh https://$SITE_ADDRESS
```

The proxy reads `deploy/Caddyfile` through a file mount that `up` does not refresh, hence the
restart. Sign-ins survive upgrades unless `JWT_SECRET` changes. Background PDF jobs that were
running during the restart are queued again automatically (once).

### Rolling back

- **The update contains no database migration** (no change under `backend/alembic/versions`):
  `deploy/update.sh` puts the previous version back by itself when the checks fail. By hand:
  `git checkout --detach <previous commit>` and `up -d --build`. The previous commit is saved in
  `.deploy-previous-commit`.
- **The update changed the database:** the old code may not work with the new schema, so nothing
  is undone automatically. Either fix forward, or go back to the previous commit **and** restore
  the backup the script took just before the update (section 6, "replace the data of a running
  site"). Data saved since that backup is lost, so decide deliberately.
- **Never run `alembic downgrade` on production.** Several downgrades drop tables and their data.

## 8. Monitoring

- **Logs:** `docker compose -f docker-compose.prod.yml logs -f api` shows JSON lines with a
  `request_id` per request. The same id is returned in the `X-Request-ID` response header and in
  error messages, so a user's report can be matched to the log. Logs contain no passwords, tokens,
  cookies, request bodies or client IPs; email addresses are masked.
- **Health:** `/api/health` (liveness) and `/api/health/ready` (database, migrations, file storage,
  job worker; 503 when something is wrong). Platform admins see details, the job queue and recent
  errors at `/api/platform-admin/monitoring`.
- **Smoke test:** `sh deploy/smoke-test.sh https://$SITE_ADDRESS` after every change (17 checks).
- **Alerts:** set `ALERT_WEBHOOK_URL` to receive server errors, finally-failed PDF jobs and failed
  conference syncs. Add an outside check from cron:
  ```cron
  */5 * * * * /opt/cbm/deploy/monitor.sh https://books.example.edu >> /var/log/cbm-monitor.log 2>&1
  ```

## 9. Troubleshooting

| Symptom | What to check |
|---|---|
| `api` restarts, `migrate` exited with an error | `docker compose … logs migrate`. A failed migration leaves the database unchanged; fix the cause and start again. |
| `/api/health/ready` returns 503 | The response names the failing check. `database`: is `db` healthy? `migrations`: did `migrate` finish? `storage`: disk full or volume not writable? `job_worker`: see the API log. |
| Certificate errors with a real domain | DNS must point at this server and ports 80/443 must be open; see `docker compose … logs proxy`. |
| Users are signed out after a few minutes / at once | Sessions last 30 minutes (`ACCESS_TOKEN_EXPIRE_MINUTES`). Changing `JWT_SECRET` ends all sessions. The site must be opened over HTTPS for the session cookie to be sent. |
| "Missing or invalid CSRF token" | The page was open across a sign-in on another tab or the cookies were cleared; reload the page. |
| PDF generation slow or "server busy" | One book is built at a time per API process (`GENERATE_MAX_CONCURRENT`); jobs wait in the queue and show progress. Very large books need RAM (section 1). |
| Emails do not arrive | Without `SMTP_HOST` no email is sent: copy invitation links from the Staff page. With SMTP, run `python -m app.send_test_email` in the api container and see the troubleshooting table in [EMAIL.md](EMAIL.md). |
| Conference sync errors | See [CONFERENCE_SOURCE.md](CONFERENCE_SOURCE.md), "Troubleshooting". |

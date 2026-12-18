# Production-readiness audit

Audit of ConferenceBookManager for a first cloud deployment: architecture, features, tests,
security, database, payments, configuration and operations. Carried out on 18 December 2026
against the `master` branch. Every result below comes from a run on that date; nothing is
copied from earlier reports.

Related documents: [CLOUD_DEPLOYMENT_PLAN.md](CLOUD_DEPLOYMENT_PLAN.md) (hosting choice and
steps), [DEPLOYMENT.md](DEPLOYMENT.md) (operations), [ENVIRONMENT.md](ENVIRONMENT.md) (every
setting), [TECHNICAL_REFERENCE.md](TECHNICAL_REFERENCE.md) (design details).

## 1. Status checklist

**Completed**

- [x] Architecture and code audit (section 2)
- [x] Feature inventory with missing items marked (section 3)
- [x] All test suites re-run; new tests for concurrency, cross-tenant file access and payment failures (section 4)
- [x] Security review; two issues fixed (section 5)
- [x] Database review and production migration procedure (section 6)
- [x] Payment flow verified against the code, including duplicate and concurrent confirmations (section 7)
- [x] Production configuration completed: missing settings passed through, log rotation, every variable documented (section 8)
- [x] Hosting comparison and recommendation (CLOUD_DEPLOYMENT_PLAN.md)
- [x] Deployment tooling: server setup, secret generation, smoke test, safe update with rollback, safer backups, all tested except where noted (section 9)
- [x] Documentation for deployment, environment, backups, monitoring and rollback

**Failed during the audit and fixed**

- CI would have failed on its first GitHub run: the PostgreSQL test database was named
  `cbm_migrations`, but the migration test only runs against databases whose name contains
  `test`. Renamed to `cbm_ci_test`.
- `deploy/backup.sh` left an empty `cbm-db-*.dump` when the database was down, which looks like a
  backup but is not. Fixed (section 9).

**Blockers (need the owner)**

- Approval of the hosting plan, an AWS (or other) account, the server and a domain
  (CLOUD_DEPLOYMENT_PLAN.md, section 5). Nothing has been deployed; there is no live URL yet.
- Live payments: Terms, Privacy and Refund pages, real plan prices and a test-mode payment on the
  live server are needed first (section 7).
- An SMTP account for activation and password-reset emails.

**Next actions**

1. Owner approves (or changes) the plan in CLOUD_DEPLOYMENT_PLAN.md.
2. Owner creates the server and DNS record (plan section 6A); the remaining steps are scripted.
3. Run `deploy/smoke-test.sh` against the live URL and record the result.
4. Razorpay test-mode payment on the live server.
5. Then decide on live payments.

## 2. Architecture

| Part | Technology | Notes |
|---|---|---|
| Web app | Next.js 16, React 19, Tailwind 4, shadcn/ui | Standalone build, non-root container |
| API | FastAPI, SQLAlchemy 2, Alembic, ReportLab, pypdf | 94 operations in production (95 in development, the extra one is the payment simulator) |
| Database | PostgreSQL 16 | 16 linear migrations |
| Files | Local disk volume `/data` | Uploads and generated PDFs |
| Background work | PDF job worker inside the API process | Jobs survive restarts (stale-job recovery by heartbeat) |
| Proxy | Caddy 2 | Automatic HTTPS, HSTS, `/api` routed to the API |

Design choices that shape deployment: one API process (in-memory rate limits and build limit),
local file storage, books built in memory, web and API on one origin. The audit found no reason
to replace this architecture for a first deployment; the hosting plan keeps it as is.

Documentation correction: the deployment brief gave the Razorpay webhook as
`/api/v1/payments/razorpay/webhook`. That path does not exist anywhere in the code. The real one is
`POST /api/subscriptions/payments/razorpay/webhook`, which `docs/SUBSCRIPTIONS.md` already shows.

## 3. Feature inventory

**Implemented and covered by tests**

- University workspaces with owner, editor and viewer roles; staff invitations by email or link.
- Conferences (manual, or read-only import from an institution's database).
- Papers: PDF/DOCX upload (single, multiple, whole folder), local metadata extraction, review,
  duplicates, reorder, finalize, replace, delete.
- Posters: images plus CSV, validated and imported all-or-nothing.
- Front matter, formatting template, cover designer, interactive preview, preflight checks.
- Research-paper and poster books generated as background jobs with progress, cancel, retry;
  download history; version history.
- Accounts: sign-in, sign-out (one device or all), password change and reset, settings.
- Platform admin: universities, conferences, registration requests, monitoring.
- Public site, plans, organization registration, Razorpay checkout and webhook (server-verified),
  development-only payment simulator.
- Health and readiness endpoints, JSON logs with request ids, alert webhook.

**Incomplete**

- Plan limits (`conferences_per_year`, `staff_seats`) are stored but not enforced.
- Subscriptions get an end date, but expiry is not enforced or shown and there is no renewal.
- Approving a registration by hand (without payment) creates no subscription record.
- Plan prices are placeholders (labelled "Sample prices" on the site).
- Conference import tested only against a stand-in database.

**Missing**

- Invoices and GST.
- Terms of Service, Privacy Policy and Refund/Cancellation pages.
- Author submission portal and reviewer role.
- Object storage (S3-compatible) for files; multi-process API.
- Fonts for Devanagari and other Indian scripts; OCR for scanned papers.

## 4. Test report

| Suite | Result | Notes |
|---|---|---|
| Backend (pytest), with PostgreSQL | **421 passed**, 0 failed | Includes the migration test and the new concurrency tests on PostgreSQL 16; 4 deprecation warnings from third-party libraries |
| Frontend (Vitest) | **88 passed** (16 files) | |
| Frontend typecheck (tsc) | passed | |
| Dependency audits | npm audit: 0 vulnerabilities; pip-audit: none known | Production dependencies |
| End to end, production Docker stack: API | **73/73** | Real Caddy HTTPS, migrations, PostgreSQL |
| End to end, production Docker stack: browser | **81/81**, 0 console errors | Includes axe accessibility checks and 390 px mobile layouts |
| Subscription journey against a Razorpay stub | **21/21** | Registration → checkout → signed webhook → activation email → set password |
| Mock-payment journey | **14/14** | Development simulator |
| `deploy/smoke-test.sh` on the production stack | **17/17** | |

New tests added in this audit:

| Test | What it proves |
|---|---|
| `test_postgres_concurrency.py`: 6 simultaneous payment confirmations | Exactly one activation, one university, one subscription, one owner; the other five see "already paid". Removing the row lock makes this test fail (checked). |
| Same webhook delivered 6 times at once | Processed once; five replies say "duplicate"; one event row. |
| 6 parallel builds of the same book | One starts, five are refused; a new build is allowed after the first finishes. |
| `test_file_access_isolation.py` | For 9 file, download, preview and history URLs, the owner gets 200, another university gets 404, and anonymous requests get 401. Changes and deletions by the other university are refused and remove nothing. |
| Webhook: failed payment, unknown order, payments not configured | Nothing is activated; the outcome is recorded; 503 without settings. |
| Logging: outgoing HTTP requests | Payment-gateway URLs (with payment ids) no longer appear in INFO logs. |

Test categories covered across the suites: positive, negative (invalid input, wrong passwords,
bad signatures), boundary (upload size limits, poster row and batch limits, pixel bombs, the bcrypt
length limit), unauthorized and cross-tenant access, duplicates (uploads, registrations, webhooks,
payments), concurrency (payments, webhooks, book jobs) and failure paths (failed payments, email
not configured, interrupted and cancelled jobs). Failed upgrades were tested by hand with
`deploy/update.sh` (section 9).

No test was deleted, skipped or weakened.

## 5. Security report

**Controls verified**

- Every tenant query is scoped to the signed-in user's university; other tenants' records return
  404, including files and downloads (new test).
- Sessions: httpOnly, `SameSite=Strict`, `Secure` cookies; double-submit CSRF tokens; revocable
  tokens ("sign out everywhere").
- Passwords: bcrypt (cost 12) with SHA-256 pre-hash; rate limits on sign-in, password reset,
  registration and password change.
- Uploads: type, size and decode checks, archive and pixel-bomb limits, generated file names,
  storage paths resolved and checked against the storage root.
- No raw SQL built from user input (raw SQL only in the operator-configured read-only conference
  query and an advisory lock). No `dangerouslySetInnerHTML` in the web app.
- Production lock-down checked on the running stack: `/api/docs` and `/api/openapi.json` 404,
  payment simulator 404, `/auth/register` 403, HSTS, CSP, `nosniff`, `X-Frame-Options: DENY`,
  `Cache-Control: no-store` on the API.
- Start-up refuses weak production settings: short or placeholder `JWT_SECRET`, unencrypted SMTP
  to a remote host, `@localhost` sender, payment simulator outside development/test.
- Logs contain no request bodies, query strings, client IPs, passwords or tokens; email addresses
  are masked; 422 responses do not echo input.
- Secrets: none in the repository; `.env*` files ignored; `deploy/make-env.sh` generates secrets on
  the server without printing them.

**Fixed in this audit**

| Issue | Severity | Fix |
|---|---|---|
| httpx logged every outgoing URL at INFO, including payment-gateway URLs with payment ids | Low | httpx/httpcore limited to warnings |
| Backups were created world-readable (`-rw-r--r--`); they contain password hashes and all user data | Medium | Backups created mode 600 |

**Accepted risks and limitations**

| Item | Why it is accepted for now | Mitigation |
|---|---|---|
| Web CSP allows `'unsafe-inline'` scripts | Next.js inline bootstrap scripts; nonces need a per-request rendering change | No `dangerouslySetInnerHTML`; React escapes output; other CSP directives restrict sources |
| Rate limits are in memory | Single API process by design | Correct for one process; move to Redis before running several |
| `LOGIN_SEPARATE_ERRORS=true` tells whether an email has an account | Requested for usability | Rate limits apply; set `false` for one generic message |
| No malware scanning of uploaded files | Files are never executed, and only PDF, DOCX and image types that pass validation are stored | Files are served with the content type checked at upload and `nosniff`; most as attachments |

## 6. Database report

- 16 linear Alembic migrations; the PostgreSQL migration test upgrades an empty database to head
  and checks the result matches the models. Run twice on the same database: both passed.
- Production upgrades: the `migrate` service runs `alembic upgrade head` before the API starts.
  `deploy/update.sh` always backs up first. **Never run `alembic downgrade` in production**: several
  downgrades drop tables and their data.
- Integrity: payment events are unique per provider event id; one active build per book is
  enforced by a partial unique index; payment settlement locks the payment row
  (`SELECT … FOR UPDATE`). All three verified under concurrency on PostgreSQL.
- Connection pool: SQLAlchemy default (5 + 10 overflow) with `pool_pre_ping`, appropriate for one
  API process and PostgreSQL's default 100 connections.
- Recommendation (not applied, no migration added): indexes on foreign-key columns used for
  audit and reporting (`*.created_by_user_id`, `payments.plan_id`, `payments.university_id`,
  `payment_events.payment_id`, `subscriptions.plan_id`, registration-request foreign keys). These
  tables are small; add the indexes when the admin reports grow.
- Backups: `deploy/backup.sh` (custom-format `pg_dump`, verified with `pg_restore --list`, plus a
  files archive) and provider snapshots. A full restore was tested: same row counts afterwards and
  sign-in works.

## 7. Payments report

Flow (from `backend/app/subscriptions.py`):

1. Registration creates a request and a Razorpay order; the amount comes from the plan in the
   database, never from the browser.
2. Checkout callback: HMAC-SHA256 of `order_id|payment_id` compared in constant time, then the
   payment is fetched from Razorpay and settled.
3. Webhook: HMAC-SHA256 of the raw body with the webhook secret; each event id is stored once
   (a repeat gets `{"status": "duplicate"}`).
4. Settlement locks the payment row and activates the organization only for a captured payment
   with the right amount and currency. A second capture, a mismatch, or an already activated
   organization is recorded as needing a refund and alerted; nothing is activated twice.

Verified by automated tests: success, failure then retry, cancelled checkout (simulator journey),
duplicate webhook and duplicate confirmation, concurrent confirmations, forged signatures (400,
nothing stored), a success claim from the browser without a captured payment, unknown order,
payments not configured (503), wrong amount or currency, a second payment after activation
(flagged for refund), placeholder prices refused with live keys, expired activation link, and the
admin payment list for reconciliation.

The system never reports a payment as successful without Razorpay's confirmation. Test mode
stays on: production has no Razorpay keys until the owner adds test keys on the server.

Before live mode: Terms/Privacy/Refund pages, real prices, one complete test-mode payment on the
live server, working email. Then live keys and a live webhook (separate approval).

## 8. Production configuration

- `.env.production.example` and `.env.example` list every setting with placeholders only;
  `docs/ENVIRONMENT.md` describes all of them with defaults.
- Four settings that were documented but not passed to the API container are now passed:
  `LOGIN_SEPARATE_ERRORS`, `FRONTEND_ORIGINS`, `GENERATE_MAX_CONCURRENT`, `GENERATED_KEEP_COUNT`.
- Container logs rotate (20 MB × 5 per container); the API gets 30 seconds to stop cleanly.
- Health checks: `/api/health` (liveness), `/api/health/ready` (database, migrations, storage, job
  worker, free disk space).

## 9. Deployment tooling (new or changed)

| Script | Purpose | Tested |
|---|---|---|
| `deploy/server-setup.sh` | Fresh Ubuntu: Docker from Docker's repository, 2 GB swap, firewall (22/80/443), automatic security updates | Linted (shellcheck); not run on a real VM |
| `deploy/make-env.sh` | Creates `.env.production` with random secrets, mode 600, never printed; refuses to overwrite | Yes: secrets absent from output, accepted by the API's production checks |
| `deploy/smoke-test.sh` | 17 read-only checks of a live site | Yes: 17/17 on the production stack |
| `deploy/update.sh` | Backup → new code → rebuild → smoke test; automatic rollback when no migration changed | Yes: success, automatic rollback, and "migration changed" paths; Caddyfile changes picked up |
| `deploy/backup.sh` | Database + files; now atomic, verified, mode 600, optional `BACKUP_KEEP_DAYS` | Yes: failure leaves nothing; retention removes only old backups; restore tested |
| `deploy/monitor.sh` | Cron outage check with alert webhook | Unchanged |

Continuous deployment from GitHub was deliberately not added yet: it would need an SSH key for the
server stored in GitHub, and there is no server yet. After the first manual deployment, a
manually triggered workflow that runs `deploy/update.sh` can be added.

## 10. Known limitations

See the README's "Known limitations" and section 3 above. In short: one API process, local file
storage, books built in memory (size RAM for the largest book), no Indian-script fonts or OCR,
subscriptions without expiry or renewal, placeholder prices, and no legal pages yet.

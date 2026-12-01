# ConferenceBookManager

A multi-tenant web application for universities and conference organizers to build conference
books from the conference data their institution already maintains.

It contains a FastAPI backend, a Next.js web app and a PostgreSQL schema managed by Alembic,
with Docker setups for local development (`docker-compose.yml`) and production
(`docker-compose.prod.yml`, see "Production deployment"). The original standalone UI prototype is preserved unchanged at
`ConferenceBookManager-screens-2.html` and is design reference material only — it is not served
by the application.

## Implemented scope

- FastAPI authentication, role authorization and tenant-scoped APIs.
- Platform administration for universities, registrations and conferences.
- University conference selection and separate Research Paper and Poster Book workflows.
- Paper upload, extraction, review, ordering and server-side PDF generation.
- Poster staging, import, editing, ordering and server-side PDF generation.
- Formatting templates, front matter, preview, history and generated-PDF downloads.
- PostgreSQL schema managed through Alembic migrations.
- Docker Compose local development environment.
- Automated backend and frontend test suites.

The external conference-source adapter contract is prepared, but a real institution adapter
cannot be implemented safely until the university database schema and read-only credentials are
provided. Platform Admin conference records remain available for local and controlled
administration.

## Repository layout

```
backend/
  app/
    config.py             Settings loaded from the environment
    database.py           Engine, session factory, declarative Base
    models.py             SQLAlchemy models
    schemas.py            Pydantic request/response models
    security.py           Password hashing and JWT issue/verify
    dependencies.py       Authentication and role dependencies
    conference_source.py  ConferenceSourceAdapter integration contract
    main.py               FastAPI application and routes
  alembic/
    env.py                Migration environment (reads DATABASE_URL from settings)
    versions/             Migration scripts
  tests/                  pytest suite
  pytest.ini              pytest configuration
frontend/
  app/                    Next.js App Router pages and monochrome admin interface
  components/             Shared admin navigation and status components
  lib/                    Backend API contracts and browser request helper
docker-compose.yml        Local PostgreSQL + API + web
.env.example              Development placeholders only
```

## Prerequisites

- Docker Desktop (or Docker Engine with the Compose plugin).
- To run the backend tests without Docker: Python 3.12.
- To build the frontend without Docker: Node.js 20 or newer.

## Start the development environment

The frontend uses `NEXT_PUBLIC_API_BASE_URL` when set and otherwise calls
`http://127.0.0.1:8000`. Configure this to the FastAPI origin for your local setup; it is a public
API address, not a secret. Local development supports the frontend at either
`http://localhost:3001` or `http://127.0.0.1:3001`.

1. Create your local environment file and replace the placeholder secret:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` and set `JWT_SECRET` to a long random value that exists only on your machine.
   Never commit `.env`; it is ignored by `.gitignore`.

2. Build and start the services:

   ```powershell
   docker compose up --build
   ```

   The API container applies `alembic upgrade head` before starting the server.

3. Open:

   | Service | URL |
   | --- | --- |
   | API health | http://127.0.0.1:8000/health |
   | API interactive docs (development only; disabled in production) | http://127.0.0.1:8000/docs |
   | Web shell | http://localhost:3001 |

Stop the stack with `Ctrl+C`, or `docker compose down`. Add `-v` to also delete the PostgreSQL
volume (this destroys all local data).

## Environment variables

All values in `.env.example` are local-development placeholders and are not secrets.

| Variable | Purpose |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Credentials the `db` container creates on first start. |
| `DATABASE_URL` | SQLAlchemy URL used by the API and by Alembic. Inside Compose the host is `db`; from the host machine use `localhost`. |
| `JWT_SECRET` | Signing key for access tokens. Must be replaced with a long random value. |
| `JWT_ALGORITHM` | JWT signing algorithm. Defaults to `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime. Defaults to `30`. |
| `FRONTEND_ORIGIN` | Frontend origin allowed by CORS. Defaults to `http://localhost:3001`; the equivalent localhost/127.0.0.1 origin is also allowed for local development. |
| `APP_ENVIRONMENT` | Must be `development` for local public registration; defaults to `production`. |
| `PUBLIC_REGISTRATION_ENABLED` | Explicit development-only registration opt-in; defaults to `false`. |
| `TRUST_PROXY_HEADERS`, `TRUSTED_PROXY_HOPS` | Honour `X-Forwarded-For` only when true; the client address is then the Nth entry from the right (default 1 proxy), so a client-supplied value cannot dodge login rate limits. |
| `PLATFORM_ADMIN_BOOTSTRAP_ENABLED` | Explicit opt-in required by the interactive first-admin bootstrap command; defaults to `false`. |
| `PAPER_STORAGE_DIR` | Local directory for uploaded paper files. Defaults to `var/papers` relative to the API process working directory. |
| `PAPER_MAX_UPLOAD_BYTES` | Maximum upload size per file in bytes. Defaults to 20 MiB. |
| `HEADER_LOGO_MAX_UPLOAD_BYTES` | Maximum uploaded header-logo image size. Defaults to 5 MiB; only valid PNG and JPEG images are accepted. |
| `GENERATE_MAX_POSTERS`, `GENERATE_MAX_PAPERS` | Largest book that can be generated (defaults 500 posters, 300 papers). |
| `GENERATED_KEEP_COUNT` | Generated PDFs kept per conference and book; older ones are deleted when a new one is made (default 10). |
| `GENERATE_MAX_CONCURRENT`, `GENERATE_WAIT_SECONDS` | Books generated at the same time per API process (default 1); further requests wait this many seconds, then get 503 "try again". |
| `PDF_FONT_DIR` | Optional folder with DejaVu fonts. Not needed normally: the fonts are bundled in `backend/app/fonts`. |
| `LOGIN_*`, `PASSWORD_RESET_*` | Sign-in lockout and password-reset limits (see `.env.example`). |
| `SMTP_*` | Outgoing email for password-reset links. Without `SMTP_HOST` no email is sent. |

To bootstrap the first Platform Admin, explicitly enable `PLATFORM_ADMIN_BOOTSTRAP_ENABLED`
for the command, then run `python -m app.bootstrap_platform_admin` from `backend`. The command
prompts for an email, password confirmation and final confirmation; it will not promote an
existing account or create a second Platform Admin. Disable the opt-in after the one-time use.

## Database and migrations

Alembic reads `DATABASE_URL` through `app.config`, so migrations never hard-code a connection
string. `alembic.ini` intentionally contains no credentials.

```powershell
# Apply all migrations
docker compose run --rm api alembic upgrade head

# Show the revision the database is currently on
docker compose run --rm api alembic current

# Roll everything back
docker compose run --rm api alembic downgrade base

# Autogenerate a new revision after changing app/models.py
docker compose run --rm api alembic revision --autogenerate -m "describe the change"
```

Always review a generated revision before applying it.

### Tables and relationships

| Table | Key relationships |
| --- | --- |
| `universities` | Tenant root. `slug` is unique; `is_active` controls tenant access. |
| `users` | Global identities. `email` is unique; `password_hash` is a bcrypt hash. |
| `memberships` | Joins `users` to `universities` with a `role` of `owner`, `editor` or `viewer`. Unique per `(university_id, user_id)`. |
| `conferences` | Belongs to one university and has an active status. Source metadata is nullable for Platform-Admin-managed records; source-linked records remain unique per `(university_id, source_system, source_external_id)`. |
| `books` | Belongs to a conference; unique per `(conference_id, kind, version)`. |
| `documents` | Belongs to a university; optionally linked to a conference and/or book. Stores file references, checksums, paper extraction state, suggested metadata and reviewed metadata. |
| `document_versions` | Belongs to a document; unique per `(document_id, version)`. |
| `audit_events` | Belongs to a university, with an optional actor user, action, entity reference and JSON details. |

Deleting a university cascades to its memberships, conferences, books, documents, document versions
and audit events.

## Research paper import

Owners upload PDF and DOCX files from the Research Paper Book. Each file is validated and stored
under a generated name in `PAPER_STORAGE_DIR`; selectable text is then extracted locally (no
external service) and title, authors, affiliations, abstract and keywords are offered as
suggestions. Owners review and save the details, and can mark a paper as **finalized**; saving
the details again reopens it. Uploading a file identical to one already in the conference is
allowed but flagged in the response (`duplicate_of`) and in the workspace. Scanned/image-only
PDFs are reported as having no selectable text; OCR is not performed.

## Poster import

Owners stage PNG/JPEG poster images and a CSV (`title, authors, filename, page, abstract,
department`), review the validation report and import all-or-nothing. Every image is fully
decoded when it is staged, so damaged files are refused straight away. Importing again requires
clearing the existing posters first (imports never append, replace or delete by themselves).

## Front matter, formatting and preview

Front matter (cover, title page, committees, preface, contents) and the formatting template are
saved per book. A new book starts only from the conference record (title, year and, when the
source provides them, organization, venue and dates); everything else starts empty. Empty
committee and preface sections are left out of the book. The preview shows the saved order and,
for PDF papers, their original pages.

## Generating the book PDF

**Generate Book → Create PDF** builds the finished A4 PDF on the server, stores it and lists it
for download by every member of the university (the newest `GENERATED_KEEP_COUNT` are kept).
Research books keep original PDF pages (scaled to A4; optionally page-numbered) and typeset Word
papers from their text; poster books lay out each poster as a spread. Generation returns
warnings for anything that needs attention before printing: unreadable images or PDFs,
characters the font cannot draw, and front matter still containing the sample text that older
versions filled in automatically.

Fonts: DejaVu Sans/Serif are bundled (Bitstream Vera licence, `backend/app/fonts`), covering
Latin, Greek and Cyrillic. Scripts such as Devanagari or Chinese are not covered and are reported
as a warning.

Memory: a book is assembled in memory, roughly 4× the size of its images and papers (measured:
40 distinct 6.5 MB posters → 263 MB PDF, about 1.1 GB peak). Size the server accordingly; only
`GENERATE_MAX_CONCURRENT` books are built at once.

## Running the tests

The backend suite needs no running database: it uses in-memory SQLite, and every test writes
files to its own temporary folder (never to `var/papers`). `tests/conftest.py` sets
`DATABASE_URL` before the application is imported.

```powershell
docker compose run --rm api pytest -q
# or, from backend/ in a Python 3.12 virtual environment:
python -m pytest -q
```

PostgreSQL migration test (optional, recommended in CI): point `CBM_TEST_POSTGRES_URL` at an
**empty, disposable, local** database whose name contains `test`. The test refuses anything else.

```powershell
$env:CBM_TEST_POSTGRES_URL = "postgresql+psycopg://postgres:pw@localhost:55432/cbm_mig_test"
python -m pytest tests/test_migrations.py -q
```

Frontend: `npm test` (Vitest), `npm run typecheck`, `npm run build`.

### Last recorded result (2026-12-01)

```
backend:  254 passed, 1 skipped (PostgreSQL test; passes when CBM_TEST_POSTGRES_URL is set)
frontend: 49 passed; typecheck and production build succeed
```

## API reference

Interactive documentation is served at `/docs` when `APP_ENVIRONMENT=development` (disabled in
production). Main groups, all under the API origin:

| Area | Endpoints |
| --- | --- |
| System | `GET /health` |
| Auth | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout`, `POST /auth/logout-all`, `POST /auth/forgot-password`, `POST /auth/reset-password`, `POST /auth/register` (development only) |
| Registration | `POST /university-registrations`; Platform Admin: `GET /platform-admin/university-registrations`, `POST …/{id}/approve`, `POST …/{id}/reject` |
| Platform Admin | `GET/POST /platform-admin/universities`, `GET/PATCH …/{id}`; `GET/POST /platform-admin/conferences`, `GET/PATCH …/{id}` |
| Conferences | `GET /conferences`, `GET /conferences/{id}`, `GET /conferences/{id}/history`, `GET /audit-events` (owner) |
| Papers (owner) | `GET/POST /conferences/{id}/papers`, `GET/PATCH/DELETE …/papers/{paper_id}`, `GET …/file`, `POST …/process`, `…/retry`, `…/replace`, `…/finalize`, `PUT /conferences/{id}/books/research-paper/papers/order` |
| Posters | `POST /conferences/{id}/poster-imports`, `GET/DELETE …/{batch}`, `POST …/{batch}/images`, `…/csv`, `…/commit`; `GET/DELETE /conferences/{id}/posters`, `PATCH/DELETE …/{poster_id}`, `GET …/{poster_id}/image`, `PUT …/posters/order` |
| Front matter | `GET/PUT /conferences/{id}/front-matter`, `POST …/import/{section}`, `POST/DELETE …/committee-image`, `GET …/assets/{asset_id}` |
| Formatting | `GET/PUT /conferences/{id}/formatting-template`, `GET/POST/DELETE …/header-logo/{position}`, `GET/POST/DELETE …/cover-image` |
| Books | `GET /conferences/{id}/books/{book_type}/preview`, `POST …/generate` (owner); `GET /conferences/{id}/downloads`, `GET/DELETE …/downloads/{download_id}` |

Writes require the `owner` role; reads are open to every member of the university.

## Authentication and tenant isolation

**Passwords.** Hashed with bcrypt (cost 12) through the `bcrypt` library directly. Passlib is not
used: its final release (1.7.4, 2020) raises `ValueError` during its own backend probe against
bcrypt 4.1 and newer, which would make every registration and login fail. Before hashing, the
UTF-8 password is SHA-256 digested and base64-encoded, so the value handed to bcrypt is always 44
bytes. This removes bcrypt's 72-byte input truncation, which would otherwise let two different long
passwords produce the same hash. Plaintext passwords are never stored or logged.

**Tokens.** Login and registration return a short-lived HS256 JWT whose `sub` claim is the user id.
`security.py` documents that Phase 1 has no revocation list, so a token stays valid until it expires.

**Authorization.** `app/dependencies.py` resolves the bearer token to an active user, then loads that
user's membership row. Roles are read from the database on every request, so a client cannot assert
its own role and a role change takes effect immediately. `require_roles(...)` guards owner-only
routes; the check runs in a FastAPI dependency, never in the frontend.

**Tenant isolation.** Every protected query constrains rows by the university id taken from the
authenticated membership — never from a query parameter, path segment or request body. A record
belonging to another university returns `404` rather than `403`, so the API cannot be used to
discover whether another tenant's identifier exists. This is covered directly by
`tests/test_tenancy.py`.

## Platform Admin APIs

The interactive bootstrap command creates only the first global administrator. Management
operations are protected by the independent `is_platform_admin` flag; university owner/editor/
viewer roles do not grant global access. Admin APIs support university and conference list,
create, detail and update operations under `/platform-admin`. Conference lists can be filtered by
university. Deactivated universities block their members from tenant-scoped routes, and inactive
conferences are hidden from university users while remaining manageable by Platform Admins.

Conference management preserves tenant isolation: university users cannot create or reassign
conferences, and their conference reads are scoped to their single active membership.

## Conference data source integration

University users cannot create conferences through the API. Platform Admins can manage
source-linked conferences or create platform-managed records with both source identifiers null.
Source-linked records store the system and identifier they came from, the raw payload and when it
was last synced, unique per `(university_id, source_system, source_external_id)` so repeat syncs
can upsert instead of duplicating.

`app/conference_source.py` defines the contract a future integration must implement:

```python
class ConferenceSourceAdapter(ABC):
    source_system: str

    @abstractmethod
    def list_conferences(self, university_external_key: str) -> list[SourceConference]: ...
```

No concrete adapter ships in this phase. Implementing one requires the university's actual source
API or database schema **and** its authorization model; neither was provided, so neither was
guessed at.

## Security notes and known limits

In place: bcrypt password hashing, short-lived JWTs with sign-out and "sign out everywhere"
revocation, sign-in lockout and password-reset limits, tenant isolation in every query (404 for
other tenants), owner-only writes, upload validation (type, size, decodability, archive bombs,
pixel bombs), security headers on the web app (CSP) and the API, API docs disabled in production.

Known limits:

- Rate limits and the generation limit are kept in memory per API process. Run one API process
  (the production image does), or move them to a shared store such as Redis before scaling out.
- Tokens are kept in the browser's `sessionStorage`; the CSP limits scripts to this site.
- Tenant isolation is enforced by the application, not by PostgreSQL row-level security.
- A user who belongs to more than one university is refused; there is no tenant switcher.
- `editor` and `viewer` roles exist, but there is no screen or API yet to invite members; owners
  are created by a Platform Admin or through approved registration.
- `GET /audit-events` returns stored `details` verbatim; never put secrets in audit details.

## Production deployment

`docker-compose.prod.yml` runs PostgreSQL (not reachable from outside), a one-shot migration,
the API and the web app behind Caddy, which serves HTTPS (automatic certificates for a real
domain) and routes `/api` to the API on the same origin.

```bash
cp .env.production.example .env.production      # fill in every value
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.production exec -it \
    -e PLATFORM_ADMIN_BOOTSTRAP_ENABLED=true api python -m app.bootstrap_platform_admin
```

Requirements: Docker, ports 80/443, a DNS name pointing at the server, and RAM for book
generation (see "Generating the book PDF"). Configure SMTP for password-reset emails.

### Backups and restore

`sh deploy/backup.sh /path/to/backups` writes a database dump and an archive of all stored
files (uploads, logos, generated PDFs). Run it daily (cron) and copy the results off the server.
Restore into a fresh stack:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production up -d db
docker compose -f docker-compose.prod.yml --env-file .env.production exec -T db \
    sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' < cbm-db-STAMP.dump
docker compose -f docker-compose.prod.yml --env-file .env.production run --rm --no-deps \
    -v "$PWD":/backup --entrypoint sh api -c "tar -xzf /backup/cbm-files-STAMP.tar.gz -C /data"
docker compose -f docker-compose.prod.yml --env-file .env.production up -d
```

## Frontend

The Next.js App Router contains the University workspace and monochrome Platform Admin interface.

```powershell
cd frontend
npm install
npm run dev -- --port 3001
npm run typecheck  # tsc --noEmit
npm run build      # production build
```

Next.js is pinned to **16.4.6** and React to **19.2.4** (see `frontend/package.json`, the source of
truth). Earlier 15.x/19.0.x releases were affected by CVE-2025-66478 / CVE-2025-55182, a CVSS 10.0
React Server Components remote code execution vulnerability. Do not downgrade below these versions.

## Troubleshooting

- **`value too long for type character varying(32)` during `alembic upgrade`.** Fixed: `alembic/env.py`
  widens `alembic_version.version_num` on PostgreSQL before migrating. Pull the latest code and rerun.
- **`alembic` cannot connect.** `DATABASE_URL` must point at `db:5432` inside Compose and at
  `localhost:5432` when running from the host machine.
- **Port already in use.** Change the published port in `docker-compose.yml`, or stop whatever is
  bound to 5432 / 8000 / 3001.
- **`401` on every request.** The token is expired, was signed with a different `JWT_SECRET`, or the
  `Authorization` header is not `Bearer <token>`.
- **`422` on registration.** Passwords must be at least 12 characters, and the email must be a real,
  deliverable-looking address: reserved TLDs such as `.test` and `.invalid` are rejected.
`
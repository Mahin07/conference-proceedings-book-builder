`# ConferenceBookManager

A multi-tenant web application for universities and conference organizers to build conference
books from the conference data their institution already maintains.

This repository contains a secure FastAPI foundation and the initial Platform Admin web
application. The original standalone UI prototype is preserved unchanged at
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

University owners can upload PDF and DOCX files from the conference's Research Paper Book route.
The API validates and stores each source file under a generated key in `PAPER_STORAGE_DIR` with
an `uploaded` status. An owner starts local extraction from that record; selectable PDF or DOCX
text is then extracted. Extracted title, author, affiliation, abstract and keyword values are
suggestions; owners must save the review form to persist reviewed metadata.
The existing `documents` table stores the file reference, extraction state, suggestions and
reviewed values. Migration `0004_paper_import` adds these fields without creating a separate paper
table.

The default `var/papers` directory is suitable for local development. Keep it on persistent
storage for deployments and restrict filesystem access to the API process. Uploaded documents are
not sent to an external service. Scanned/image-only PDFs are identified as having no selectable
text; OCR and final book-generation workflows are not part of this import workflow.

## Formatting templates and book preview

Formatting settings are persisted per book. The book preview reads the saved front matter and only
the papers assigned to that selected book, ordered by their saved position. Header logos are
optional PNG/JPEG files (5 MiB maximum by default), stored under `PAPER_STORAGE_DIR` and referenced
from the per-book template. Owners can upload, replace or remove the logo independently for each
header position. The interactive preview uses the saved order and renders each uploaded PDF's
original pages, including figures and tables, through the protected paper-file route. It presents
those pages in a responsive, page-turning book; drag or click a page corner to turn, or use the
navigation, search, page-jump, zoom and fullscreen controls. DOCX papers continue to use the
available extracted-text projection because the application does not currently paginate DOCX
files. The **Generate / Save PDF** action opens the browser's print dialog; it is not a
server-side PDF-generation service. That print layout remains the existing A4 metadata/text
projection and does not embed the original uploaded PDF pages. Before printing, the browser checks
the hidden A4 layout for overflow and blocks output when content would spill onto another sheet or
a paper's saved extraction is marked as truncated. Typography may be reduced down to 65% of the
selected size to fit without changing the saved template. Paper typography and cover typography
settings are persisted with the per-book template.

## Running the tests

The suite needs no running database: connection-dependent tests use an in-memory SQLite database
and the migration tests apply the real Alembic script to a throwaway SQLite file. `tests/conftest.py`
sets `DATABASE_URL` before the application is imported, so running the tests can never touch your
development PostgreSQL data.

With Docker:

```powershell
docker compose run --rm api pytest -q
```

Without Docker, from a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python.exe -m pytest -q
```

### What the suite covers

| File | Coverage |
| --- | --- |
| `tests/test_health.py` | Health endpoint is public and reports `ok`. |
| `tests/test_cors.py` | Authenticated API preflights work from both local frontend loopback aliases. |
| `tests/test_papers.py` | Upload, extraction, review, listing, and tenant isolation for research papers. |
| `tests/test_password_hashing.py` | bcrypt output, salting, rejection of wrong and malformed input, passwords longer than bcrypt's 72-byte limit, unicode passwords. |
| `tests/test_auth.py` | Registration, duplicate email/slug conflicts, input validation, login success/failure, inactive users, membership-less users, Platform Admin identity, multi-membership denial and `/auth/me` token checks. |
| `tests/test_platform_admin_api.py` | Global-admin authorization, university and conference management, validation, status changes, audit events and tenant isolation. |
| `tests/test_roles.py` | Owner-only audit access, read access for all roles, anonymous rejection, and that a client cannot elevate its own role by sending headers or parameters. |
| `tests/test_tenancy.py` | Conference listing and direct-ID lookup are scoped to the caller's university; cross-tenant IDs return `404`; a client-supplied `university_id` is ignored; audit events do not leak between tenants. |
| `tests/test_migrations.py` | `alembic upgrade head` against an empty database, then compares tables, columns, nullability, unique constraints and foreign keys against the models; single migration head; `downgrade base` removes every table. |

### Last recorded result

```
83 passed in 76.20s
```

## API reference

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Liveness probe. Does not touch the database. |
| `POST` | `/auth/register` | Public | **Development bootstrap only.** Creates one university and its owner. |
| `POST` | `/auth/login` | Public | Returns a bearer token; `401` for bad credentials, `403` when the user has no membership. |
| `GET` | `/auth/me` | Bearer | Returns the caller's user id, email, university and role. |
| `GET` | `/conferences` | Bearer | Conferences belonging to the caller's university. |
| `GET` | `/conferences/{conference_id}` | Bearer | `404` for another university's record or an unknown id. |
| `GET`, `POST` | `/conferences/{conference_id}/papers` | Bearer, `owner` | List papers or upload one PDF/DOCX file. |
| `GET`, `PATCH`, `DELETE` | `/conferences/{conference_id}/papers/{paper_id}` | Bearer, `owner` | Retrieve a paper, save reviewed metadata, or remove its record and file. |
| `POST` | `/conferences/{conference_id}/papers/{paper_id}/process` | Bearer, `owner` | Extract text from a newly uploaded paper. |
| `POST` | `/conferences/{conference_id}/papers/{paper_id}/retry` | Bearer, `owner` | Retry text extraction for a stored paper. |
| `GET`, `PUT` | `/conferences/{conference_id}/formatting-template` | Bearer; `owner` for `PUT` | Read or update the selected book's template (`book_type` query parameter). |
| `GET`, `POST`, `DELETE` | `/conferences/{conference_id}/formatting-template/header-logo/{position}` | Bearer; `owner` for writes | Retrieve, upload/replace, or remove a left, center or right logo. |
| `GET` | `/conferences/{conference_id}/books/{book_type}/preview` | Bearer | Read saved front matter, template settings and book-scoped paper data for preview. |
| `GET` | `/audit-events` | Bearer, `owner` | The caller's university audit trail, newest first, capped at 100 rows. |
| `GET`, `POST` | `/platform-admin/universities` | Bearer, Platform Admin | List all universities or create one. |
| `GET`, `PATCH` | `/platform-admin/universities/{university_id}` | Bearer, Platform Admin | Retrieve or update university details and active status. |
| `GET`, `POST` | `/platform-admin/conferences` | Bearer, Platform Admin | List all conferences (optionally filter by `university_id`) or create one for an existing university. |
| `GET`, `PATCH` | `/platform-admin/conferences/{conference_id}` | Bearer, Platform Admin | Retrieve or update conference details, university assignment and active status. |

Interactive documentation is served at `/docs` while the API is running.

`GET /auth/me` includes `is_platform_admin`. Platform Admins without memberships receive null
university and role values; normal users with multiple memberships are denied until membership
selection is supported.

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

## Security limitations

Known gaps to close before any production use:

- `POST /auth/register` is an unauthenticated development bootstrap. It must be replaced by an
  approved invitation or SSO onboarding flow.
- No rate limiting or account lockout on authentication endpoints.
- No email verification, password reset, or refresh-token rotation.
- JWTs cannot be revoked before expiry; there is no token version column or deny-list.
- Tenant isolation is enforced in application queries. PostgreSQL row-level security is not enabled
  yet, so a future bug in a query could cross tenants.
- `current_membership` selects the user's oldest membership. A user who belongs to more than one
  university cannot choose which tenant a request applies to; there is no tenant-switching mechanism.
- `GET /audit-events` returns the stored `details` JSON verbatim. Do not place secrets in audit
  details.
- Paper and logo source files are stored on the API host and require persistent, access-controlled
  storage in deployments. OCR, server-side PDF generation and Poster Book workflows are not
  implemented.
- CORS permits `FRONTEND_ORIGIN` and its localhost/127.0.0.1 alias when it is a loopback origin.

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

- **`alembic` cannot connect.** `DATABASE_URL` must point at `db:5432` inside Compose and at
  `localhost:5432` when running from the host machine.
- **Port already in use.** Change the published port in `docker-compose.yml`, or stop whatever is
  bound to 5432 / 8000 / 3001.
- **`401` on every request.** The token is expired, was signed with a different `JWT_SECRET`, or the
  `Authorization` header is not `Bearer <token>`.
- **`422` on registration.** Passwords must be at least 12 characters, and the email must be a real,
  deliverable-looking address: reserved TLDs such as `.test` and `.invalid` are rejected.
`
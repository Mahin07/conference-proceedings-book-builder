# Project structure

A guide to what lives where. For setup and an overview, see the [README](../README.md); for
configuration, data model and API details, see the [technical reference](TECHNICAL_REFERENCE.md).

```
.
├── backend/                  FastAPI API (Python 3.12)
├── frontend/                 Next.js web app (TypeScript, React 19)
├── e2e/                      End-to-end tests against a running stack
├── scripts/                  Test pipeline helpers
├── deploy/                   Production helpers (Caddy, server setup, backups, updates, checks)
├── docs/                     Documentation and screenshots
├── .github/workflows/ci.yml  Continuous integration
├── docker-compose.yml        Local stack: PostgreSQL, API, web app, Mailpit
├── docker-compose.dev.yml    Optional override: web development server with live reload
├── docker-compose.prod.yml   Production stack: PostgreSQL, migrations, API, web app, Caddy
├── .env.example              Local development settings (placeholders only)
└── .env.production.example   Production settings to fill in (placeholders only)
```

## Backend (`backend/`)

| Path | Contents |
| --- | --- |
| `Dockerfile`, `Dockerfile.prod` | Development and production images |
| `requirements.txt` | Pinned Python dependencies (runtime and pytest) |
| `alembic.ini`, `alembic/` | Migration settings and scripts (`alembic/versions/`); the connection comes from `DATABASE_URL` |
| `pytest.ini`, `tests/` | Backend test suite (`conftest.py` sets up an in-memory SQLite database and temporary folders) |
| `app/fonts/` | DejaVu fonts embedded in generated PDFs |

### Application modules (`backend/app/`)

| Module | What it does |
| --- | --- |
| `main.py` | Creates the FastAPI app: middleware (CORS, security headers, request IDs), sign-in, conference routes, router wiring |
| `config.py` | Settings read from environment variables, with production safety checks |
| `database.py` | SQLAlchemy engine, session factory and declarative base |
| `models.py` | Database models: universities, users, memberships, conferences, books, documents, jobs, audit events and more |
| `schemas.py` | Pydantic request and response models |
| `security.py` | Password hashing (bcrypt) and JWT access tokens |
| `dependencies.py` | Resolves the signed-in user and their university membership for each request |
| `permissions.py` | The owner / editor / viewer permission matrix |
| `session_cookies.py` | Browser sessions in httpOnly cookies with double-submit CSRF protection |
| `cors.py` | Which browser origins may call the API |
| `auth_sessions.py` | Sign out, sign out everywhere, change password |
| `password_reset.py` | Forgot-password and reset-password flow |
| `rate_limit.py` | In-memory limits for sign-in and password reset |
| `staff.py` | Staff invitations, role changes, removal and invitation acceptance |
| `platform_admin.py` | Platform admin APIs for universities and conferences |
| `bootstrap_platform_admin.py` | One-time command that creates the first platform administrator |
| `university_registration.py` | Public registration requests and the admin approve/reject workflow |
| `subscriptions.py` | Plans, paid registration, Razorpay checkout and payment verification, activation |
| `payments/` | Payment gateway interface (`base.py`), Razorpay adapter (`razorpay.py`), development simulator (`mock.py`) |
| `mock_payments.py` | Development-only simulator endpoints (labelled TEST / MOCK PAYMENT) |
| `papers.py` | Research paper upload, review, finalize, replace, reorder and delete |
| `paper_extraction.py` | Local text and metadata extraction from PDF and DOCX papers |
| `paper_storage.py` | Safe storage of uploaded paper files under generated names |
| `poster_imports.py` | Poster import endpoints: stage images and CSV, validate, commit all-or-nothing |
| `poster_import.py` | Pure validation of a poster CSV against the uploaded image names |
| `poster_staging.py` | Temporary on-disk staging for poster import batches |
| `front_matter.py` | Front matter endpoints (cover, title page, committees, preface, contents) |
| `front_matter_import.py` | Import of front matter sections from Word documents |
| `front_matter_storage.py` | Safe storage of images used in front matter |
| `formatting_templates.py` | Per-book formatting template, header logos and cover picture |
| `book_preview.py` | Data for the interactive book preview |
| `research_book_pdf.py` | Renders the Research Paper Book PDF (original PDF pages plus typeset Word papers) |
| `poster_book_pdf.py` | Renders the Poster Book PDF and shared page elements such as the cover |
| `book_generation.py` | Builds a book from saved data, stores the PDF and serves downloads |
| `generation_jobs.py` | Background job queue for PDF builds: progress, cancel, retry, recovery |
| `history.py` | Read-only history of recorded changes for a conference |
| `conference_source.py`, `conference_sync.py` | Read-only import of conferences from an institution database (preview and sync) |
| `mailer.py`, `send_test_email.py` | Outgoing email over SMTP, and a command to test the settings |
| `observability.py` | JSON logs, request IDs, health and readiness checks, error tracking, alerts |

## Frontend (`frontend/`)

| Path | Contents |
| --- | --- |
| `package.json`, `package-lock.json` | Dependencies and scripts (`dev`, `build`, `start`, `test`, `typecheck`) |
| `Dockerfile`, `Dockerfile.prod` | Development and production images |
| `next.config.ts` | Next.js settings, including security headers |
| `components.json` | shadcn/ui configuration |
| `vitest.config.mts`, `tests/` | Frontend unit tests (Vitest and Testing Library) |

### Pages (`frontend/app/`)

| Route | Page |
| --- | --- |
| `/` | Public landing page with how it works, plans and questions |
| `/university/register`, `/university/register/payment` | Organization registration and payment |
| `/activate`, `/invitation`, `/forgot-password`, `/reset-password` | Account activation, staff invitation, password reset |
| `/university/login`, `/admin/login` | Sign-in pages |
| `/university` | The university's conferences |
| `/university/conferences/[conferenceId]` | A conference and its two books |
| `/university/conferences/[conferenceId]/books/[bookType]` | Papers (Research Paper Book) or posters (Poster Book) |
| `…/papers/[paperId]/review` | Review one research paper |
| `…/workspace`, `…/structure` | Book workspace (research) and book structure (posters) |
| `…/front-matter`, `…/formatting-template` | Front matter editor and formatting template |
| `…/preflight`, `…/preview`, `…/generate`, `…/history` | Checks, preview, PDF generation and version history |
| `/university/staff`, `/university/settings` | Staff management and account settings |
| `/admin`, `/admin/universities`, `/admin/conferences`, `/admin/registrations`, `/admin/settings` | Platform admin console |

Global styles: `globals.css`, `theme.css`, `poster-session.css` and `ui.css` (Tailwind CSS theme
for the shadcn/ui components).

### Components and helpers

| Path | Contents |
| --- | --- |
| `components/ui/` | shadcn/ui components (buttons, dialogs, menus, tabs, tables, sliders…) plus app-specific ones: `confirm.tsx` (save confirmation), `loading.tsx`, `view-toggle.tsx` |
| `components/site/` | Public website sections |
| `components/university-shell.tsx`, `admin-shell.tsx` | Page frames with navigation and the profile menu |
| `components/research-paper-workspace.tsx`, `paper-review.tsx` | Paper list, upload (files and folders), review |
| `components/book-workspace.tsx`, `front-matter.tsx`, `committee-sheet.tsx` | Book workspace and front matter editor |
| `components/formatting-template.tsx`, `cover-picture.tsx` | Formatting template editor and the adjustable cover picture |
| `components/book-preview.tsx` | Research Paper Book preview |
| `components/poster-*.tsx` | Poster Book screens: posters, structure, preflight, preview, generate |
| `components/research-generate.tsx`, `generation-progress.tsx` | PDF generation and job progress |
| `components/history-view.tsx`, `account-settings.tsx`, `conference-source-panel.tsx` | Version history, settings sections, admin conference import |
| `lib/admin-api.ts`, `lib/subscriptions-api.ts` | Typed API clients (sessions, CSRF, errors) |
| `lib/paper-folder.ts` | Planning a folder upload (file order, files left out) |
| `lib/book-preview-pages.ts`, `lib/poster-book-pages.ts`, `lib/poster-book-checks.ts` | Page models and checks used by previews and preflight |
| `lib/site-nav.ts`, `lib/roles.ts`, `lib/university-identity.tsx` | Navigation, role labels, the signed-in user's identity |

## End-to-end tests (`e2e/`)

| File | Contents |
| --- | --- |
| `api_e2e.py` | API journey against a running stack |
| `browser_e2e.js` | Browser journey with Playwright, including axe-core accessibility checks and phone-width checks |
| `mock_payment_e2e.js` | Registration and payment with the development simulator |
| `subscription_e2e.js`, `razorpay_stub.py` | Registration and payment against a local Razorpay stand-in |
| `fixtures/` | Small sample papers, posters and images used by the tests |

## Scripts, deployment and docs

| Path | Contents |
| --- | --- |
| `scripts/test-all.sh` | Dependency audits, backend and frontend tests, production build; `--e2e` adds the end-to-end run |
| `scripts/e2e-stack.sh` | Builds a throwaway production stack, runs the end-to-end tests, removes it |
| `deploy/Caddyfile` | HTTPS reverse proxy configuration |
| `deploy/backup.sh`, `deploy/monitor.sh` | Database and file backups; health monitoring |
| `deploy/server-setup.sh`, `deploy/make-env.sh` | Prepare a fresh Ubuntu server; create `.env.production` with generated secrets |
| `deploy/smoke-test.sh`, `deploy/update.sh` | Read-only checks of a live site; upgrade with backup, checks and rollback |
| `docs/TECHNICAL_REFERENCE.md` | Configuration, data model, workflows, API, security and operations |
| `docs/DEPLOYMENT.md` | Production deployment guide |
| `docs/CLOUD_DEPLOYMENT_PLAN.md` | Hosting options compared, recommended setup, costs, approvals, rollback |
| `docs/AUDIT_REPORT.md` | Production-readiness audit: features, tests, security, database, payments |
| `docs/ENVIRONMENT.md` | Every setting with its default and purpose |
| `docs/FREE_DEMO_DEPLOYMENT.md` | Free portfolio demo on Vercel + Render + Neon: limits, steps, troubleshooting |
| `render.yaml`, `frontend/vercel.json` | Render Blueprint (API) and Vercel routing (web app) for the free demo |
| `backend/app/demo.py`, `backend/app/serve.py` | Fictional demo dataset and file restore; one-process start for small hosts |
| `docs/EMAIL.md`, `docs/SUBSCRIPTIONS.md`, `docs/CONFERENCE_SOURCE.md` | Email, subscriptions and conference import guides |
| `docs/screenshots/` | Screenshots used in the README |

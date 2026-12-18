<div align="center">

# ConferenceBookManager

**Turn a conference's accepted papers and posters into print-ready proceedings books.**

A multi-tenant web application for universities and conference organizers: upload the papers,
review what was extracted, design the cover and page template, and generate a typeset A4 PDF of
the Research Paper Book and the Poster Book.

[![CI](https://github.com/Mahin07/conference-proceedings-book-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/Mahin07/conference-proceedings-book-builder/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

<img src="docs/screenshots/15-book-preview.png" alt="Book preview: a spread of the generated Research Paper Book with page thumbnails" width="900">

</div>

---

## Table of contents

1. [Overview](#overview)
2. [Problem statement](#problem-statement)
3. [Objectives](#objectives)
4. [Key features](#key-features)
5. [Technologies used](#technologies-used)
6. [System architecture](#system-architecture)
7. [Folder structure](#folder-structure)
8. [Screenshots](#screenshots)
9. [Installation requirements](#installation-requirements)
10. [Local setup](#local-setup)
11. [Environment variables](#environment-variables)
12. [Database setup](#database-setup)
13. [How to run the project](#how-to-run-the-project)
14. [API documentation](#api-documentation)
15. [Main modules](#main-modules)
16. [Security considerations](#security-considerations)
17. [Testing](#testing)
18. [Known limitations](#known-limitations)
19. [Future enhancements](#future-enhancements)
20. [Contributing](#contributing)
21. [License](#license)
22. [Author](#author)

---

## Overview

ConferenceBookManager helps a university's conference team publish its proceedings. Each
conference gets two books:

- **Research Paper Book**: uploaded PDF and Word papers, put in order, with front matter
  (cover, title page, committees, preface, contents). PDF papers keep their original pages;
  Word papers are typeset from their text.
- **Poster Book**: poster images imported with a CSV of titles, authors and departments, laid out
  as spreads (the poster on one page, its details on the facing page).

Everything happens in the browser: upload, review, formatting, a page-by-page preview, and a
server-side PDF build that runs as a background job. Each university works in its own isolated
space with owner, editor and viewer roles, and a platform administrator manages universities,
conferences and registrations.

## Problem statement

Proceedings are usually assembled by hand. Someone collects dozens of papers in different page
sizes and formats, retypes titles and author lists into a contents page, builds committee and
preface pages in a word processor, numbers the pages, and repeats the work whenever a paper is
replaced. Posters are even harder to collect into a printable book. The result is slow, error-prone
and difficult to share between the people who do the work.

## Objectives

- Collect every paper and poster for a conference in one place, per university.
- Extract titles, authors, affiliations, abstracts and keywords automatically, and let a person
  review and correct them before anything is printed.
- Produce a consistent, print-ready A4 PDF with front matter, a contents page, running footers and
  page numbers, from one saved formatting template.
- Let several staff members work together with clear permissions.
- Keep each university's data separate and the application safe to run in production.

## Key features

**Papers and posters**
- Upload PDF and DOCX papers one by one, several at once, or a **whole folder** (subfolders
  included, natural file-name order, with a report of anything left out).
- Local text extraction (no external service) suggests title, authors, affiliations, abstract and
  keywords; a review screen shows the original PDF next to the editable details.
- Duplicate uploads are flagged; papers can be replaced, reordered, finalized and deleted.
- Poster import from images plus a CSV, validated first and imported all-or-nothing.
- List and grid views for conferences, papers, posters and staff.

**Book design and output**
- Front matter editor: book metadata, cover, title page, organizing and programme committees,
  preface, contents; sections can be imported from a Word document.
- Formatting template: page margins, typography, header logos, footer and numbering, contents
  style, and a cover designer with a background picture you can **drag and zoom** like a crop in a
  design tool. The preview and the PDF use the same maths, so the printed cover matches.
- Interactive preview (single page or spread, zoom, thumbnails, search, go to page).
- Poster Book structure view and preflight checks (blockers, warnings, notes) before printing.
- PDF generation as a background job with progress, cancel and retry; generated PDFs are kept,
  listed and downloadable by every member. Warnings report anything that needs attention.
- Version history of saves, imports and generated books.

**Teams and administration**
- Roles: owners manage everything and invite staff; editors upload, review, edit and generate;
  viewers read and download. Invitations are sent by email or shared as a one-time link from a
  Google Docs–style "Invite people" dialog.
- Profile menu and Settings page: account details, password change, sign out on this device or on
  all devices.
- Platform admin console: universities, conferences, registration requests, and a read-only
  import of conferences from an institution's own database with preview and sync.
- Public website with annual plans and organization registration; online payment through
  Razorpay (server-verified) and a clearly labelled development-only payment simulator.

## Technologies used

| Area | Technology |
| --- | --- |
| **Frontend** | Next.js 16 (App Router), React 19, TypeScript 5.7, Tailwind CSS 4, shadcn/ui on Radix UI, lucide-react icons, pdf.js (`pdfjs-dist`), react-pageflip, self-hosted fonts (Fontsource) |
| **Backend** | Python 3.12, FastAPI, Uvicorn, Pydantic Settings, SQLAlchemy 2, Alembic, PyJWT, bcrypt, httpx |
| **Documents and PDF** | ReportLab (typesetting and layout), pypdf (reading and merging PDFs), python-docx (Word papers and front matter), Pillow (images), bundled DejaVu fonts |
| **Database** | PostgreSQL 16 (psycopg 3); SQLite in memory for backend unit tests |
| **Payments and email** | Razorpay Orders API and Standard Checkout; SMTP with verified TLS (Mailpit as the local test inbox) |
| **Infrastructure** | Docker and Docker Compose, Caddy (automatic HTTPS in production), GitHub Actions CI |
| **Testing** | pytest, Vitest and Testing Library, Playwright browser tests, axe-core accessibility checks, pip-audit and npm audit |

## System architecture

```mermaid
flowchart LR
    Browser["Browser<br/>Next.js web app"] -->|"HTTPS /api<br/>cookie session + CSRF"| API
    subgraph Server ["Docker Compose (production)"]
        Caddy["Caddy<br/>HTTPS reverse proxy"] --> Web["Next.js server"]
        Caddy --> API["FastAPI API"]
        API --> DB[("PostgreSQL 16")]
        API --> Files[("File storage<br/>papers, images, PDFs")]
        API --> Worker["Background job worker<br/>PDF generation"]
        Worker --> DB
        Worker --> Files
    end
    Browser --> Caddy
    API -.->|"read-only, optional"| Source[("Institution<br/>conference database")]
    API -.-> SMTP["SMTP server"]
    API -.-> Razorpay["Razorpay"]
```

- The **web app** (Next.js) renders the public site, the university workspace and the admin
  console. It talks to the API only; it holds no secrets.
- The **API** (FastAPI) handles authentication, roles and tenant isolation, file uploads, text
  extraction, templates and front matter, and queues PDF builds.
- The **job worker** runs inside the API process and builds books with ReportLab and pypdf. Jobs
  are stored in PostgreSQL, so progress, cancel, retry and crash recovery need no extra service.
- **Files** (uploaded papers, images and generated PDFs) live on disk under `PAPER_STORAGE_DIR`.
- In production, **Caddy** serves HTTPS and routes `/api` to the API on the same origin.

## Folder structure

```
.
├── backend/                 FastAPI application
│   ├── app/                 Routes, models, schemas, PDF renderers, background jobs
│   │   ├── payments/        Payment gateway interface, Razorpay adapter, development simulator
│   │   └── fonts/           Bundled DejaVu fonts used in generated PDFs
│   ├── alembic/             Database migrations
│   └── tests/               pytest suite
├── frontend/                Next.js web app
│   ├── app/                 Pages (public site, university workspace, admin console)
│   ├── components/          Feature components; components/ui holds the shadcn/ui components
│   ├── lib/                 API client, helpers and hooks
│   └── tests/               Vitest tests
├── e2e/                     API and browser end-to-end tests
├── scripts/                 test-all.sh (every check), e2e-stack.sh (throwaway Docker stack)
├── deploy/                  Caddyfile, server setup, backup, update, smoke-test and monitoring scripts
├── docs/                    Technical reference, deployment plan, audit, environment, guides, screenshots
├── .github/workflows/       Continuous integration
├── docker-compose.yml       Local stack: PostgreSQL, API, web, Mailpit
├── docker-compose.dev.yml   Optional: web development server with live reload
└── docker-compose.prod.yml  Production stack behind Caddy
```

A file-by-file guide is in [docs/PROJECT_STRUCTURE.md](docs/PROJECT_STRUCTURE.md).

## Screenshots

All screenshots are of the running application with demo data (fictional university, people and
papers).

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/01-landing-page.png" alt="Landing page"><br><sub><b>Landing page</b>: what the product does, with plans and questions below.</sub></td>
    <td width="50%"><img src="docs/screenshots/06-conferences-dashboard.png" alt="Conferences dashboard"><br><sub><b>University workspace</b>: the university's conferences in a grid or list.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/08-research-papers.png" alt="Research papers"><br><sub><b>Research papers</b>: the book's manuscripts in order, with extracted details and status.</sub></td>
    <td><img src="docs/screenshots/10-paper-review.png" alt="Paper review"><br><sub><b>Paper review</b>: the original PDF beside the editable title, authors and abstract.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/13-cover-designer.png" alt="Cover designer"><br><sub><b>Cover designer</b>: drag and zoom the background picture; zoom and reset under the page.</sub></td>
    <td><img src="docs/screenshots/18-poster-book.png" alt="Poster book"><br><sub><b>Poster Book</b>: imported posters with their details, shown as a grid.</sub></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/16-generate-book.png" alt="Generate book"><br><sub><b>Generate book</b>: build the PDF on the server and download it.</sub></td>
    <td><img src="docs/screenshots/30-generated-research-book-pages.png" alt="Pages of a generated book"><br><sub><b>Generated PDF</b>: cover, committee, preface, contents, an original PDF paper and a typeset Word paper.</sub></td>
  </tr>
</table>

<details>
<summary><b>Public site and sign-in</b> (5 screenshots)</summary>

| | |
| --- | --- |
| ![Landing page](docs/screenshots/01-landing-page.png) | ![Annual plans](docs/screenshots/02-annual-plans.png) |
| Landing page | Annual plans (sample prices) |
| ![Organization registration](docs/screenshots/03-organization-registration.png) | ![Sign in](docs/screenshots/04-sign-in.png) |
| Organization registration | Sign in |
| ![Sign-in errors](docs/screenshots/05-sign-in-field-errors.png) | |
| A wrong password is reported under the password box | |

</details>

<details>
<summary><b>Research Paper Book</b> (12 screenshots)</summary>

| | |
| --- | --- |
| ![Conferences dashboard](docs/screenshots/06-conferences-dashboard.png) | ![Conference books](docs/screenshots/07-conference-books.png) |
| Conferences dashboard | A conference and its two books |
| ![Research papers](docs/screenshots/08-research-papers.png) | ![Upload papers](docs/screenshots/09-upload-papers.png) |
| Research papers | Upload files or a whole folder |
| ![Paper review](docs/screenshots/10-paper-review.png) | ![Book workspace](docs/screenshots/11-book-workspace.png) |
| Paper review | Book workspace and structure |
| ![Front matter editor](docs/screenshots/12-front-matter-editor.png) | ![Cover designer](docs/screenshots/13-cover-designer.png) |
| Front matter editor | Cover designer |
| ![Page template](docs/screenshots/14-page-template.png) | ![Book preview](docs/screenshots/15-book-preview.png) |
| Paper page template with header logos | Book preview (spread view) |
| ![Generate book](docs/screenshots/16-generate-book.png) | ![Version history](docs/screenshots/17-version-history.png) |
| Generate book | Version history |

</details>

<details>
<summary><b>Poster Book</b> (4 screenshots)</summary>

| | |
| --- | --- |
| ![Poster book](docs/screenshots/18-poster-book.png) | ![Poster book structure](docs/screenshots/19-poster-book-structure.png) |
| Imported posters | Book structure and spreads |
| ![Poster preflight](docs/screenshots/20-poster-preflight.png) | ![Poster book preview](docs/screenshots/21-poster-book-preview.png) |
| Preflight checks | Poster Book preview |

</details>

<details>
<summary><b>Team and account</b> (4 screenshots)</summary>

| | |
| --- | --- |
| ![Staff](docs/screenshots/22-staff.png) | ![Invite dialog](docs/screenshots/23-invite-dialog.png) |
| Staff and pending invitations | "Invite people" dialog |
| ![Profile menu](docs/screenshots/24-profile-menu.png) | ![Settings](docs/screenshots/25-settings.png) |
| Profile menu | Settings |

</details>

<details>
<summary><b>Platform admin console</b> (4 screenshots)</summary>

| | |
| --- | --- |
| ![Admin overview](docs/screenshots/26-admin-overview.png) | ![Admin universities](docs/screenshots/27-admin-universities.png) |
| Overview | Universities |
| ![Admin conferences](docs/screenshots/28-admin-conferences.png) | ![Registration requests](docs/screenshots/29-admin-registration-requests.png) |
| Conferences, with import from the conference database | Registration requests |

</details>

<details>
<summary><b>Generated PDFs and phone layout</b> (3 images)</summary>

![Pages of a generated Research Paper Book](docs/screenshots/30-generated-research-book-pages.png)

*Pages rendered from a generated Research Paper Book.*

![A spread of a generated Poster Book](docs/screenshots/31-generated-poster-book-spread.png)

*A Poster Book spread: the poster on the left, its details on the right.*

![The web app on a phone](docs/screenshots/32-mobile-views.png)

*The workspace at phone width.*

</details>

## Installation requirements

| To run | You need |
| --- | --- |
| The whole app (recommended) | [Docker Desktop](https://www.docker.com/products/docker-desktop/) or Docker Engine with the Compose plugin |
| The backend without Docker | Python 3.12 and a PostgreSQL 16 database |
| The frontend without Docker | Node.js 20 or newer (CI uses Node.js 22) |
| The end-to-end tests | Docker, Node.js and free ports 80 and 443 |

## Local setup

**1. Clone the repository**

```bash
git clone https://github.com/Mahin07/conference-proceedings-book-builder.git
cd conference-proceedings-book-builder
```

**2. Create your environment file**

```bash
cp .env.example .env              # PowerShell: Copy-Item .env.example .env
```

Open `.env` and set `JWT_SECRET` to a long random value of your own, for example the output of
`python -c "import secrets; print(secrets.token_urlsafe(48))"`. `.env` is ignored by Git; never
commit it.

**3. Build and start the stack**

```bash
docker compose up --build
```

This starts PostgreSQL, the API (it applies the database migrations on start), the web app and a
local test inbox (Mailpit). The first build takes a few minutes.

**4. Create the first platform administrator** (once, in a second terminal)

```bash
docker compose exec -e PLATFORM_ADMIN_BOOTSTRAP_ENABLED=true api python -m app.bootstrap_platform_admin
```

The command asks for an email and a password (at least 12 characters). It only creates the first
administrator.

<details>
<summary><b>Without Docker</b></summary>

Backend, from `backend/`. The API reads `.env` from the folder it starts in, so copy your `.env`
into `backend/` and change the host in `DATABASE_URL` from `db` to `localhost` (with a PostgreSQL 16
database running there):

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Frontend, from `frontend/`:

```bash
npm ci
npm run dev -- --port 3001
```

</details>

## Environment variables

Every variable is listed with a description in [`.env.example`](.env.example) (local development)
and [`.env.production.example`](.env.production.example) (production). The ones you need first:

| Variable | Purpose |
| --- | --- |
| `JWT_SECRET` | Signing key for sign-in tokens. **Required**: set a long random value. |
| `DATABASE_URL` | PostgreSQL connection used by the API and Alembic (host `db` inside Compose). |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database the `db` container creates on first start. |
| `FRONTEND_ORIGIN` | Address of the web app, allowed by CORS and used in email links. |
| `PAPER_STORAGE_DIR` | Where uploaded files and generated PDFs are stored. |
| `SMTP_*` | Outgoing email (invitations, activation, password reset). Optional locally. |
| `RAZORPAY_*` | Online payment keys. Leave empty to keep checkout off. |
| `APP_ENVIRONMENT` | `production` by default; `development` enables the API docs at `/docs`. |

All variables, with defaults, are documented in the
[technical reference](docs/TECHNICAL_REFERENCE.md#environment-variables).

## Database setup

The local stack creates the database and applies the migrations automatically. The schema is
managed with Alembic (`backend/alembic/versions/`); useful commands:

```bash
docker compose run --rm api alembic upgrade head      # apply all migrations
docker compose run --rm api alembic current           # show the current revision
docker compose run --rm api alembic revision --autogenerate -m "describe the change"
```

`docker compose down` stops the stack and keeps the data; `docker compose down -v` also deletes the
database volume. Tables and relationships are described in the
[technical reference](docs/TECHNICAL_REFERENCE.md#database-and-migrations).

## How to run the project

With the stack running:

| What | Address |
| --- | --- |
| Web app | http://localhost:3001 |
| API health check | http://localhost:8000/health |
| API docs (when `APP_ENVIRONMENT=development`) | http://localhost:8000/docs |
| Test inbox (Mailpit) | http://localhost:8025 |

A first walk-through:

1. Sign in to the **admin console** at http://localhost:3001/admin/login with the administrator
   you created.
2. **Add a university** with an owner email and a temporary password, then **add a conference**
   for it.
3. Sign in at http://localhost:3001/university/login as that owner, open the conference and choose
   the Research Paper Book or the Poster Book.
4. Upload papers (or a folder), review them, fill in the front matter, adjust the formatting
   template, check the preview, and select **Generate Book → Create PDF**.

The web container serves a production build. To edit the frontend with live reload, start the
stack with the development override:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

For a production server (HTTPS with Caddy, backups, monitoring), follow
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). The recommended cloud setup, its costs and the steps that
need the owner's approval are in [docs/CLOUD_DEPLOYMENT_PLAN.md](docs/CLOUD_DEPLOYMENT_PLAN.md);
a free portfolio demo on Vercel, Render and Neon (with its limits) is described in
[docs/FREE_DEMO_DEPLOYMENT.md](docs/FREE_DEMO_DEPLOYMENT.md);
the production-readiness audit is in [docs/AUDIT_REPORT.md](docs/AUDIT_REPORT.md).

## API documentation

The API is a REST/JSON API. With `APP_ENVIRONMENT=development`, interactive OpenAPI documentation is
served at `/docs` (it is disabled in production). Main groups:

| Area | Examples |
| --- | --- |
| Authentication | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout`, `POST /auth/logout-all`, `POST /auth/change-password`, `POST /auth/forgot-password` |
| Conferences | `GET /conferences`, `GET /conferences/{id}`, `GET /conferences/{id}/history` |
| Papers | `POST /conferences/{id}/papers`, `PATCH …/papers/{paper_id}`, `POST …/process`, `…/finalize`, `…/replace` |
| Posters | `POST /conferences/{id}/poster-imports`, `…/{batch}/images`, `…/{batch}/csv`, `…/{batch}/commit` |
| Front matter and formatting | `GET/PUT /conferences/{id}/front-matter`, `GET/PUT /conferences/{id}/formatting-template`, `…/cover-image`, `…/header-logo/{position}` |
| Books | `GET /conferences/{id}/books/{book_type}/preview`, `POST …/generation-jobs`, `GET /conferences/{id}/downloads` |
| Staff | `GET /staff`, `POST /staff/invitations`, `POST /invitations/accept` |
| Platform admin | `/platform-admin/universities`, `/platform-admin/conferences`, `/platform-admin/university-registrations`, `/platform-admin/conference-source` |
| Subscriptions | `GET /subscriptions/plans`, `POST /subscriptions/registrations`, `POST /subscriptions/payments/verify` |

Browser sessions use an httpOnly cookie plus an `X-CSRF-Token` header; API clients can send
`Authorization: Bearer <token>`. The complete list is in the
[technical reference](docs/TECHNICAL_REFERENCE.md#api-reference).

## Main modules

**Backend** (`backend/app/`)

| Module | Responsibility |
| --- | --- |
| `main.py` | FastAPI app, sign-in, conferences and router wiring |
| `dependencies.py`, `permissions.py` | Resolve the signed-in user and membership; the owner / editor / viewer permission matrix |
| `papers.py`, `paper_extraction.py`, `paper_storage.py` | Paper upload, local text and metadata extraction, safe file storage |
| `poster_imports.py`, `poster_import.py`, `poster_staging.py` | Poster staging, CSV validation and all-or-nothing import |
| `front_matter.py`, `front_matter_import.py` | Front matter editing and import from Word |
| `formatting_templates.py` | Per-book formatting template, header logos and cover picture |
| `research_book_pdf.py`, `poster_book_pdf.py`, `book_generation.py` | PDF rendering of both books and storing the result |
| `generation_jobs.py` | Background job queue: progress, cancel, retry, recovery |
| `book_preview.py`, `history.py` | Data for the interactive preview; change history |
| `staff.py`, `auth_sessions.py`, `password_reset.py`, `session_cookies.py`, `security.py`, `cors.py` | Staff invitations, sessions, password flows, cookies and CSRF, hashing and tokens, CORS |
| `platform_admin.py`, `university_registration.py`, `conference_sync.py` | Admin APIs, registration requests, read-only conference import |
| `subscriptions.py`, `payments/` | Plans, paid registration, Razorpay checkout and verification |
| `mailer.py`, `observability.py`, `rate_limit.py` | Email, logs and health checks, sign-in rate limits |

**Frontend** (`frontend/`)

| Area | Responsibility |
| --- | --- |
| `app/page.tsx`, `components/site/` | Public website: landing page, plans, questions |
| `app/university/…` | University workspace: conferences, both books, staff, settings |
| `app/admin/…`, `components/admin-shell.tsx` | Platform admin console |
| `components/research-paper-workspace.tsx`, `paper-review.tsx` | Paper list, upload (files and folders) and review |
| `components/front-matter.tsx`, `formatting-template.tsx`, `cover-picture.tsx` | Front matter editor, template editor, cover designer |
| `components/book-preview.tsx`, `poster-*.tsx` | Book preview and the Poster Book screens |
| `components/ui/` | shadcn/ui components themed for the app |
| `lib/admin-api.ts` | Typed API client: sessions, CSRF and error handling |

## Security considerations

- Passwords are hashed with bcrypt; sign-in tokens are short-lived JWTs that can be revoked
  ("sign out" and "sign out everywhere").
- The web app keeps the session in an httpOnly, `SameSite=Strict` cookie (`Secure` on HTTPS) and
  protects every change with a double-submit CSRF token.
- Every query is limited to the signed-in user's university; records of another university return
  `404`. Roles are read from the database on every request and enforced on the server.
- Sign-in and password-reset attempts are rate limited.
- Uploads are checked for type, size and decodability, including archive and pixel bombs; files are
  stored under generated names.
- Security headers (CSP and others) on the web app and the API; API docs are disabled in
  production; CORS only allows configured origins.
- Payments are verified on the server; webhooks are signature-checked. The payment simulator refuses
  to run outside development and test.
- Secrets come only from environment variables; `.env` files are ignored by Git. The repository
  contains placeholders and test-only keys.

Details: [technical reference → Authentication and tenant isolation](docs/TECHNICAL_REFERENCE.md#authentication-and-tenant-isolation).
Please report security problems privately to the maintainer rather than in a public issue.

## Testing

| Suite | Command | What it covers |
| --- | --- | --- |
| Backend | `cd backend && python -m pytest -q` | API, permissions, tenant isolation, extraction, PDF rendering, jobs, payments, email (in-memory SQLite; with `CBM_TEST_POSTGRES_URL`, also migrations and concurrency on PostgreSQL) |
| Frontend | `cd frontend && npm test && npm run typecheck && npm run build` | Components and helpers (Vitest), types, production build |
| Everything | `scripts/test-all.sh` | Dependency audits, both suites and the build |
| End to end | `scripts/test-all.sh --e2e` | Builds the production stack in Docker and runs the API and browser journeys with accessibility checks |
| Live site | `sh deploy/smoke-test.sh https://your-site` | 17 read-only checks of a deployed site (readiness, HTTPS, security headers, lock-down) |

The same stages run in GitHub Actions on every push to `main` and on pull requests
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)). Latest recorded results are in the
[technical reference](docs/TECHNICAL_REFERENCE.md#last-recorded-result-2026-12-18).

## Known limitations

- **Fonts:** the bundled DejaVu fonts cover Latin, Greek and Cyrillic. Text in scripts such as
  Devanagari prints as empty boxes; the app warns about it before you print.
- **Scanned papers:** text is read only from PDFs that contain selectable text; OCR is not
  performed. PDFs that need a password to open are refused.
- **Extraction is a suggestion:** titles that wrap over several lines and long author lists often
  need correcting on the review screen.
- **Subscriptions:** plan prices are placeholders, and subscription renewal, expiry and invoices are
  not implemented yet. Online payment has been tested against a Razorpay stub, not a live account.
- **Scaling:** rate limits and the generation limit are kept in memory, so the production setup runs
  one API process. A book is built in memory (roughly four times the size of its images and
  papers), so size the server for the largest book.
- **Accounts:** a person can belong to one university only; there is no university switcher.
- **Conference import:** the read-only conference sync has been tested against a stand-in database,
  not yet against a real institution database.

## Future enhancements

- Live Razorpay payments, plus bank-transfer payments recorded by the admin with GST invoices.
- Subscription start and end dates, renewal reminders and enforcement of plan limits.
- Fonts for Indian scripts such as Devanagari in generated books.
- OCR for scanned papers.
- A shared store (such as Redis) for rate limits, so the API can run as several processes.
- Terms, privacy and refund pages for the public site.

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, coding
conventions and the checks to run before opening a pull request. Notable changes are listed in
[CHANGELOG.md](CHANGELOG.md).

## License

Released under the [MIT License](LICENSE).

## Author

Maintained by **[Mahin07](https://github.com/Mahin07)**.

Questions and suggestions are welcome in
[GitHub Issues](https://github.com/Mahin07/conference-proceedings-book-builder/issues).

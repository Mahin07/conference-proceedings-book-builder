# Free portfolio demo: Vercel + Render + Neon

This guide puts a **public demonstration** of ConferenceBookManager online for ₹0:

| Part | Host | Plan |
|---|---|---|
| Web app (Next.js) | Vercel | Hobby (free, personal and non-commercial use) |
| API (FastAPI, PDF worker) | Render | Free web service |
| Database (PostgreSQL 16) | Neon | Free |
| Source code | GitHub | Free |

It is a demo, not a production deployment. The real production setup remains the single server
with Docker Compose ([DEPLOYMENT.md](DEPLOYMENT.md)); nothing in this guide changes it.

**Status (18 December 2026):** the code and configuration are ready and tested locally (section 8).
No account has been connected and nothing has been deployed. Section 6 lists the steps that only
you can do.

## 1. What visitors get, honestly

- **The first visit after a quiet spell is slow.** Render stops a free service after 15 minutes
  without traffic. Waking it takes Render up to a minute, plus about 45 seconds for the API to start
  at 0.1 CPU (measured). Vercel waits up to 120 seconds for the API, so the page loads, slowly.
- **Uploaded files and generated PDFs are temporary.** Render erases the service's disk whenever
  it sleeps, restarts or redeploys. The database (Neon) keeps everything else.
- **The demo data always comes back.** At every start the API recreates the fictional demo files,
  so the showcase conferences can always be opened, previewed and printed.
- **No email.** Render's free services cannot connect to SMTP ports, so invitations, activation and
  password-reset emails are not sent. Invitation links can still be copied from the Staff page.
- **No real payments.** Online payment is off. Razorpay test mode can be switched on (section 7);
  live keys are refused.
- A notice at the top of every page says all of this, and asks visitors not to upload personal or
  confidential documents.

## 2. How it fits together

```
Browser ──https──► Vercel (your-project.vercel.app)
                    ├─ pages: Next.js
                    └─ /api/* ──► forwarded to Render, with X-Origin-Secret ──► FastAPI on Render ──► Neon
```

**Why `/api` goes through Vercel.** Sign-in uses httpOnly `SameSite=Strict` cookies and a CSRF
cookie that the page must read. `*.vercel.app` and `*.onrender.com` are different sites, so if the
browser called Render directly, it would never send the session cookie and could not read the CSRF
cookie. Forwarding `/api` keeps everything on one site, exactly like Caddy does in production, with
no weakening of the cookie settings.

**Why the secret header.** Vercel overwrites `X-Forwarded-For` with the visitor's real address.
Render only appends to it, so anyone calling Render directly could invent an address and dodge the
sign-in rate limits. Vercel adds `X-Origin-Secret` to every forwarded request (`frontend/vercel.json`),
and the API refuses requests without it (403), except `GET /health` for Render's health check.
Only then does it trust the first `X-Forwarded-For` entry (`FORWARDED_FOR_MODE=leftmost`).

## 3. Compatibility findings

| Area | Finding | Resolution |
|---|---|---|
| Cookies, CSRF, CORS | Cross-site setup would break sign-in | `/api` proxied by Vercel; `NEXT_PUBLIC_API_BASE_URL=/api` |
| Client address for rate limits | Render keeps client-supplied `X-Forwarded-For` | Origin secret + `FORWARDED_FOR_MODE=leftmost` |
| Ephemeral disk | Uploads and PDFs vanish on sleep/restart/redeploy | Demo files restored at start; erased visitor files left out of books with a warning; clear message for erased PDFs; banner |
| 512 MB RAM | A 15-poster book of 6.5 MB photos killed the API in testing | `GENERATE_MAX_INPUT_MB=60` refuses oversized books before building (60 MB peaked at 413 MB) |
| 0.1 CPU | Importing the app takes ~30 s; three start commands took ~95 s | `python -m app.serve`: migrations, demo setup and server in one process (~45 s) |
| No pre-deploy step on free plans | Migrations need to run somewhere | `app.serve` runs `alembic upgrade head` at start (one instance, no race) |
| SMTP blocked | No email | Documented; invitation links can be copied |
| Neon | Scales to zero after 5 minutes; closes connections | Direct connection string, small pool, `pool_pre_ping`, 240 s recycle |
| Neon URL format | Dashboards show `postgresql://…` (psycopg2) | Converted to `postgresql+psycopg://` automatically |
| Alembic | A `%` in the database password crashed migrations | Escaped (fixed for every deployment) |
| In-memory rate limits and job queue | Reset when the service restarts | Acceptable for one instance; documented |
| Background PDF jobs | A job running when the service stops is retried once | Existing behaviour; its input files may be gone after a restart, then it fails with a clear message |
| Payments | Live payments must not run in a demo | `DEMO_MODE` refuses `rzp_live_` keys; payment off unless test keys are added |
| Vercel Hobby | Non-commercial use only | Fine for a portfolio demo |
| MongoDB Atlas | Not applicable | The app uses PostgreSQL |

## 4. Code and configuration changes

All of them are off unless the new settings are set, so the Docker Compose deployment behaves as
before (its full end-to-end suites still pass).

- `backend/app/config.py`: `DEMO_MODE`, `DEMO_PASSWORD`, `PROXY_SHARED_SECRET`, `FORWARDED_FOR_MODE`,
  `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`, `DATABASE_POOL_RECYCLE_SECONDS`,
  `GENERATE_MAX_INPUT_MB`; plain `postgres://` URLs accepted; unsafe combinations refused at start.
- `backend/app/origin_guard.py`: the `X-Origin-Secret` check.
- `backend/app/rate_limit.py`: `leftmost` client-address mode.
- `backend/app/demo.py`: `python -m app.demo ensure`, the fictional dataset and file restore.
- `backend/app/serve.py`: one-process start used by Render.
- `backend/app/book_generation.py`: book size guard; demo-mode handling of erased files.
- `backend/app/auth_sessions.py`: shared demo accounts cannot change their password.
- `backend/alembic/env.py`: `%` escaping.
- `frontend`: relative API address, `vercel.json`, the demo notice, no standalone bundle on Vercel.
- `render.yaml`: the Render Blueprint.

## 5. The demo dataset and accounts

Created by `python -m app.demo ensure` at every start (only what is missing):

- **Demo Institute of Technology** (fictional) with three accounts on the reserved `example.com`
  domain: `demo.owner@example.com`, `demo.editor@example.com`, `demo.viewer@example.com`. Their
  password is `DEMO_PASSWORD`, which you choose in the Render dashboard.
- **International Conference on Sustainable Computing (Demo)**: three finalized papers (generated
  PDFs), front matter, a cover picture and a header logo.
- **Student Research Poster Day (Demo)**: four posters with details, front matter and cover.

All names and texts are invented. Visitors can change the data; at the next start the demo accounts
are reactivated, their roles restored and missing demo papers added again. Nothing is deleted.
The shared accounts cannot change their password, so no visitor can lock the others out.
If you change `DEMO_PASSWORD` in Render, the next start applies it to all three accounts.

The demo deliberately has **no public platform-admin account**: the admin console shows every
organization's registrations. If you want one for yourself, see section 7.

## 6. Manual steps (you do these)

Nothing here costs money. Never paste the database URL, secrets or passwords into chat, issues,
screenshots or Git; type them only into the providers' dashboards.

### 6.1 Push the code to GitHub

The repository must contain this version (with `render.yaml` and `frontend/vercel.json`). Push it
to `main` as described in the delivery notes.

### 6.2 Neon: the database

1. Sign in at neon.com with GitHub and create a project: **Postgres 16**, region **AWS Asia Pacific
   (Singapore)** (close to Render's Singapore region).
2. Open **Connect** for the project. Turn **Connection pooling off**, so the host name has no
   `-pooler`, and copy the connection string. It starts with `postgresql://` and ends with
   `sslmode=require`. Keep it on your clipboard for the next step only.

The database stays empty; the API creates the tables at its first start. No existing database is
migrated or changed.

### 6.3 Render: the API

1. Sign in at render.com with GitHub. **New → Blueprint**, pick the repository. Render reads
   `render.yaml` and shows the service `cbm-demo-api` (Free, Singapore).
2. Fill in the three prompted values:
   - `DATABASE_URL`: the Neon string from 6.2.
   - `FRONTEND_ORIGIN`: `https://cbm-demo.vercel.app` for now (you correct it in 6.6).
   - `DEMO_PASSWORD`: a password of 12+ characters for the demo accounts. You will share it with
     visitors, so don't reuse a real password.
3. **Apply**. The first build takes several minutes. In **Logs**, wait for `demo: created: …` lines
   and `Uvicorn running`.
4. Note the service address, for example `https://cbm-demo-api.onrender.com` (Render may add a
   suffix if the name is taken).
5. Check it: `https://<render-address>/health` shows `{"status":"ok"}`, and
   `https://<render-address>/conferences` shows the 403 "only accepts requests through the site's own
   address" message. That 403 is correct.
6. **Environment** tab: reveal `PROXY_SHARED_SECRET` (Render generated it) and copy it for 6.5.

### 6.4 Point Vercel at your API

In `frontend/vercel.json`, replace `REPLACE-WITH-YOUR-RENDER-SERVICE` with your Render subdomain
(for example `cbm-demo-api`). Commit and push. This address is not a secret.

### 6.5 Vercel: the web app

1. Sign in at vercel.com with GitHub. **Add New → Project**, import the repository.
2. **Root Directory**: `frontend`. Framework preset: Next.js (detected).
3. **Environment Variables** (Production):
   - `NEXT_PUBLIC_API_BASE_URL` = `/api`
   - `NEXT_PUBLIC_DEMO_MODE` = `true`
   - `CBM_ORIGIN_SECRET` = the value copied in 6.3 step 6 (mark it **Sensitive**)
4. **Deploy**, then note the production address, for example `https://cbm-demo.vercel.app`.

### 6.6 Tell the API the web app's address

In Render → **Environment**, set `FRONTEND_ORIGIN` to the exact Vercel production address
(`https://…vercel.app`, no trailing slash) and save. Render redeploys by itself.

### 6.7 Check the live site

1. From Git Bash or WSL: `sh deploy/smoke-test.sh https://<your-project>.vercel.app`. Every line
   should say PASS (the webhook check shows 503 while payments are off).
2. Open the site, sign in at `/university/login` as `demo.owner@example.com`, open the research
   conference, generate the book and download it.
3. Upload a small PDF (under 4 MB). Vercel does not document a request-size limit for forwarded
   requests; if a larger upload fails with 413, keep demo files under 4 MB.
4. Wait more than 15 minutes, open the site again, and confirm it wakes up and the demo book still
   generates.

Only after these checks pass is the demo live. Then share the address and the demo account details
wherever you like.

### 6.8 GitHub

No GitHub secrets are needed: CI uses throwaway test credentials inside the runner, and Vercel and
Render read the repository through their own GitHub apps. `.env` files and `.vercel/` are ignored
by Git; a full-history secret scan found no credentials (section 8).

## 7. Optional extras

- **Razorpay test mode.** In Render, add `RAZORPAY_KEY_ID` (`rzp_test_…`), `RAZORPAY_KEY_SECRET` and
  `RAZORPAY_WEBHOOK_SECRET`. In the Razorpay Dashboard (test mode), create the webhook for
  `https://<your-project>.vercel.app/api/subscriptions/payments/razorpay/webhook` with events
  `payment.captured`, `order.paid` and `payment.failed`. A test payment then activates the
  organization, but the "set your password" email cannot be sent from Render Free, so the new owner
  cannot finish signing up. Live keys are refused while `DEMO_MODE=true`.
- **A platform admin for yourself.** On your own computer, in the `backend` folder with the
  requirements installed, set `DATABASE_URL` to the Neon string, `APP_ENVIRONMENT=production`,
  `JWT_SECRET` to any 32+ character value and `PLATFORM_ADMIN_BOOTSTRAP_ENABLED=true` in your
  terminal, then run `python -m app.bootstrap_platform_admin` and type the email and password when
  asked. Keep this account private.
- **Fewer cold starts.** An external uptime check calling `https://<render-address>/health` every
  10–14 minutes keeps the service awake. One always-on service uses about 744 of Render's 750 free
  hours a month. Files then survive longer, but are still erased on every redeploy or restart, so
  they are still temporary. Check Render's current free-plan terms first.

## 8. What was tested (18 December 2026)

A stand-in for the free stack ran locally: the API container from `backend/Dockerfile.prod` with
the exact `render.yaml` start command and environment, limited to **512 MB RAM** (and to **0.1 CPU**
for the timing runs); PostgreSQL 16 in place of Neon; the web app built the way Vercel builds it
(`VERCEL=1`, `/api`, demo mode); and a Caddy proxy doing what `vercel.json` does (forward `/api`,
add `X-Origin-Secret`, overwrite `X-Forwarded-For`, send HSTS).

| Check | Result |
|---|---|
| Backend tests (with PostgreSQL 16) | 448 passed, including 27 new free-hosting and demo tests |
| Frontend tests / typecheck | 91 passed / OK |
| API end-to-end through the proxy | 73/73 |
| Browser end-to-end through the proxy | 81/81, 0 console errors |
| Demo journey (banner, demo sign-in, first-party cookie, book generated and downloaded, password change refused) | 7/7 |
| `deploy/smoke-test.sh` through the proxy | 17/17 |
| Direct calls to the API without the secret | 403 (only `GET /health` open) |
| First start on an empty database, 0.1 CPU | 51 s to first answer, demo data created |
| Start after the disk was erased, 0.1 CPU | 45 s, all 11 demo files restored |
| Memory, whole end-to-end run | peak 206 MiB of 512 |
| 9 posters (58 MB) | built, peak 413 MiB |
| 10 posters (65 MB), 30 posters (194 MB) | refused with a clear message, no crash |
| Secret scan of all 84 commits (key, token, password and connection-string patterns) | no credentials; only test fixtures and development placeholders |

Not tested, because it needs your accounts: the real Vercel proxy (request-size limits, header
handling), Render's own wake-up time, Neon's TLS connection, and the live URLs.

## 9. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| First page takes a minute or shows a 502/504 | Render was asleep. Reload after a minute. If it persists, read Render → Logs. |
| "This API only accepts requests through the site's own address" | `CBM_ORIGIN_SECRET` in Vercel differs from `PROXY_SHARED_SECRET` in Render, or Vercel was not redeployed after changing it. |
| Signed in, then immediately signed out, or "Missing or invalid CSRF token" | The web app is calling Render directly: `NEXT_PUBLIC_API_BASE_URL` must be `/api`; redeploy Vercel after changing it. Also check `FRONTEND_ORIGIN`. |
| Render deploy fails with `demo setup failed: Set DEMO_PASSWORD` | Add `DEMO_PASSWORD` (12+ characters) in Render → Environment. |
| Render deploy fails with a database error | Use Neon's **direct** string (no `-pooler`) with `sslmode=require`; check that the Neon project is not suspended. |
| Render log: `FORWARDED_FOR_MODE=leftmost trusts…` | `PROXY_SHARED_SECRET` or `TRUST_PROXY_HEADERS` is missing; restore them from `render.yaml`. |
| Book warning "Left out N paper(s) whose uploaded file was erased…" | Expected after the server slept: upload those files again or delete them. |
| "The file is no longer available… generate the book again" | Expected: generated PDFs are erased when the server sleeps. |
| "This book's images and PDF files add up to … MB" | The 60 MB demo limit (512 MB RAM). Use fewer or smaller files. |
| An upload fails with 413 before reaching the API | A proxy size limit; keep files under 4 MB on the demo. |
| No emails arrive | Expected on Render Free (SMTP blocked). Copy invitation links from the Staff page. |
| Everything stops near the end of a month | Free monthly allowances used up (Render instance hours, Neon compute hours). They reset next month. |

## 10. Removing the demo

Delete the Vercel project, the Render service and the Neon project from their dashboards. That
removes all demo data. The repository and the Docker Compose production setup are unaffected.

Sources: [Render free instances](https://render.com/docs/free),
[Render Blueprint spec](https://render.com/docs/blueprint-spec),
[Render SMTP restriction](https://render.com/changelog/free-web-services-will-no-longer-allow-outbound-traffic-to-smtp-ports),
[Neon Free plan](https://neon.com/faqs/free-plan-limits-and-quotas),
[Vercel rewrites to external origins](https://vercel.com/docs/routing/rewrites),
[Vercel request headers](https://vercel.com/docs/headers/request-headers),
[Vercel proxied request timeout](https://vercel.com/changelog/cdn-origin-timeout-increased-to-two-minutes),
[Vercel Hobby plan](https://vercel.com/docs/plans/hobby).

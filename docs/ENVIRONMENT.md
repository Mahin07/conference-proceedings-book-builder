# Environment variables

Every setting the API reads, generated from `backend/app/config.py` (defaults are the code's own).
Set them in `.env` for local development (`.env.example`) and in `.env.production` for production
(`.env.production.example`); `docker-compose.prod.yml` already fills in the ones it controls.
Real values never go into Git: both `.env` files are ignored.

## Used only by Docker Compose

| Variable | Purpose | Production |
| --- | --- | --- |
| `SITE_ADDRESS` | Public domain name. Caddy gets an HTTPS certificate for it. | **Required** |
| `POSTGRES_DB`, `POSTGRES_USER` | Database name and user created on first start. | Required |
| `POSTGRES_PASSWORD` | Database password. | **Required, secret** |
| `NEXT_PUBLIC_API_BASE_URL` | API address compiled into the web app (build argument). | Set by compose to `https://SITE_ADDRESS/api` |
| `PDF_FONT_DIR` | Optional folder with DejaVu fonts (the fonts are bundled). | Not needed |

## Core

| Variable | Default | Purpose | Production |
| --- | --- | --- | --- |
| `DATABASE_URL` | local development URL | SQLAlchemy URL of the PostgreSQL database (API and Alembic). | Set by docker-compose.prod.yml from POSTGRES_*. |
| `JWT_SECRET` | development placeholder | Signing key for sign-in tokens. At least 32 random characters. | **Required.** The API refuses to start with a short or placeholder value. |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm. |  |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Lifetime of a sign-in token in minutes. |  |
| `APP_ENVIRONMENT` | `production` | `production`, `development` or `test`. Development enables `/docs` and development-only features. | Set to `production` by the production image. |
| `PAPER_STORAGE_DIR` | `var/papers` | Folder for uploaded papers, images and generated PDFs. | `/data` (a Docker volume) in production. |

## Sessions and sign-in

| Variable | Default | Purpose | Production |
| --- | --- | --- | --- |
| `SESSION_COOKIE_SECURE` | unset | Force the session cookie's Secure flag on or off. | Leave unset: on for an https site. |
| `FRONTEND_ORIGIN` | `http://localhost:3001` | Address of the web app: allowed by CORS and used in email links. | Set by docker-compose.prod.yml to `https://SITE_ADDRESS`. |
| `FRONTEND_ORIGINS` | empty | More allowed origins, comma separated. | Optional (for example a `www.` alias). |
| `CORS_ALLOW_LOCAL_NETWORK` | unset | Allow any localhost/private-network origin. Unset: on only when FRONTEND_ORIGIN is a local address. | Leave unset. |
| `LOGIN_SEPARATE_ERRORS` | true | `true`: sign-in errors name the wrong field (reveals whether an email has an account). `false`: one generic message. | Your choice; rate limits apply either way. |
| `PUBLIC_REGISTRATION_ENABLED` | false | Development-only `POST /auth/register`. | Keep `false`. |
| `PLATFORM_ADMIN_BOOTSTRAP_ENABLED` | false | Allows the one-time first-admin command. | Set only on the bootstrap command line. |
| `LOGIN_MAX_FAILURES` | `5` | Failed sign-ins per account and address before a lockout. |  |
| `LOGIN_MAX_FAILURES_PER_IP` | `30` | Failed sign-ins per address before a lockout. |  |
| `LOGIN_WINDOW_SECONDS` | `900` | Window in which failures are counted. |  |
| `LOGIN_LOCKOUT_SECONDS` | `900` | Lockout length. |  |
| `TRUST_PROXY_HEADERS` | false | Read the client address from X-Forwarded-For (only behind your own proxy). | `true` behind Caddy (set by compose). |
| `TRUSTED_PROXY_HOPS` | `1` | Number of proxies in front of the API. | `1` (Caddy). |
| `PASSWORD_RESET_TOKEN_MINUTES` | `30` | Lifetime of a password-reset link. |  |
| `PASSWORD_RESET_MAX_REQUESTS` | `5` | Reset requests allowed per window. |  |
| `PASSWORD_RESET_WINDOW_SECONDS` | `3600` | Window for reset requests. |  |

## Uploads and books

| Variable | Default | Purpose | Production |
| --- | --- | --- | --- |
| `PAPER_MAX_UPLOAD_BYTES` | `20971520` | Largest uploaded paper or image, in bytes. |  |
| `HEADER_LOGO_MAX_UPLOAD_BYTES` | `5242880` | Largest header logo, in bytes. |  |
| `GENERATE_MAX_POSTERS` | `500` | Most posters in one Poster Book. |  |
| `GENERATE_MAX_PAPERS` | `300` | Most papers in one Research Paper Book. |  |
| `GENERATED_KEEP_COUNT` | `10` | Generated PDFs kept per conference and book. |  |
| `GENERATE_MAX_CONCURRENT` | `1` | Books built at the same time per API process (each is held in memory). | Size RAM for it. |
| `GENERATE_WAIT_SECONDS` | `5` | How long a build request waits for a free slot before 503. |  |
| `JOB_WORKER_ENABLED` | true | Run the background PDF worker in the API process. | `true`. |
| `JOB_STALE_SECONDS` | `120` | A running job without a heartbeat for this long is marked interrupted. |  |

## Email and invitations

| Variable | Default | Purpose | Production |
| --- | --- | --- | --- |
| `SUPPORT_EMAIL` | empty | Contact address shown on the public site. |  |
| `INVITATION_DAYS` | `7` | Lifetime of staff invitation links (days). |  |
| `SMTP_HOST` | empty | SMTP server. Empty: no email is sent. | Needed for invitations, activation and password reset. |
| `SMTP_PORT` | `587` | SMTP port. |  |
| `SMTP_USERNAME` | empty | SMTP login. | Secret. |
| `SMTP_PASSWORD` | empty | SMTP password. | **Secret.** |
| `SMTP_USE_TLS` | true | Older switch, used when SMTP_SECURITY is auto. |  |
| `SMTP_SECURITY` | `auto` | `auto`, `starttls`, `ssl` or `none` (local test servers only). Certificates are always verified. | Unencrypted SMTP to another machine is refused in production. |
| `SMTP_TIMEOUT_SECONDS` | `15` | SMTP timeout. |  |
| `SMTP_FROM` | `ConferenceBookManager <no-reply@localhost>` | Sender address. | Must be at your own domain in production. |
| `SMTP_REPLY_TO` | empty | Reply-To address (defaults to SUPPORT_EMAIL). |  |

## Payments

| Variable | Default | Purpose | Production |
| --- | --- | --- | --- |
| `RAZORPAY_KEY_ID` | empty | Razorpay key id. Empty keys keep online payment off. | Use `rzp_test_` keys until live payments are approved. |
| `RAZORPAY_KEY_SECRET` | empty | Razorpay key secret. | **Secret.** |
| `RAZORPAY_WEBHOOK_SECRET` | empty | Secret typed when creating the webhook in the Razorpay Dashboard. | **Secret.** Webhook URL: `https://SITE_ADDRESS/api/subscriptions/payments/razorpay/webhook`. |
| `RAZORPAY_API_BASE` | `https://api.razorpay.com` | Razorpay API address (tests point it at a stub). | Leave the default. |
| `MOCK_PAYMENTS_ENABLED` | false | Development-only payment simulator (TEST / MOCK). | Refused in production. |
| `ACTIVATION_LINK_HOURS` | `72` | Lifetime of the post-payment "set your password" link. |  |

## Conference import

| Variable | Default | Purpose | Production |
| --- | --- | --- | --- |
| `CONFERENCE_SOURCE_URL` | empty | Read-only database URL for importing conferences. Empty: off. | Secret if it contains a password. |
| `CONFERENCE_SOURCE_QUERY` | empty | SELECT that maps the source columns (see CONFERENCE_SOURCE.md). |  |
| `CONFERENCE_SOURCE_SYSTEM` | `conference-db` | Name stored on imported conferences. |  |
| `CONFERENCE_SOURCE_UNIVERSITY_MAP` | empty | JSON object mapping source university keys to slugs. |  |
| `CONFERENCE_SOURCE_TIMEOUT_SECONDS` | `30` | Query timeout. |  |
| `CONFERENCE_SOURCE_MAX_ROWS` | `20000` | Most rows read per sync. |  |

## Monitoring

| Variable | Default | Purpose | Production |
| --- | --- | --- | --- |
| `LOG_FORMAT` | empty | `json` or `text`; empty means json in production, text elsewhere. |  |
| `LOG_LEVEL` | `INFO` | Log level. |  |
| `ALERT_WEBHOOK_URL` | empty | Incoming webhook (Slack/Teams style) for operator alerts. | Recommended. |
| `ALERT_THROTTLE_SECONDS` | `900` | Same alert at most once per this many seconds. |  |
| `MIN_FREE_DISK_MB` | `500` | Readiness fails below this much free space for files. |  |

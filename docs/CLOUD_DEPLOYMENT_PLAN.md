# Cloud deployment plan

**Status (18 December 2026): plan only.** No cloud account, server, domain or paid service has been
created. The steps marked **Approval** need the project owner's go-ahead before anyone carries
them out. Prices were checked on 18 December 2026; confirm them in the provider's console before
buying, because they change.

## 1. What the application needs from a host

These requirements come from the code, not from preference:

| Need | Why | Consequence for hosting |
|---|---|---|
| PostgreSQL 16 | SQLAlchemy models, 16 Alembic migrations, row locks (`SELECT … FOR UPDATE`) for payments, partial unique indexes for book jobs | A relational database. **MongoDB Atlas does not apply.** |
| A persistent disk for `/data` | Uploaded papers, posters, logos, covers and generated PDFs are files on local disk (no object storage yet) | Needs a disk that survives restarts and deploys. Serverless platforms are out. |
| One API process | Rate limits and the "one book build at a time" limit are kept in memory; the PDF job worker runs inside the API | Scale up (more RAM), not out, until those move to shared services. |
| RAM for book builds | A book is assembled in memory, about 4× the size of its inputs (40 large posters ≈ 1.1 GB peak) | 4 GB of RAM is the sensible minimum; 2 GB only with small books. |
| Large uploads, long requests | Up to 250 MB per upload request; a book build can take minutes | Rules out request-time-limited function platforms for the API. |
| Web app and API on one site | Session cookies are `httpOnly`, `SameSite=Strict`, and the browser calls `/api` on the same origin | Simplest when one proxy serves both, as `docker-compose.prod.yml` already does. |

The repository already contains a tested single-server production setup: `docker-compose.prod.yml`
(PostgreSQL, a migration step, the API, the web app and Caddy for automatic HTTPS). It has passed
the full end-to-end suites (API 73/73, browser 81/81) on Linux with Docker.

## 2. Options compared

Monthly prices in US dollars, before tax, for roughly the same capacity (2 vCPU, 4 GB RAM).

| Option | How CBM would run | Approx. monthly cost | Fit | Main limitation |
|---|---|---|---|---|
| **AWS Lightsail**, 4 GB instance, Mumbai | The existing Compose stack, unchanged | **$24** (includes 80 GB SSD, static IP, DNS; Mumbai bundles include half the usual 4 TB transfer) + snapshots at $0.05/GB-month | Good | You run the server (updates, backups); a single machine |
| DigitalOcean, 4 GB Droplet, Bangalore | The existing Compose stack, unchanged | $24 (the GitHub Student Developer Pack has offered DigitalOcean credit to verified students) | Good | Same as Lightsail |
| Azure VM, `B2pls_v2` (Arm, 2 vCPU, 4 GB), Central India | The existing Compose stack | $16.35 compute, **plus** a managed disk and a public IP billed separately | Good, untested | Arm images not tested here; costs spread over several meters. Azure for Students credit can cover it while it lasts. |
| Render | Web service (Next.js) + web service with a disk (API) + managed PostgreSQL | API needs 4 GB: Pro $85; web Starter $7–Standard $25; disk $0.25/GB; Postgres from about $19; workspace fee | Poor | A service with a disk gets no zero-downtime deploys and one instance; web and API on separate hostnames needs code changes; 4–5× the cost |
| Railway | Services + volume + PostgreSQL, billed by usage | RAM $10/GB-month and CPU $20/vCPU-month, so a 4 GB API alone is ≥ $40 + plan ($5 Hobby / $20 Pro) | Poor | Hobby volumes limited to 5 GB; usage-based cost is harder to predict; sign-ups required a paid plan after an October 2026 security incident |
| Vercel | Web app only (the API cannot run there) | Hobby is free but **non-commercial only**; Pro $20 per member | Not for this app | Would split the site across two hosts and still need a server for the API and files |
| MongoDB Atlas | — | — | Not applicable | CBM uses PostgreSQL |

## 3. Recommendation

**One Ubuntu 24.04 LTS virtual machine with 4 GB RAM in an Indian region, running the existing
`docker-compose.prod.yml` unchanged. First choice: AWS Lightsail, 4 GB plan, Mumbai (ap-south-1).**

Why:

- It is the architecture the project was built and tested for; nothing has to be rewritten.
- A fixed monthly price that includes disk, static IP and transfer, which suits a project
  that charges universities in INR and needs predictable costs.
- Mumbai is close to the expected users (Indian universities, Razorpay).
- Automatic daily snapshots give a whole-server backup on top of `deploy/backup.sh`.
- No lock-in: the same scripts run on DigitalOcean, Azure or any Ubuntu server, and a Lightsail
  snapshot can later be exported to EC2.

If you would rather start on student credit, DigitalOcean (Bangalore) or Azure (Central India)
work with exactly the same steps; only section 6A changes.

### Estimated recurring cost (Lightsail)

| Item | Monthly |
|---|---|
| Lightsail Linux instance, 4 GB / 2 vCPU / 80 GB SSD | $24.00 |
| Automatic snapshots (7 kept, charged for changed data only), about 10–20 GB | about $0.50–$1.00 |
| Domain name | about $1 (yearly fee, depends on the registrar and the ending) |
| Email sending (password resets, invitations) | usually $0 on a transactional email provider's free tier at this volume |
| Razorpay | no fixed fee; Razorpay charges per successful payment |
| **Total** | **about $26 a month** |

Upgrade path if books get larger: the Lightsail 8 GB plan ($44) by restoring a snapshot onto the
bigger plan.

## 4. Target architecture

```
          Internet (HTTPS 443, HTTP 80 → redirect)
                          │
             ┌────────────▼─────────────┐  Lightsail instance (Ubuntu 24.04, 4 GB, Mumbai)
             │ proxy: Caddy             │  automatic Let's Encrypt certificates, HSTS
             │   /api/* → api:8000      │
             │   /*     → web:3000      │
             └──────┬─────────────┬─────┘
                    │             │
          ┌─────────▼───┐   ┌─────▼───────────┐
          │ web: Next.js│   │ api: FastAPI     │──► SMTP provider (emails)
          └─────────────┘   │ + PDF job worker │──► Razorpay (test mode first)
                            └─────┬───────┬────┘
                     ┌────────────▼┐   ┌──▼──────────────┐
                     │ db: Postgres│   │ /data volume     │
                     └─────────────┘   │ uploads + PDFs   │
                                       └──────────────────┘
   Backups: deploy/backup.sh daily (database dump + files) + Lightsail automatic snapshots
   Monitoring: /api/health/ready, deploy/monitor.sh every 5 minutes → ALERT_WEBHOOK_URL
```

Only Caddy publishes ports. PostgreSQL, the API and the web server are not reachable from the
internet.

## 5. Approvals and who does what

| # | Step | Cost | Done by | Approval |
|---|---|---|---|---|
| 1 | Create an AWS account (card needed) | none by itself | Owner | **Approval** |
| 2 | Create the Lightsail 4 GB instance in Mumbai | $24/month | Owner, following 6A | **Approval** |
| 3 | Buy a domain (or use a subdomain the owner already controls) | about $10–20/year | Owner | **Approval** |
| 4 | Email provider account for SMTP | usually free tier | Owner | **Approval** if paid |
| 5 | Razorpay **test mode** keys and webhook | free | Owner | — |
| 6 | Razorpay **live mode** | per-payment fees | Owner | **Separate approval**, after the blockers in section 10 are fixed |

## 6. Deploying (after approval)

### 6A. Create the server (Lightsail console)

1. Lightsail → **Create instance** → Region **Mumbai (ap-south-1)** → Linux/Unix → **OS Only →
   Ubuntu 24.04 LTS** → plan **4 GB RAM, 2 vCPUs, 80 GB SSD** → name it `cbm-prod`.
2. On the instance's **Snapshots** tab, turn on **automatic snapshots**.
3. **Networking** tab: create a **static IP** and attach it. In the IPv4 firewall keep SSH (22) and
   HTTP (80) and **add HTTPS (443)**.
4. At your domain's DNS provider, create an `A` record for the site name (for example
   `books.yourdomain.in`) pointing at the static IP. Wait until it resolves.

### 6B. Prepare the server (browser SSH from the Lightsail console)

```bash
sudo apt-get update && sudo apt-get install -y git
git clone https://github.com/Mahin07/conference-proceedings-book-builder.git /tmp/cbm-setup
sudo sh /tmp/cbm-setup/deploy/server-setup.sh        # Docker, swap, firewall, security updates
exit                                                 # sign in again so the docker group applies
```

If the repository is private, clone it with a read-only deploy key or a fine-grained token
created on GitHub, entered on the server, never pasted into chat.

### 6C. Configure and start

```bash
git clone https://github.com/Mahin07/conference-proceedings-book-builder.git /opt/cbm
cd /opt/cbm
sh deploy/make-env.sh books.yourdomain.in            # random DB password and JWT secret, never shown
nano .env.production                                 # add SMTP_*, SMTP_FROM, SUPPORT_EMAIL, ALERT_WEBHOOK_URL
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
sh deploy/smoke-test.sh https://books.yourdomain.in  # every line must say PASS
```

Create the first platform administrator. The script asks for the email and password on the
server's terminal; type them there:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production exec -it \
    -e PLATFORM_ADMIN_BOOTSTRAP_ENABLED=true api python -m app.bootstrap_platform_admin
```

### 6D. Backups and monitoring (cron)

`crontab -e` on the server:

```cron
30 2 * * * cd /opt/cbm && BACKUP_KEEP_DAYS=14 sh deploy/backup.sh /var/backups/cbm >> /var/log/cbm-backup.log 2>&1
*/5 * * * * /opt/cbm/deploy/monitor.sh https://books.yourdomain.in >> /var/log/cbm-monitor.log 2>&1
```

(Create the log files once: `sudo touch /var/log/cbm-backup.log /var/log/cbm-monitor.log && sudo chown $USER /var/log/cbm-*.log`.)

Keep at least one copy **off the server**: once a week, download the newest pair of files from
`/var/backups/cbm` (for example with WinSCP or `scp`) to a computer or storage the owner controls.
Backups contain all user data, including password hashes: store them as carefully as the server.

### 6E. Razorpay in test mode

Follow [SUBSCRIPTIONS.md](SUBSCRIPTIONS.md), "Setting it up", with **test mode** keys:

1. In the Razorpay Dashboard (test mode) create API keys and a webhook to
   `https://books.yourdomain.in/api/subscriptions/payments/razorpay/webhook` with events
   `payment.captured`, `order.paid`, `payment.failed`. Make up the webhook secret in the dashboard.
2. Type the key id, key secret and webhook secret into `.env.production` **on the server**
   (`nano .env.production`), then `docker compose … up -d` to restart the API.
3. Register a test organization on the site and pay with one of Razorpay's test payment methods.
   Check that the organization is activated once, the activation email arrives, and the payment is
   listed for the platform admin.

## 7. Secrets

- Never paste passwords, API keys, database credentials or private keys into chat, email,
  screenshots, issues or Git.
- `deploy/make-env.sh` generates the database password and `JWT_SECRET` on the server and never
  prints them. Everything else is typed into `.env.production` on the server or into the
  provider's dashboard. The file is mode 600 and ignored by Git.
- If a secret leaks: change `JWT_SECRET` (signs everyone out), regenerate Razorpay keys and the
  webhook secret in the Razorpay Dashboard, change the SMTP password at the email provider, and
  for the database run `ALTER USER` inside the `db` container and update `.env.production`.

## 8. Staging

A permanent second copy does not fit on a 4 GB server. Two cheaper ways to test before production:

1. **Throwaway local stack (free):** `scripts/e2e-stack.sh` builds the exact production stack on
   any machine with Docker, runs the API and browser suites, and removes it.
2. **Temporary staging server (cents per hour):** before a risky upgrade, create a new Lightsail
   instance from the latest snapshot, point a `staging.` name at it, and **before starting it,
   remove `SMTP_HOST` and the `RAZORPAY_*` keys from its `.env.production`** so it cannot email
   real users or take payments. It holds a copy of real data: delete the instance afterwards.

## 9. Upgrades and rollback

- **Upgrade:** `sh deploy/update.sh https://books.yourdomain.in` (or a tag, e.g. `v1.1.0`). It backs
  up, switches the code, rebuilds, runs the migrations and the smoke test.
- **A failed upgrade without a database change** is rolled back automatically by the script
  (tested: the previous version was running again within seconds, no data touched).
- **A failed upgrade with a database change** is not rolled back automatically, because the old
  code may not work with the new schema. The script prints two choices: fix forward, or restore
  the backup it took a few minutes earlier (tested end to end; data saved since that backup is
  lost, so this is the owner's decision).
- **Whole-server problems:** create a new instance from the last good snapshot and move the static
  IP to it.
- **Never** run `alembic downgrade` on production: several downgrades drop tables.

## 10. Before switching on live payments (separate approval)

- Terms of Service, Privacy Policy and Refund/Cancellation pages (Razorpay asks for them; the
  site has none yet).
- Real plan prices (the installed plans are labelled "Sample prices" and refuse live keys).
- One complete test-mode payment on the live server (section 6E).
- Working email (activation links are sent by email).

## 11. Moving away later

`deploy/backup.sh` output (database dump + files archive) restores onto any server prepared with
sections 6B–6C (restore commands in [DEPLOYMENT.md](DEPLOYMENT.md), section 6). Then point DNS at
the new server. This is also the migration path between providers.

## 12. What has and has not been verified

| Verified on 18 Dec 2026 (Linux, Docker 29) | Not yet verified |
|---|---|
| Full production stack: API 73/73, browser 81/81, 0 console errors | A real domain with Let's Encrypt certificates |
| `deploy/smoke-test.sh`: 17/17 checks on the stack | `deploy/server-setup.sh` on a real Ubuntu VM (linted only) |
| `deploy/update.sh`: success, automatic rollback, and migration-change paths | Arm (Azure `B2pls_v2`) images |
| `deploy/backup.sh` + documented restore: same row counts, sign-in works | Email delivery from the production server |
| `deploy/make-env.sh`: secrets generated, never printed, mode 600, accepted by the API's production checks | Razorpay test mode with real test keys |

Sources: [Lightsail pricing](https://aws.amazon.com/lightsail/pricing/),
[Lightsail snapshots FAQ](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-faq-snapshots.html),
[Render pricing](https://render.com/pricing), [Railway pricing](https://railway.com/pricing),
[Vercel Hobby plan](https://vercel.com/docs/plans/hobby), [Vercel pricing](https://vercel.com/pricing),
[Azure VM prices (cloudprice.net)](https://cloudprice.net/vm/Standard_B2pls_v2),
[Azure for Students](https://azure.microsoft.com/en-us/free/students/),
[DigitalOcean for GitHub students](https://www.digitalocean.com/github-students).

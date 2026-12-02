# ConferenceBookManager: Final Project Report

Date: 2026-12-01. Work started from `ConferenceBookManager_0_1_updated_1.zip`; your original files were never modified.

| Phase | What | Where it is |
|---|---|---|
| Phase 1 | Production readiness: 23 fixes, Docker production setup | committed, `e5faeff..7d90650` |
| Phase 2 | Staff, background PDF jobs, conference sync, cookie sessions, monitoring, CI, deployment docs | committed, `7d90650..4f07422` |
| Phase 3 | Public website, annual subscriptions with Razorpay, full visual redesign, admin console theme | **not committed** (your instruction for this phase); 46 changed and 14 new files on top of `4f07422` |

Commit `e5faeff` is your project exactly as received.

**Overall rating: 8 / 10.** The core product (turning conference papers and posters into a typeset, print-ready book) is complete, secure and well tested, and it now looks like a professional academic product. The rating is held back by the subscription business side: payments and activation work, but renewal, expiry, plan limits and invoices do not exist yet, and no real Razorpay test payment has been made. Section 9 explains the score; Phase 2 alone was rated 8.5 for production readiness, and the lower overall number reflects the larger scope, not lower quality.

---

## 1. Phase 3: what was built

### Public website and annual subscriptions

| Area | What now exists |
|---|---|
| **Public website** (`/`) | Explains the product, shows what goes into each book, how it works, plans and questions. Navy & gold, works on phones. |
| **Plans** | Three annual plans stored in the database (Department, Institution, Consortium). They carry **sample prices**, labelled as such on the site, and cannot be charged with live keys until a platform admin sets real prices. |
| **Registration** (`/university/register`) | For a **university** or an **independent conference organizer**: organization, contact person, designation, official email, phone, website, address. The draft survives a page reload. One organization per email. The original admin-reviewed request form still exists at `/university/register?mode=request`. |
| **Payment** (`/university/register/payment`) | Razorpay Checkout in INR. The amount always comes from the plan in the database. Clear states: awaiting payment, cancelled, failed (with reason and retry), pending verification, needs checking, received. A private link (also emailed) reopens the registration later. |
| **Verification** | The browser is never trusted. A payment counts only after the server checks Razorpay's signature **and** fetches the payment from Razorpay to confirm it is captured, belongs to the order, and has exactly the stored amount and currency. Webhooks (`payment.captured`, `order.paid`, `payment.failed`) are signature-checked and processed once per event id. Activation happens at most once; wrong amounts, wrong currency and second payments are recorded and alerted, never activated. |
| **Activation** (`/activate`) | After verified payment the organization and its owner account are created automatically. The owner gets an email with a single-use, expiring link (72 h by default, stored only as a hash) to set their own password. **No password is ever emailed.** If email is not configured, the payment page says so and offers "Send the activation email again". |
| **Admin** | Platform admins set real prices and plan details, and list recent payments for reconciliation (API; see `docs/SUBSCRIPTIONS.md`). |

### Visual redesign

| Area | What changed |
|---|---|
| **University side: navy & gold** | Deep navy, gold accents, a pale blue-grey background and white panels. Book-style serif headings (Newsreader) and a clean sans-serif (Hanken Grotesk), now **self-hosted** instead of loaded from Google. |
| **New layouts** | A navy sidebar (logo, your university's name, menu with icons, role and sign-out) replaces the old top menu, with a slide-in menu on phones. The dashboard was rebuilt: a welcome panel with counts, search and sort, and a card with a book cover for each conference. Sign-in and account pages share a navy side panel. |
| **Every workspace screen** | Papers, review, book workspace, front matter editor, formatting template editor, preview, generate, history, poster screens, staff, records: all restyled. The previews' dark "reading room" is now deep navy. |
| **Book pages unchanged** | The pages shown inside previews and editors keep their black-on-white print colours, checked automatically, so what you see still matches the PDF. |
| **Admin panel: slate & teal console** | A different theme so it is always clear which side you are on: graphite sidebar with a "Platform console" tag, teal accent, compact sans-serif headings, its own sign-in page. The overview's placeholder card ("Management: Global") was replaced by an **Access requests** card that counts pending requests, links to them and turns amber when any are waiting. |

Compatibility:
- Nothing was removed. Every Phase 2 feature, page and endpoint still works (the end-to-end suites prove it).
- 10 endpoints were added (93 in total). The sign-in identity (`/auth/me`) gained two optional fields, `university_name` and `organization_code`; existing fields are unchanged.
- 4 tables were added (22 in total), through migration 0015, which only adds.
- 2 pages were added (29 in total): `/activate` and the payment page.

## 2. Bugs found and fixed in Phase 3

| Bug | Found by | Fix |
|---|---|---|
| The new theme turned headings on rendered book pages navy, so the cover title in the preview was navy on a dark cover | Automated check comparing book pages with the theme on and off | Theme headings exclude rendered pages |
| Removing the Google Fonts link left about 120 font settings in the workspaces falling back to substitute fonts | Font check during the redesign | All point at the self-hosted fonts |
| The book preview could be scrolled sideways on phones (hidden "coming soon" tab labels widened the page) | Phone-width overflow check | Labels are contained in the tab bar |
| The poster preview jumped down the page when opened, hiding its header (existed before) | Screenshot review | Only the thumbnail strip scrolls now |
| In the book preview, the cover and title-page thumbnails showed white text on a white tile (existed before) | axe contrast scan | Thumbnails use the page's own colours |
| Accessibility: the phone "Menu" button's spoken name differed from its text; book cover links and drag/lock icons had invalid or mismatched labels; poster structure tables could not be scrolled by keyboard; thumbnail labels were below 4.5:1 contrast | axe scans of all 34 pages at desktop and phone width | All fixed; 0 violations now |
| The test payment stand-in reused order ids after a restart, which the database correctly refused | Subscription end-to-end run | Test tool only: ids are unique per run |

## 3. Tests run (final code)

| Suite | Result |
|---|---|
| Backend (pytest) | **317 passed** (301 in Phase 2). New tests cover the whole subscription flow with a fake Razorpay server: forged signatures, duplicate webhooks, wrong amount or currency, failed then retried payment, second payment after activation, expired activation link, duplicate registrations, checkout without keys. |
| PostgreSQL migration test (0001→0015, models match schema) | **14 passed** |
| Frontend (Vitest) | **60 passed**; TypeScript check and production build pass |
| Dependency audits | `pip-audit` **0**, `npm audit` (production) **0** known vulnerabilities |
| `scripts/test-all.sh` | **All stages pass** |
| API end-to-end, production Docker stack | **73 / 73** |
| Browser end-to-end, production Docker stack | **75 / 75**, 0 console errors |
| Subscription journey in a real browser (`e2e/subscription_e2e.js`) | **21 / 21**, 0 console errors: register, cancel, fail, pay, verify, activation email, set password, sign in, duplicate email, phone widths, axe |
| Accessibility (axe, WCAG 2.1 A/AA) | **0 violations on all 34 pages**, at desktop (1440 px) and phone (390 px) width |
| Rendered book pages | Checked on screen and in print mode: no theme colour inside any book page |

One honest note: when I first reported the redesign as fully tested, the backend suite had not been rerun. Rerunning it for this report found one failing test, which compared the sign-in identity response exactly and did not expect the two new fields. The test was updated (and now also checks the university name); the code was correct.

## 4. Performance (measured in Phase 2)

| Measurement | Result |
|---|---|
| Research book, 150 papers (1,814 pages), background job | 11.1 s, with progress updates |
| Poster book, 200 posters | 11.6 s, 1.10 GB peak (was 42 s, 1.71 GB before Phase 1) |
| Conference sync, 500 source rows | preview 0.03 s, sync 0.18 s |

## 5. Security summary

**In place:**
- bcrypt passwords; short-lived sessions in httpOnly cookies with CSRF checks; sign-out everywhere;
- login, password-reset, invitation, registration (5 per hour per address), private-link and activation-email rate limits;
- tenant isolation and a server-side role matrix;
- payments verified only on the server (signature + Razorpay API + amount and currency), idempotent webhooks, activation at most once, amounts never taken from the browser;
- activation and invitation links are single-use, expiring, stored as hashes; no passwords in email;
- gateway credentials only in environment variables; Razorpay allowed in the Content Security Policy;
- upload validation, security headers, API docs off in production, logs free of sensitive data;
- 0 known dependency vulnerabilities.

**Not in place:**
- no external security audit or penetration test;
- the CSP allows inline scripts (Next.js);
- tenant isolation is enforced by the application, not by database row-level security.

## 6. What still needs you

1. **Razorpay.** Create test-mode keys and a webhook (`docs/SUBSCRIPTIONS.md`, step by step), put them in `.env.production`, and make **one real test-mode payment** end to end. Then set real prices and switch to live keys.
2. **SMTP.** Needed for activation, invitation and password-reset emails. Without it, activation shows "email delivery pending" and staff links are copied by hand.
3. **Conference database.** The sync is built; it needs your read-only connection details and column names (`docs/CONFERENCE_SOURCE.md`).
4. **Commit Phase 3.** The landing page, subscriptions and redesign are not committed (your instruction). Until they are, they exist only in your working copy and this zip.
5. Optional: an alert webhook URL and a cron entry for `deploy/monitor.sh`.

## 7. Known limitations

**Subscriptions (the main gap):**
- No renewal, expiry handling or renewal reminders: a subscription runs for the plan's duration from payment, but nothing happens when it ends.
- Plan limits (conferences a year, staff seats) are shown on the site but **not enforced**.
- No GST invoices and no refunds.

**Product:**
- Devanagari (Hindi/Marathi) and Chinese/Japanese text can't be printed yet; generation warns instead of printing empty boxes.
- Lists aren't paginated. A person can belong to one university only.
- Rate limits are per API process (the production setup runs one).
- Error tracking is in-process; there is no external service such as Sentry.
- The text of a PDF page drawn in the preview canvas can't be read by screen readers (the original can be downloaded).
- Some workspace screens kept their original layout and only received the new colours, buttons and type; small all-caps labels remain on a few of them.

## 8. What I could not test

- **A real Razorpay payment.** Tests use a local stand-in for Razorpay's API and a scripted stand-in for its payment window.
- **Real email delivery, your real conference database, a real domain certificate.**
- **Windows and Docker Desktop, and GitHub Actions** (the workflow has never run on GitHub).
- **Real screen readers** (only automated axe scans and scripted keyboard checks) and **load** with many users.

## 9. Rating: 8 / 10

| Area | Score | Why |
|---|---|---|
| Core features (papers, posters, front matter, templates, PDF) | 9 | Complete; pages print as previewed. No Indic or CJK printing. |
| Security | 8.5 | Server-verified payments, cookie sessions with CSRF, role matrix. No external audit; isolation is application-level. |
| Testing | 8.5 | 317 + 60 automated tests, 73 + 75 + 21 end-to-end steps, axe on every page. No real-user testing. |
| Design and usability | 8.5 | Professional navy & gold and slate & teal themes, phone-ready. Some screens only re-coloured. |
| Accessibility | 8 | 0 automated violations; keyboard checks pass. No screen-reader testing. |
| Deployment and operations | 8 | Docker, backups with a proven restore, monitoring and alerts. No Windows, CI or load test. |
| Subscriptions as a business | 6 | Register, pay and activate work. No renewal, expiry, limits, invoices or real prices; no real test payment yet. |

**What would raise it to about 9:** one real Razorpay test-mode payment and real prices; subscription expiry, renewal reminders and plan-limit enforcement; connecting your conference database and email; committing Phase 3.

I built most of this, so this is a self-assessment; a review by someone who has not seen the code would be more objective.

## 10. How to use this update

1. Unpack the zip. It contains the full git history; Phase 3 is in the working copy, uncommitted. Your stored files under `var/` are unchanged. Dependency and build folders are left out.
2. Install dependencies (versions changed; the frontend gained two self-hosted font packages):
   - `pip install -r backend/requirements.txt` (Python 3.12);
   - `npm ci` in `frontend/`; for the end-to-end suites, `npm ci` in `e2e/`.
3. Run the tests: `scripts/test-all.sh` (add `--e2e` if Docker is available).
4. Configure Razorpay, SMTP and the support email in `.env.production` (`.env.production.example` lists them; `docs/SUBSCRIPTIONS.md` explains each).
5. Deploy with `docs/DEPLOYMENT.md`. Migration 0015 applies automatically and only adds tables and columns.

<details><summary>Phase 2 summary (for reference)</summary>

Phase 2 (`7d90650..4f07422`, rated 8.5 / 10 for production readiness) added:
- **Staff management** with email or copyable one-time invitation links, role changes and removal (signs the person out everywhere);
- **Permissions** enforced on the server for viewer, editor and owner across all university routes;
- **Background PDF jobs** with progress, cancel, retry, one job per book and crash recovery, on PostgreSQL only;
- **Conference database sync**: read-only, with Preview sync and Sync now, never deleting;
- **Cookie sessions** with CSRF protection; **monitoring** (JSON logs, request ids, readiness, alerts);
- a one-command **test pipeline** and GitHub Actions workflow; **deployment docs**; accessibility fixes.

It also fixed a real backup bug: file archives could not be written to a root-owned backup folder, so only the database was being backed up. Backup, destroy and restore was then proven identical. Details: `git show 4f07422:FINAL_PROJECT_REPORT.md`.
</details>

<details><summary>Phase 1 summary (for reference)</summary>

Phase 1 fixed 23 problems, among them PostgreSQL migrations failing at 0002, invented front-matter content printed in books, damaged posters printed silently, missing fonts, 157 dependency advisories, an `npm ci` failure, tests writing into the uploads folder, unsafe deletes, a race on first open, missing security headers and a missing production deployment. It also made poster generation 3–4× faster. Details: `git log e5faeff..7d90650` and `git show 7d90650:FINAL_PROJECT_REPORT.md`.

Two corrections to earlier reports:
- **Step 1 audit, CBM-013:** the duplicate-upload test used non-identical files, so it proved nothing. The finding itself was right.
- **Phase 1 report:** it called `deploy/backup.sh` ready; its file backup did not work with a root-owned backup folder. Fixed and verified in Phase 2.
</details>

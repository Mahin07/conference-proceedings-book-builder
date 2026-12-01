# ConferenceBookManager: Final Project Report

Date: 2026-12-01. Work started from `ConferenceBookManager_0_1_updated_1.zip`; your original files were never modified. Every change is in this project's git history with an explanation: `git log e5faeff..HEAD` (commit `e5faeff` is your project exactly as received). Phase 1 ends at `7d90650`; Phase 2 is `7d90650..HEAD`.

**Readiness: 8.5 / 10** (was 7 / 10 after Phase 1).

The application is ready for production use on one server. Everything Phase 2 asked for is built and was tested on a real production-mode deployment. The score is not higher for three reasons:
- the conference sync has not been connected to your real database (I still need its details);
- nothing was run on Windows or Docker Desktop;
- there has been no real screen-reader test and no load test.

Section 9 explains the score.

---

## 1. Phase 2: what was built

| Area | What now exists |
|---|---|
| **Staff management** | Owners invite editors, viewers or other owners from a new **Staff** page. An invitation is emailed when SMTP is configured, and the owner can always copy a one-time link (shown once, valid 7 days, stored only as a hash). On the same page owners see pending invitations, revoke them, change roles and remove people. Removing someone signs them out on every device at once; their account and work stay. A university always keeps at least one owner. The new person accepts on an `/invitation` page. |
| **Permissions** | Your approved matrix, enforced on the server (`backend/app/permissions.py`). **Viewer:** read and download. **Editor:** also upload, review, edit, reorder and generate. **Owner:** also delete papers, posters and PDFs, manage staff, and see the audit log. The UI shows only the controls each role can use. All 71 university routes were checked against the matrix. |
| **Background PDF jobs** | "Create PDF" queues a job instead of holding the request open. You get a live progress bar, Cancel, Retry after failure, and one active job per book (also enforced by the database). Jobs survive page reloads and are picked up by any API process. A job interrupted by a crash is re-queued once, then marked failed. Built on the existing PostgreSQL database: no Redis or other new infrastructure. The old immediate endpoint still works. |
| **Conference database sync** | A read-only adapter. You configure a connection and one SELECT that maps your columns, so no table or column names are invented. A platform admin clicks **Preview sync**, then **Sync now**; the sync runs only if the source still matches the preview. Conferences are never deleted, only deactivated. Manually created conferences are never touched, and manual creation still works. A sync is refused if the source returns nothing. See `docs/CONFERENCE_SOURCE.md`. |
| **Security** | Browser sessions moved from `sessionStorage` into httpOnly, SameSite=Strict cookies (Secure in production), with double-submit CSRF protection on every change. Admin and university sessions stay separate. Bearer tokens still work for API clients. New rate limit on invitation-token guessing. |
| **Monitoring** | JSON logs, with a request ID on every line and in every response. Logs never contain passwords, tokens, cookies, request bodies, query strings or client IPs, and email addresses are masked. Unhandled errors return a generic message with the request ID and are tracked. `/health/ready` checks the database, migrations, storage and job worker. Platform admins get a detailed monitoring endpoint. Optional webhook alerts cover server errors, failed jobs and failed syncs, and `deploy/monitor.sh` provides cron-based outage alerts. |
| **Test pipeline** | `scripts/test-all.sh` runs everything in one command; `--e2e` adds the end-to-end suites on a throwaway Docker stack. A GitHub Actions workflow runs the same stages. The API and browser end-to-end suites are now part of the project (`e2e/`). |
| **Deployment docs** | `docs/DEPLOYMENT.md` covers configuration, first start, HTTPS, Windows/Docker Desktop, backups and restore, upgrades, monitoring and troubleshooting. |
| **Accessibility** | Modal dialogs now take focus, keep Tab inside and return focus when closed. Accessible names match visible text, contrast is fixed, and the PDF preview canvas is labelled as an image. Keyboard checks and axe scans are part of the browser suite. |

Compatibility:
- Nothing was removed.
- 17 endpoints were added; all 66 existing ones are kept (83 in total).
- 3 tables were added (18 in total), through migrations 0012–0014, which only add.
- 2 pages were added (27 in total).
- The only behaviour change is the approved one: editors gained write access.

## 2. Bugs found and fixed in Phase 2

| Bug | Found by | Fix |
|---|---|---|
| **Backups of uploaded files failed.** `deploy/backup.sh` (Phase 1) couldn't write the file archive into a root-owned backup folder, because the container runs as an unprivileged user. Only the database was backed up. | Backup/restore test on a real stack | The archive is streamed out to the host and checked with `gzip -t`. Restore streams it back. |
| Upload and other dialogs didn't move keyboard focus into the dialog | Browser keyboard test | Shared focus handling for all modal dialogs |
| Page thumbnails and cover links had accessible names that didn't match their visible text; thumbnail and ruler text was slightly below the 4.5:1 contrast ratio | axe scan in the browser suite | Fixed in markup and colours (now 5.7:1 and 6.5:1). The thumbnails and rulers were the Phase 1 report's "remaining findings". |
| The staff table widened the page on phones | Browser test at 375 px | Fixed (and made the shared table container safe) |
| Sync errors (read-only violation, timeout) were reported as "could not connect" | Live PostgreSQL test | Clear messages for each case |
| Dates delivered as text ("2026-05-01") were rejected as a year | Sync test | Accepted |

## 3. Tests run

| Suite | Result |
|---|---|
| Backend (pytest, SQLite) | **301 passed** (Phase 1 ended at 258). 43 new tests cover staff, jobs, sync, cookies/CSRF, monitoring and the role matrix. |
| PostgreSQL migration test (0001→0014, models match schema) | **14 passed** |
| Frontend (Vitest) | **57 passed**; TypeScript check and production build pass |
| Dependency audits | `pip-audit`: **0** known vulnerabilities; `npm audit` (production): **0** |
| `scripts/test-all.sh` (all of the above in one command) | **All stages pass** |
| API end-to-end on the production Docker stack | **73 / 73**: roles, staff, cookies/CSRF, jobs (start, duplicate, progress, cancel), both books, uploads, tenancy, monitoring, logout |
| Browser end-to-end on the production Docker stack | **75 / 75**, 0 console errors (the 2 deliberate 4xx responses the tests provoke are logged separately). Admin, registration, both book workflows, staff invitations and acceptance, editor and viewer views, removal, keyboard use, axe scans of 11 screens, phone widths |
| Live job tests (2 API processes, 1 PostgreSQL database) | 8 / 9 as expected. The ninth check was my wrong assumption: the jobs correctly ran one after another. The run covered the multi-process queue, cancel, and crash recovery after killing a process mid-book. |
| Conference sync on PostgreSQL (stand-in source) | **6 / 6**. A data-deleting `WITH … DELETE` query was blocked by the read-only transaction and the source was unchanged; the timeout was enforced. |
| Backup → destroy → restore | **Identical**: same row counts and the same SHA-256 over all 26 stored files; sign-in and PDF download work after the restore |
| Monitoring script | Detects not-ready and down states, alerts once, then throttles; detects recovery |

The final end-to-end numbers come from a fresh stack built from the final code.

The first end-to-end runs failed for three reasons:
- Docker could not build in this sandbox, which needed a sandbox-only proxy setting that is not part of the project.
- My own test mistakes: an empty-file helper, and an exact-text match.
- The real accessibility bugs listed in section 2.

## 4. Performance (measured)

| Measurement | Result |
|---|---|
| Research book, 150 papers (1,814 pages), background job | 11.1 s, with progress updates throughout |
| Poster book, 200 posters (from Phase 1) | 11.6 s, 1.10 GB peak (was 42 s, 1.71 GB) |
| Conference sync, 500 source rows | Preview 0.03 s, sync 0.18 s |
| Small research book via the API end-to-end test (queue → done) | 0.6 s, including polling |

## 5. Security summary

**In place:**
- bcrypt passwords;
- short-lived sessions in httpOnly cookies, with CSRF checks;
- sign-out, sign-out everywhere, and immediate revocation when someone is removed;
- login, password-reset and invitation rate limits;
- tenant isolation (404 for other tenants);
- a server-side role matrix;
- upload validation;
- CSP and security headers;
- API docs off in production;
- secrets only in `.env.production`;
- read-only access to the conference source (credentials never returned or logged);
- logs free of sensitive data;
- 0 known dependency vulnerabilities.

**Not in place:**
- no external security audit or penetration test;
- the CSP allows inline scripts (Next.js);
- tenant isolation is enforced by the application, not by database row-level security.

## 6. What still needs you

1. **Connect your conference database.**
   - The sync is built, but I don't have the connection details.
   - Put a read-only login in `.env.production` as `CONFERENCE_SOURCE_URL`, and tell me the table and column names so I can write the query. `docs/CONFERENCE_SOURCE.md` lists exactly what is needed.
   - Then run **Preview sync** first.
2. **SMTP.** Invitation and password-reset emails need an SMTP account. Without one, owners copy invitation links by hand, which is tested and works. Sending real email was not tested.
3. **Optional:** an alert webhook URL, and a cron entry for `deploy/monitor.sh`.

## 7. Known limitations

- Devanagari (Hindi/Marathi) and Chinese/Japanese text can't be printed yet; generation warns instead of printing empty boxes.
- Rate limits are kept per API process, and the production setup runs one. Jobs already work across processes; scaling the API out would need shared rate limits.
- Error tracking is in-process: the last errors are kept in memory and shown to platform admins. There is no external service such as Sentry.
- The text of a PDF page drawn in the preview canvas can't be read by screen readers; the canvas is labelled and the original file can be downloaded.
- Lists aren't paginated. A person can belong to one university only.
- Books created before Phase 1 may still contain the old sample front matter; generation warns about it.

## 8. What I could not test

- **Windows and Docker Desktop.** Everything ran on Linux. The deployment guide's Windows steps are standard but unverified.
- **GitHub Actions.** The workflow file was checked for valid syntax and runs the same commands that passed here, but it has never run on GitHub.
- **Real screen-reader testing.** Only automated axe rules and scripted keyboard checks were done, not testing with NVDA, JAWS or VoiceOver users.
- **Load.** The concurrency tests were small: 30 simultaneous first opens, 12 parallel job starts, and 2 API processes. There was no test with many users.
- **Your real conference database, a real domain certificate, and real email delivery.**

## 9. Readiness score: 8.5 / 10

**Why higher than 7:**
- staff management, background jobs, cookie security, monitoring, deployment docs and a one-command pipeline are done;
- they are covered by automated tests and by end-to-end runs on a production-mode stack;
- backup and restore was proven, which found and fixed a real backup bug.

**Why not 10:**
1. The sync has not been connected to your real database (blocked on its details).
2. No Windows or Docker Desktop run, and no CI run on GitHub.
3. No assistive-technology testing with real users.
4. No load test.
5. Error tracking is in-process only.

Items 1 and 2 would bring it to about 9; the others need real users and infrastructure.

## 10. How to use this update

1. Unpack the zip. It contains the full git history, and your stored files under `var/` are unchanged. Dependency and build folders are left out.
2. Install dependencies, because the versions changed:
   - `pip install -r backend/requirements.txt` (Python 3.12);
   - `npm ci` in `frontend/`;
   - for the end-to-end suites, `npm ci` in `e2e/`.
3. Run the tests with `scripts/test-all.sh` (add `--e2e` if Docker is available).
4. Deploy by following `docs/DEPLOYMENT.md`. Migrations 0012–0014 apply automatically and only add tables.
5. On first sign-in after the update, everyone signs in again (sessions moved to cookies).

<details><summary>Phase 1 summary (for reference)</summary>

Phase 1 fixed 23 problems, among them:
- PostgreSQL migrations failing at 0002;
- invented front-matter content printed in books;
- damaged posters printed silently;
- missing fonts;
- 157 dependency advisories;
- an `npm ci` failure;
- tests writing into the uploads folder;
- unsafe deletes;
- a race on first open;
- missing security headers;
- missing production deployment.

It also made poster generation 3–4× faster. Details are in the git history (`git log e5faeff..7d90650`) and the previous version of this file (`git show 7d90650:FINAL_PROJECT_REPORT.md`).

Two corrections to earlier reports:
- **Step 1 audit, CBM-013:** the duplicate-upload test used non-identical files, so it proved nothing. The finding itself was right.
- **Phase 1 report:** it called `deploy/backup.sh` ready. Its file backup did not work when the backup folder was root-owned, which is the normal case on a server. That is fixed and verified in Phase 2.
</details>

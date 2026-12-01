# ConferenceBookManager: Final Project Report

Date: 2026-12-01. Work started from `ConferenceBookManager_0_1_updated_1.zip`; your original files were never modified. All changes are in this project's git history, each with an explanation: run `git log e5faeff..HEAD`. Commit `e5faeff` is a snapshot of your project exactly as received.

**Short answer:** the application now builds, passes every automated test, runs as a real production deployment (HTTPS, private database, automatic migrations) and survived a full click-through of both book workflows in a real browser. It is **ready for a supervised pilot on one server**. It is **not yet a complete product** for two reasons:
- Importing conferences from your institution's PostgreSQL database still has to be built, because I don't have that database's design or a read-only login.
- Inviting extra staff (editor and viewer roles) has no screen yet.

---

## 1. What I fixed

| # | Problem (audit ID) | What was wrong | Fix |
|---|---|---|---|
| 1 | Database setup failed on PostgreSQL (CBM-002) | `alembic upgrade head` crashed at migration 0002 (revision ID too long for Alembic's version column), so `docker compose up` failed on a fresh database | `alembic/env.py` widens the column before migrating. No migration or revision ID changed. Tested on PostgreSQL 16: fresh database, a database stuck at 0001 with data, one already at 0002, a re-run, and a full downgrade/upgrade |
| 2 | Models disagreed with the database (CBM-010) | Index and constraint shapes differed, and deleting a user would have deleted book templates (cascade) | Models aligned to the real schema; `alembic check` now reports no differences. The cascade was removed in the model, matching the database |
| 3 | Invented content in real books (CBM-003) | Every new book was pre-filled with a fictional Pune institute, named committee members and a sample preface, which were printed in the PDF | New books start only from the conference's own data; unknown fields start empty. Generation warns if an older book still contains the sample text |
| 4 | Damaged posters printed silently (CBM-004) | A poster with a valid header but damaged image data was accepted and printed as "Poster image unavailable" with no warning | Every poster is fully checked on upload and damaged ones are rejected with a reason; generation also returns warnings, now shown on the Generate screen |
| 5 | Non-English text became "?" (CBM-006) | PDF fonts were only found on some Linux machines; the Docker image and Windows had none | DejaVu fonts (free licence) are bundled, so accented, Greek and Cyrillic text prints everywhere. Characters the font can't draw now produce a warning |
| 6 | Slow, memory-heavy poster books (CBM-005) | Each poster image was decoded twice just to compute a cache key | Fixed (3–4× faster, see section 6). Only one book is built at a time per server process; extra requests get a clear "try again in a minute" |
| 7 | Vulnerable dependencies | `pip-audit` reported 157 unique advisories in FastAPI/Starlette, PyJWT, python-multipart, pypdf, Pillow and pytest | All upgraded; `pip-audit` and `npm audit` now report 0 |
| 8 | `npm ci` failed (CBM-009) | `package-lock.json` was out of sync with `package.json` | Lock file repaired (no version changes); `npm ci` works |
| 9 | Tests polluted your uploads folder | Tests without their own storage wrote into `var/papers` (very likely the source of the 18 unreadable 40-byte PNGs and test DOCX files found in the audit; I left those files untouched) | Every test now uses a private temporary folder; your stored files were byte-for-byte unchanged after every run |
| 10 | Stale or failing tests (CBM-011) | 3 tests failed because they hadn't been updated after earlier fixes | Updated, and new tests added (section 4) |
| 11 | Duplicate papers (CBM-013) | Uploading the same file twice gave no warning | Still allowed, but flagged (`duplicate_of` in the API, plus a notice in the workspace) |
| 12 | Unsafe deletes (CBM-015) | Poster files were deleted before the database save; errors were swallowed; removed committee images left files behind | Files are deleted only after a successful save; failures are logged; replacing a committee image is safe |
| 13 | Race on first open (CBM-016) | Two people opening a new book at the same moment could cause a server error | Book and settings records are created safely. Tested with 30 simultaneous requests on PostgreSQL: all succeeded, one record each |
| 14 | Rate limit behind a proxy (CBM-018) | Registration limits would treat every visitor as one person behind a reverse proxy | Uses the same proxy-aware address as sign-in |
| 15 | Missing security headers (CBM-019) | No Content-Security-Policy or other protective headers | Added to the web app (CSP limited to this site and the API) and to every API response |
| 16 | Dead tabs and stale text (CBM-017/037) | 5 research preview tabs did nothing; the Generate page described an outdated process | Structure and Generate now link to their screens; the other 3 are visibly marked unavailable; text corrected |
| 17 | "Mark as finalized" didn't work | The button only showed "not available in the current backend" | Implemented end to end (new owner endpoint; status, filters and counts updated); editing a finalized paper reopens it |
| 18 | Slug validation ignored by browsers | Chrome rejected the admin form's slug check and skipped it (found by browser testing) | Pattern corrected |
| 19 | PDF viewer blocked (regression I caused) | My new CSP blocked the original-PDF frame on the paper review screen (caught by browser testing) | Frames from the app's own PDF previews allowed |
| 20 | Phone layout | The front-matter toolbar pushed Save off-screen at 390px; the e-mail address overlapped the product name | Toolbar wraps; e-mail hidden at phone width |
| 21 | Accessibility | The paper title and abstract boxes had no accessible names; the front matter section list used invalid ARIA tab roles; some text was too faint | Labelled; ARIA corrected; contrast raised to WCAG AA without changing the design |
| 22 | No production deployment (CBM-007) | Only development containers (auto-reload, dev server, database exposed) | Production images, `docker-compose.prod.yml` with HTTPS proxy (Caddy), private database, migration step, persistent volumes, backup script |
| 23 | Outdated README (CBM-012) | Contradicted the code in several places | Rewritten where wrong; documents deployment, backups, settings and tests |

## 2. Features preserved

All 25 pages, 65 original API endpoints, 15 database tables and 11 migrations are kept. One API endpoint was added (paper finalize) and one optional field (`duplicate_of`); nothing was removed or renamed.

The following were re-tested in a real browser after the changes:
- Sign-in and sign-out, and keyboard-only sign-in.
- Tenant isolation.
- Platform admin: universities, conferences, registrations.
- Public registration and approval.
- Forgot-password.
- Paper upload (PDF and Word), duplicate notice, delete, search, reorder, review, finalize.
- Front matter, formatting template, cover and logo upload.
- Preview, server PDF generation, download and history.
- Poster import (images + CSV + validation), thumbnails, filters, edit, reorder.
- Structure, preflight, poster preview, poster PDF generation, download and delete.

The browser "print to PDF" option on the poster Generate page is still there. Your development setup (`docker-compose.yml`) is unchanged.

## 3. What I improved (beyond bug fixes)

- **Performance:** poster book generation is 3–4× faster with lower peak memory (section 6).
- **Safety under load:** a per-process limit on simultaneous book generation.
- **Testing:** an opt-in PostgreSQL migration test (guarded to local, empty, test-named databases), plus a test that fails if the preview's page-count rules drift from the PDF's.
- **Production readiness:** non-root containers, health checks, `.dockerignore` files, `.env.production.example`, and `deploy/backup.sh` with restore instructions.
- **PDF robustness:** compatible with the next pypdf major version; rotated, Letter-size and landscape source pages are fitted to A4 correctly.

## 4. Tests I actually executed

| Test | Where |
|---|---|
| Backend pytest suite | Python 3.12 (same as the Docker image), SQLite plus the PostgreSQL migration test |
| Frontend Vitest suite, TypeScript check, `next build`, `npm ci` | Node 22 |
| `pip-audit`, `npm audit` | Dependency vulnerability scans |
| Migration scenarios on PostgreSQL 16 | Fresh, stuck-at-0001-with-data, stamped-at-0002, re-run, downgrade/upgrade round trip, `alembic check` |
| Production Docker stack | Built both images, started db + migrate + api + web + Caddy; checked health, HTTPS routing, headers, disabled API docs, private database, non-root user |
| Browser end-to-end on the production stack | Playwright/Chromium: 53 steps covering admin, registration, both book workflows, uploads and downloads, phone widths, keyboard sign-in and sign-out (listed in section 2) |
| API end-to-end on the production stack | 72 checks: authentication, lockout, tenant isolation, roles, upload validation, extraction, review, finalize, ordering, templates, preview, generation and download for both books, retention, logout revocation, security headers |
| Concurrency | 30 simultaneous first-loads of a new book on PostgreSQL |
| Performance | Poster renderer timed and profiled before and after, with 40 and 200 realistic A4 posters |
| Accessibility | axe-core (WCAG 2.1 A/AA rules) on 15 main screens, before and after the fixes |

## 5. Results

| Suite | Before | After |
|---|---|---|
| Backend tests | 245 passed, 2 failed (247) | **258 passed, 0 failed** |
| Frontend unit tests | 47 passed, 1 failed (48) | **49 passed, 0 failed** |
| TypeScript check / production build | pass / pass | **pass / pass** |
| `npm ci` | **failed** | pass |
| Known dependency vulnerabilities | 157 unique (Python), 0 (npm) | **0 / 0** |
| Migrations on PostgreSQL | **failed at 0002** | all 11 pass; schema matches models |
| Browser end-to-end (production stack) | not possible before (stack couldn't start) | **53 / 53 passed** on the final build (only console error: the deliberate 409 from the duplicate-slug test) |
| API end-to-end (production stack) | — | **72 / 72** (one check first failed because of a mistake in my test data; re-verified with byte-identical files) |

The browser suite took five runs to reach 53/53. The failures in earlier runs were:
- mistakes in my test script, which I fixed;
- 3 real app bugs, which are now fixed (items 18–20 in section 1);
- 1 accessibility gap, now fixed (item 21).

The accessibility scan (axe-core, WCAG 2.1 A/AA) covered 15 screens:
- **Before:** violations on 6 screens, including 2 critical (unlabelled fields, invalid tab roles).
- **After:** no violations on 10 screens and no critical ones anywhere (details in section 7).

## 6. Performance (measured)

| Measurement | Before | After |
|---|---|---|
| Poster book, 40 posters (A4 300-dpi JPEGs, 263 MB PDF) | 9.5 s, 1.56 GB peak | **3.0 s, 1.10 GB** |
| Poster book, 200 posters | 42 s, 1.71 GB peak | **11.6 s, 1.10 GB** |
| Concurrent "open new book" (30 requests) | possible server error | all succeed, no duplicates |

Output quality is unchanged: JPEG posters are still embedded byte-for-byte.

Memory is still about 4× the size of a book's images, because the PDF library holds the whole book while writing it. Allow enough RAM on the server (README, "Generating the book PDF").

The research-paper renderer was not changed. An earlier measurement was 300 papers × 12 pages in 22 s using 0.54 GB.

## 7. Remaining issues

**Blocked: needs something from you**

1. **External conference import (CBM-001).** Loading conferences from your institution's PostgreSQL database is still not built. The adapter interface exists, but I need the source database's design and a read-only test login. Until then a Platform Admin creates conferences by hand (tested and working).
2. **Staff roles (CBM-008).** `editor` and `viewer` roles exist, but nothing can assign them yet, and editors currently have read-only rights. You need to decide what an editor may do before I build invitations.
3. **Email.** Password-reset emails need an SMTP server. Sending was not tested here; the screens and the neutral message were.

**Known limitations, documented**

4. Devanagari (Hindi/Marathi) and Chinese/Japanese text can't be printed yet. It needs an extra font plus text-shaping support the PDF library lacks. Generation now warns instead of printing empty boxes.
5. Rate limits and the one-book-at-a-time limit are kept per server process. The production image runs one process; scaling out needs a shared store (Redis).
6. Book generation runs inside the web request: about 12 s for 200 posters, and a few minutes for very large books. A background job with a progress bar would be the next step for very large conferences.
7. Only the newest 10 generated PDFs per book are kept (configurable with `GENERATED_KEEP_COUNT`).
8. Books created **before** this update keep any sample front matter they were given. Generation warns about it; an owner must correct it under Front matter. I did not change existing data.
9. The Content-Security-Policy allows inline scripts, which Next.js needs without extra nonce plumbing.
10. Low priority:
    - a PDF upload is only checked for a PDF header (damaged files fail extraction and are flagged at generation);
    - list endpoints aren't paginated;
    - tokens are kept in `sessionStorage`.
11. Accessibility: the remaining axe findings are all inside miniature pictures of pages (paper and page thumbnails, cover miniatures, the ruler numbers on the template preview). WCAG exempts text that is part of a picture, and these elements are hidden from screen readers, but the scanner still lists them. One real low-contrast label (review progress steps) was fixed after the final scan by colour calculation (4.73:1) and was not re-scanned. No screen-reader testing with a person was done.

**Correction to my Step 1 audit**

For CBM-013 (duplicate uploads), the audit's test uploaded two PDFs that I had generated separately. Those files were not byte-identical, so that check proved nothing. The finding itself was still right: the original code had no duplicate check at all. The new behaviour was verified with truly identical files.

**What I could not test here**

- Your Windows machine and Docker Desktop. I tested on Linux with Docker; the same images should run on Docker Desktop.
- Your real database and real files.
- A real domain and certificate: Caddy used its internal certificate on `localhost`.
- Load from many simultaneous users.

## 8. Does the production build work?

**Yes.**
- `npm run build` succeeds.
- Both production Docker images build.
- `docker compose -f docker-compose.prod.yml up` brings everything up healthy on an empty database, and every workflow above was tested against that stack.

## 9. Is it genuinely ready for deployment?

**For a supervised pilot on one server: yes.** Before you start:
- fill in `.env.production` (domain, database password, JWT secret, SMTP);
- point DNS at the server;
- schedule `deploy/backup.sh` and keep the backups somewhere else.

**For full production as originally specified: not yet.** Item 1 (importing conferences from your institution's database) is a core requirement and is blocked on access. Item 2 (staff roles) needs a product decision. Everything else that could be fixed safely has been fixed and tested.

### How to use this update

1. Use the project from the delivered zip. It contains the full git history (`git log e5faeff..HEAD` lists every change), and your stored files under `var/` and `backend/var/` are unchanged. To keep it small, it leaves out dependency and build folders (`node_modules`, `.venv-new`, `.next`, `__pycache__`), which are recreated in step 2. Your originals on your computer are untouched.
2. Reinstall dependencies, because the security upgrades changed versions:
   - Backend: `pip install -r backend/requirements.txt` in a new Python 3.12 environment. Your old `.venv-new` has the vulnerable versions.
   - Frontend: `npm ci` in `frontend/`.
3. Development works as before: `docker compose up --build`.
4. Production: see "Production deployment" in README.md.

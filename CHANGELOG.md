# Changelog

Notable changes to ConferenceBookManager, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Dates are commit dates; the project has no
numbered releases yet.

## 2026-12-18

### Added
- Recruiter-facing README, project structure guide, contributing guide, MIT license and this
  changelog; real screenshots of the running app in `docs/screenshots/`.

### Changed
- The detailed engineering README moved to `docs/TECHNICAL_REFERENCE.md`.

### Fixed
- PDFs saved with "restricted editing" (AES-encrypted, no password to open) stopped the whole
  Research Paper Book from generating, and their text was not read. The `cryptography` package that
  pypdf needs for AES is now a dependency, and text extraction opens such PDFs. PDFs that need a
  password to open are still refused.

### Removed
- The unused `cn` npm package, the early design mockup and the internal progress report from the
  repository; the TypeScript build cache is no longer tracked.

## 2026-12-10

### Added
- Profile menu in the header with Settings: account details, password change, sign out on this
  device or on all devices (university workspace and admin console).
- Cover picture that can be dragged and zoomed; previews and the PDF place it identically.
- Sign-in errors shown under the email or password box.
- shadcn/ui components across the site, "Are you sure?" confirmation before saving, an "Invite
  people" dialog, and list/grid views.

### Fixed
- "Can't reach the server" errors when the site was opened from 127.0.0.1, another port or a phone
  on the same network (CORS and cookie settings for local installs).

## 2026-12-04

### Added
- Add a whole folder of research papers at once, in natural file-name order, with a report of
  anything left out.

## 2026-12-03

### Changed
- "Poster session" redesign of the public site and the university workspace.

### Fixed
- Book PDF pages stay inside the page; committee pages are formatted; faster local site.

## 2026-12-02

### Added
- Public website with annual plans, paid registration through Razorpay and automatic activation.
- Development-only payment simulator, labelled TEST / MOCK PAYMENT everywhere.
- Production-ready SMTP email with verified TLS and a test command.

## 2026-12-01

### Added
- Background book generation jobs with progress, cancel, retry and crash recovery.
- Staff management: owner / editor / viewer roles, invitations, role changes and removal.
- Read-only conference import from an institution database, with preview and sync.
- Browser sessions in httpOnly cookies with double-submit CSRF protection.
- Monitoring: JSON logs with request IDs, readiness checks, error tracking and alerts.
- Production deployment with Docker Compose, Caddy (HTTPS) and backups.
- One-command test pipeline, API and browser end-to-end tests, and GitHub Actions CI.
- "Mark as finalized" for research papers.

### Fixed
- Alembic upgrades on PostgreSQL; models aligned with migrations.
- Vulnerable Python dependencies upgraded.
- New books no longer start with invented front matter.
- Book PDFs reject damaged posters, report problems and generate several times faster.
- Duplicate uploads, safe deletes and race-safe book creation.
- Security headers (CSP and others) on the web app and the API.
- Accessibility issues found by an axe-core WCAG 2.1 AA scan.

## 2026-10-14

### Added
- Platform admin foundation and management APIs for universities and conferences.

## 2026-10-13

- Baseline of the project.

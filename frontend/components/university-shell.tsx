"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ApiError, apiRequest, MeResponse, revokeSession, UNIVERSITY_SESSION_KEY } from "../lib/admin-api";
import { canManageStaff, isUniversityRole, roleLabel } from "../lib/roles";
import { forgetUniversityConferences } from "../lib/use-university-conference";
import { UniversityIdentityProvider } from "../lib/university-identity";
import { Breadcrumbs } from "./breadcrumbs";

const links = [
  {
    href: "/university",
    label: "Conferences",
    match: (path: string) => path === "/university" || path.startsWith("/university/conferences"),
  },
];
const staffLink = { href: "/university/staff", label: "Staff", match: (path: string) => path === "/university/staff" };

export default function UniversityShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isResearchPaperPreview = pathname.endsWith("/books/research-paper/preview");
  const [user, setUser] = useState<MeResponse | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  const expireSession = useCallback(() => {
    window.sessionStorage.removeItem(UNIVERSITY_SESSION_KEY);
    forgetUniversityConferences();
    setUser(null);
    router.replace("/university/login?reason=session");
  }, [router]);

  useEffect(() => {
    let active = true;
    const token = window.sessionStorage.getItem(UNIVERSITY_SESSION_KEY);
    if (!token) {
      router.replace("/university/login");
      return () => {
        active = false;
      };
    }

    const onExpired = () => expireSession();
    window.addEventListener("cbm:session-expired", onExpired);
    setReady(false);
    setError("");
    apiRequest<MeResponse>("/auth/me", {}, token)
      .then((identity) => {
        if (!active) return;
        if (
          identity.is_platform_admin ||
          !identity.university_id ||
          !isUniversityRole(identity.role)
        ) {
          window.sessionStorage.removeItem(UNIVERSITY_SESSION_KEY);
          router.replace("/university/login?reason=forbidden");
          return;
        }
        setUser(identity);
        setReady(true);
      })
      .catch((requestError: unknown) => {
        if (!active) return;
        if (requestError instanceof ApiError && requestError.status === 403) {
          window.sessionStorage.removeItem(UNIVERSITY_SESSION_KEY);
          router.replace("/university/login?reason=forbidden");
          return;
        }
        setError(
          requestError instanceof Error
            ? requestError.message
            : "University access could not be verified.",
        );
      });

    return () => {
      active = false;
      window.removeEventListener("cbm:session-expired", onExpired);
    };
  }, [attempt, expireSession, router]);

  async function signOut(everywhere = false) {
    const token = window.sessionStorage.getItem(UNIVERSITY_SESSION_KEY);
    if (token) await revokeSession(token, everywhere);
    window.sessionStorage.removeItem(UNIVERSITY_SESSION_KEY);
    forgetUniversityConferences();
    setUser(null);
    router.replace("/university/login");
  }

  if (!ready || !user) {
    return (
      <main className="center-state" aria-live="polite">
        <span className="eyebrow">ConferenceBookManager</span>
        {error ? (
          <>
            <p role="alert">{error}</p>
            <button className="button" onClick={() => setAttempt((value) => value + 1)} type="button">
              Try again
            </button>
          </>
        ) : (
          <p>Verifying university access…</p>
        )}
      </main>
    );
  }

  const navLinks = canManageStaff(user.role) ? [...links, staffLink] : links;
  // Book pages carry their own trail in the book bar; other conference pages get a short breadcrumb.
  const showCrumbs = pathname.startsWith("/university/conferences/") && !/\/books\/[^/]+/.test(pathname);
  const organization = user.university_name || "Your organization";
  const initials = organization
    .split(/\s+/)
    .filter((word) => /^[A-Za-z]/.test(word))
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join("");

  return (
    <div className={`uni-frame${isResearchPaperPreview ? " uni-frame-preview" : ""}`}>
      <a className="skip-link" href="#workspace-main">
        Skip to content
      </a>
      <header className="uni-topbar">
        <div className="uni-topbar-inner">
          <Link className="uni-brand" href="/university">
            <span aria-hidden="true" className="uni-brand-mark">
              <span />
              <span />
              <span />
            </span>
            <span className="uni-brand-name">ConferenceBookManager</span>
          </Link>
          <nav aria-label="University workspace" className="uni-nav">
            {navLinks.map((link) => (
              <Link
                aria-current={link.match(pathname) ? "page" : undefined}
                className="uni-nav-link"
                href={link.href}
                key={link.href}
              >
                {link.label}
              </Link>
            ))}
          </nav>
          <div className="uni-account">
            <span className="uni-org" title={organization}>
              <span aria-hidden="true" className="uni-org-badge">
                {initials || "U"}
              </span>
              <span className="uni-org-text">
                <strong>{organization}</strong>
                <small>{user.organization_code || user.email}</small>
              </span>
            </span>
            <span className="university-role-badge">{roleLabel(user.role)}</span>
            <details className="uni-menu">
              <summary aria-label="Account options">
                <svg aria-hidden="true" fill="none" height="18" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24" width="18">
                  <circle cx="12" cy="8" r="4" />
                  <path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" />
                </svg>
              </summary>
              <div className="uni-menu-panel">
                <p>
                  Signed in as <strong>{user.email}</strong>
                </p>
                <button className="uni-menu-action" onClick={() => void signOut(true)} type="button">
                  Sign out on all devices
                </button>
              </div>
            </details>
            <button className="uni-signout" onClick={() => void signOut()} type="button">
              Sign out
            </button>
          </div>
        </div>
      </header>
      {user.role === "viewer" && (
        <div className="university-readonly-banner" role="status">
          Viewer access: you can view conference books and download PDFs, but owners and editors make changes.
        </div>
      )}
      <main className="university-page-content uni-main" id="workspace-main">
        {showCrumbs && (
          <div className="uni-crumbs">
            <Breadcrumbs />
          </div>
        )}
        <UniversityIdentityProvider user={user}>{children}</UniversityIdentityProvider>
      </main>
    </div>
  );
}

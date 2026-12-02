"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ApiError, apiRequest, MeResponse, revokeSession, UNIVERSITY_SESSION_KEY } from "../lib/admin-api";
import { canManageStaff, isUniversityRole, roleLabel } from "../lib/roles";
import { UniversityIdentityProvider } from "../lib/university-identity";
import { Breadcrumbs } from "./breadcrumbs";
import { JumpMenu } from "./jump-menu";

const links = [
  {
    href: "/university",
    label: "Conferences",
    icon: "❖",
    match: (path: string) => path === "/university" || (path.startsWith("/university/conferences/") && path !== "/university/conferences"),
  },
  { href: "/university/conferences", label: "Records", icon: "☰", match: (path: string) => path === "/university/conferences" },
];
const staffLink = { href: "/university/staff", label: "Staff", icon: "✦", match: (path: string) => path === "/university/staff" };

export default function UniversityShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isResearchPaperPreview = pathname.endsWith("/books/research-paper/preview");
  const [user, setUser] = useState<MeResponse | null>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => setMenuOpen(false), [pathname]);

  const expireSession = useCallback(() => {
    window.sessionStorage.removeItem(UNIVERSITY_SESSION_KEY);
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
  const organization = user.university_name || "Your organization";
  const initials = organization
    .split(/\s+/)
    .filter((word) => /^[A-Za-z]/.test(word))
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join("");

  // The full-screen book preview keeps the page to itself.
  if (isResearchPaperPreview) {
    return (
      <div className="university-frame university-frame-preview">
        <main className="university-page-content university-page-content-preview">
          <UniversityIdentityProvider user={user}>{children}</UniversityIdentityProvider>
        </main>
      </div>
    );
  }

  return (
    <div className="admin-frame app-frame university-frame">
      <a className="skip-link" href="#workspace-main">
        Skip to content
      </a>
      <aside className={`sidebar app-sidebar${menuOpen ? " sidebar-open" : ""}`} aria-label="Workspace">
        <Link className="brand app-brand" href="/university" onClick={() => setMenuOpen(false)}>
          <span aria-hidden="true" className="app-brand-mark">
            CB
          </span>
          <span>
            Conference<span className="app-brand-light">Book</span>Manager
          </span>
        </Link>
        <div className="app-org">
          <span aria-hidden="true" className="app-org-badge">
            {initials || "U"}
          </span>
          <span className="app-org-text">
            <strong title={organization}>{organization}</strong>
            {user.organization_code ? <small>{user.organization_code}</small> : <small>Workspace</small>}
          </span>
        </div>
        <nav aria-label="University workspace" className="university-nav app-nav">
          {navLinks.map((link) => (
            <Link
              aria-current={link.match(pathname) ? "page" : undefined}
              className={`nav-link university-nav-link${link.match(pathname) ? " nav-link-active" : ""}`}
              href={link.href}
              key={link.href}
              onClick={() => setMenuOpen(false)}
            >
              <span aria-hidden="true" className="app-nav-icon">
                {link.icon}
              </span>
              {link.label}
            </Link>
          ))}
        </nav>
        <div className="sidebar-foot university-account app-account">
          <span className="university-role-badge">{roleLabel(user.role)}</span>
          <span className="university-account-email" title={user.email}>
            {user.email}
          </span>
          <div className="app-account-actions">
            <button className="text-button" onClick={() => void signOut()} type="button">
              Sign out
            </button>
            <button
              className="text-button"
              onClick={() => void signOut(true)}
              title="Ends your session on every device where you are signed in"
              type="button"
            >
              All devices
            </button>
          </div>
        </div>
      </aside>
      {menuOpen && <button aria-label="Close navigation" className="app-scrim" onClick={() => setMenuOpen(false)} type="button" />}
      <div className="main-column app-main">
        <header className="topbar app-topbar">
          <button
            aria-expanded={menuOpen}
            className="menu-toggle"
            onClick={() => setMenuOpen((open) => !open)}
            type="button"
          >
            {menuOpen ? "Close" : "Menu"}
          </button>
          <div className="app-topbar-crumbs">
            {!pathname.startsWith("/university/login") && !pathname.startsWith("/university/register") && <Breadcrumbs />}
          </div>
          <div className="app-topbar-tools">
            <JumpMenu />
          </div>
        </header>
        {user.role === "viewer" && (
          <div className="university-readonly-banner" role="status">
            Viewer access: you can view conference books and download PDFs, but owners and editors make changes.
          </div>
        )}
        <main className="university-page-content" id="workspace-main">
          <UniversityIdentityProvider user={user}>{children}</UniversityIdentityProvider>
        </main>
      </div>
    </div>
  );
}

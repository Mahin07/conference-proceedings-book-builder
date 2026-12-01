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
  { href: "/university", label: "Conferences", match: (path: string) => path === "/university" || (path.startsWith("/university/conferences/") && path !== "/university/conferences") },
  { href: "/university/conferences", label: "Records", match: (path: string) => path === "/university/conferences" },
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

  return (
    <div className={`university-frame${isResearchPaperPreview ? " university-frame-preview" : ""}`}>
      {!isResearchPaperPreview && (
        <header className="university-header">
          <Link className="brand" href="/university">
            ConferenceBookManager
          </Link>
          <nav aria-label="University workspace" className="university-nav">
            {(canManageStaff(user.role) ? [...links, staffLink] : links).map((link) => (
              <Link
                aria-current={link.match(pathname) ? "page" : undefined}
                className="university-nav-link"
                href={link.href}
                key={link.href}
              >
                {link.label}
              </Link>
            ))}
            <JumpMenu />
          </nav>
          <div className="university-account">
            <span className="university-source-indicator">
              <span aria-hidden="true" />
              Conference source
            </span>
            <span className="university-account-email" title={user.email}>{user.email}</span>
            <span className="university-role-badge">{roleLabel(user.role)}</span>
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
        </header>
      )}
      {!isResearchPaperPreview && !pathname.startsWith("/university/login") && !pathname.startsWith("/university/register") && <Breadcrumbs />}
      {user.role === "viewer" && (
        <div className="university-readonly-banner" role="status">
          Viewer access: you can view conference books and download PDFs, but owners and editors make changes.
        </div>
      )}
      <main
        className={`university-page-content${isResearchPaperPreview ? " university-page-content-preview" : ""}`}
      >
        <UniversityIdentityProvider user={user}>{children}</UniversityIdentityProvider>
      </main>
    </div>
  );
}

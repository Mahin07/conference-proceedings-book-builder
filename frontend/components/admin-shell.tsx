"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  apiRequest,
  MeResponse,
  ADMIN_SESSION_KEY,
  revokeSession,
} from "../lib/admin-api";

const links = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/universities", label: "Universities" },
  { href: "/admin/registrations", label: "Registrations" },
  { href: "/admin/conferences", label: "Conferences" },
];

export default function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<MeResponse | null>(null);
  const [ready, setReady] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  const expireSession = useCallback(() => {
    setUser(null);
    router.replace("/admin/login?reason=session");
  }, [router]);

  useEffect(() => {
    let active = true;
    const token = window.sessionStorage.getItem(ADMIN_SESSION_KEY);
    if (!token) {
      router.replace("/admin/login");
      return () => {
        active = false;
      };
    }

    const onExpired = () => expireSession();
    window.addEventListener("cbm:session-expired", onExpired);
    apiRequest<MeResponse>("/auth/me", {}, token)
      .then((identity) => {
        if (!active) return;
        if (!identity.is_platform_admin) {
          window.sessionStorage.removeItem(ADMIN_SESSION_KEY);
          router.replace("/admin/login?reason=forbidden");
          return;
        }
        setUser(identity);
        setReady(true);
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (!(error instanceof Error) || !("status" in error && error.status === 401)) {
          router.replace("/admin/login?reason=unavailable");
        }
      });

    return () => {
      active = false;
      window.removeEventListener("cbm:session-expired", onExpired);
    };
  }, [expireSession, router]);

  async function signOut() {
    const token = window.sessionStorage.getItem(ADMIN_SESSION_KEY);
    if (token) await revokeSession(token);
    window.sessionStorage.removeItem(ADMIN_SESSION_KEY);
    setUser(null);
    router.replace("/admin/login");
  }

  if (!ready || !user) {
    return (
      <main className="center-state" aria-live="polite">
        <span className="eyebrow">ConferenceBookManager</span>
        <p>Verifying administrator access…</p>
      </main>
    );
  }

  const currentLabel =
    links.find((link) => link.href === pathname)?.label ?? "Administration";

  return (
    <div className="admin-frame">
      <aside className={`sidebar${menuOpen ? " sidebar-open" : ""}`}>
        <Link className="brand" href="/admin" onClick={() => setMenuOpen(false)}>
          ConferenceBookManager
        </Link>
        <p className="eyebrow sidebar-label">Platform</p>
        <nav aria-label="Platform administration">
          {links.map((link) => (
            <Link
              aria-current={pathname === link.href ? "page" : undefined}
              className={`nav-link${pathname === link.href ? " nav-link-active" : ""}`}
              href={link.href}
              key={link.href}
              onClick={() => setMenuOpen(false)}
            >
              {link.label}
            </Link>
          ))}
        </nav>
        <div className="sidebar-foot">
          <span className="eyebrow">Access level</span>
          <strong>Platform Admin</strong>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <button
            aria-expanded={menuOpen}
            aria-label={menuOpen ? "Close navigation" : "Open navigation"}
            className="menu-toggle"
            onClick={() => setMenuOpen((open) => !open)}
            type="button"
          >
            {menuOpen ? "Close" : "Menu"}
          </button>
          <div className="breadcrumbs">
            <span>Platform</span>
            <span aria-hidden="true">/</span>
            <strong>{currentLabel}</strong>
          </div>
          <div className="topbar-user">
            <span title={user.email}>{user.email}</span>
            <button className="text-button" onClick={() => void signOut()} type="button">
              Sign out
            </button>
          </div>
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}

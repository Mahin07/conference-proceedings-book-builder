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
import { Breadcrumb, BreadcrumbItem, BreadcrumbList, BreadcrumbPage, BreadcrumbSeparator } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Loading } from "@/components/ui/loading";
import { NavigationMenu, NavigationMenuItem, NavigationMenuLink, NavigationMenuList } from "@/components/ui/navigation-menu";

const links = [
  { href: "/admin", label: "Overview", icon: "◈" },
  { href: "/admin/universities", label: "Universities", icon: "⌂" },
  { href: "/admin/registrations", label: "Registrations", icon: "✉" },
  { href: "/admin/conferences", label: "Conferences", icon: "❖" },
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
      <main className="center-state admin-theme" aria-live="polite">
        <span className="eyebrow">ConferenceBookManager</span>
        <Loading label="Verifying administrator access" />
      </main>
    );
  }

  const currentLabel =
    links.find((link) => link.href === pathname)?.label ?? "Administration";

  return (
    <div className="admin-frame app-frame admin-theme">
      <aside className={`sidebar app-sidebar${menuOpen ? " sidebar-open" : ""}`}>
        <Link className="brand app-brand" href="/admin" onClick={() => setMenuOpen(false)}>
          <span aria-hidden="true" className="app-brand-mark">
            CB
          </span>
          <span>
            Conference<span className="app-brand-light">Book</span>Manager
          </span>
        </Link>
        <p className="admin-console-tag">Platform console</p>
        <NavigationMenu aria-label="Platform administration" className="admin-nav" orientation="vertical" viewport={false}>
          <NavigationMenuList className="flex-col items-stretch gap-1">
            {links.map((link) => (
              <NavigationMenuItem key={link.href}>
                <NavigationMenuLink asChild active={pathname === link.href}>
                  <Link
                    aria-current={pathname === link.href ? "page" : undefined}
                    className={`nav-link${pathname === link.href ? " nav-link-active" : ""}`}
                    href={link.href}
                    onClick={() => setMenuOpen(false)}
                  >
                    <span aria-hidden="true" className="app-nav-icon">
                      {link.icon}
                    </span>
                    {link.label}
                  </Link>
                </NavigationMenuLink>
              </NavigationMenuItem>
            ))}
          </NavigationMenuList>
        </NavigationMenu>
        <div className="sidebar-foot app-account">
          <span className="eyebrow">Access level</span>
          <strong>Platform Admin</strong>
        </div>
      </aside>

      <div className="main-column app-main">
        <header className="topbar app-topbar">
          <Button aria-expanded={menuOpen} className="menu-toggle" onClick={() => setMenuOpen((open) => !open)} size="sm" type="button" variant="outline">
            {menuOpen ? "Close" : "Menu"}
          </Button>
          <Breadcrumb aria-label="Breadcrumb" className="breadcrumbs">
            <BreadcrumbList className="gap-[11px]">
              <BreadcrumbItem>Platform</BreadcrumbItem>
              <BreadcrumbSeparator>/</BreadcrumbSeparator>
              <BreadcrumbItem>
                <BreadcrumbPage>
                  <strong>{currentLabel}</strong>
                </BreadcrumbPage>
              </BreadcrumbItem>
            </BreadcrumbList>
          </Breadcrumb>
          <div className="topbar-user">
            <span title={user.email}>{user.email}</span>
            <Button
              variant="link"
              size="sm"
              onClick={() => void signOut()}
              type="button"
              className="text-button">
              Sign out
            </Button>
          </div>
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}

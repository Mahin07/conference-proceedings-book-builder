"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useUniversityConference } from "../lib/use-university-conference";
import { BOOKS, bookPath, booksPath, conferencePath, pageLabel, parseUniversityPath } from "../lib/site-nav";

type Crumb = { label: string; href?: string };

/** Where you are, as links: Conferences / Conference / Books / Book / Page. */
export function Breadcrumbs() {
  const pathname = usePathname();
  const { conferenceId } = parseUniversityPath(pathname);
  return conferenceId ? <WithConference conferenceId={conferenceId} pathname={pathname} /> : <Trail pathname={pathname} title={null} />;
}

function WithConference({ conferenceId, pathname }: { conferenceId: string; pathname: string }) {
  const { conference } = useUniversityConference(conferenceId);
  return <Trail pathname={pathname} title={conference?.title ?? null} />;
}

function Trail({ pathname, title: conferenceTitle }: { pathname: string; title: string | null }) {
  const { conferenceId, book, rest, onBooks } = parseUniversityPath(pathname);

  const crumbs: Crumb[] = [{ label: "Conferences", href: "/university" }];
  if (!conferenceId) {
    if (pathname === "/university/conferences") crumbs.push({ label: "Records" });
  } else {
    const title = conferenceTitle ?? "Conference";
    const atConference = !onBooks;
    crumbs.push(atConference ? { label: title } : { label: title, href: conferencePath(conferenceId) });
    if (onBooks) {
      const atBooks = !book && !rest;
      crumbs.push(atBooks ? { label: "Books" } : { label: "Books", href: booksPath(conferenceId) });
      if (book) {
        const last = pageLabel(book, rest);
        const atBook = !rest;
        crumbs.push(atBook ? { label: BOOKS[book].title } : { label: BOOKS[book].title, href: bookPath(conferenceId, book) });
        if (!atBook && last) crumbs.push({ label: last });
      }
    }
  }
  if (crumbs.length < 2) return null;
  return (
    <nav aria-label="Breadcrumb" className="cbm-crumbs">
      <ol>
        {crumbs.map((crumb, index) => (
          <li key={`${crumb.label}-${index}`}>
            {crumb.href ? <Link href={crumb.href}>{crumb.label}</Link> : <span aria-current="page">{crumb.label}</span>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

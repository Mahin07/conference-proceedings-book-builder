"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useUniversityConference } from "../lib/use-university-conference";
import { activePage, BOOKS, bookPath, conferencePath, parseUniversityPath } from "../lib/site-nav";
import type { BookKey } from "../lib/site-nav";

const BOOK_KEYS: BookKey[] = ["research-paper", "poster"];

/** The bar on every page of a book: which conference, which book, and every page of that book one click away. */
export function BookNav({ conferenceId, book }: { conferenceId: string; book: BookKey }) {
  const pathname = usePathname();
  const { rest } = parseUniversityPath(pathname);
  const { conference } = useUniversityConference(conferenceId);
  const current = activePage(book, rest);
  const base = bookPath(conferenceId, book);
  const pages = BOOKS[book].pages;
  const generate = pages[pages.length - 1];
  return (
    <div className={`cbm-booknav cbm-booknav-${book}`}>
      <div className="cbm-booknav-inner">
        <div className="cbm-booknav-head">
          <nav aria-label="Conference" className="cbm-booknav-trail">
            <Link href="/university">Conferences</Link>
            <span aria-hidden="true">/</span>
            <Link href={conferencePath(conferenceId)}>{conference?.title ?? "Conference"}</Link>
          </nav>
          <div aria-label="Books of this conference" className="cbm-booknav-switch" role="group">
            {BOOK_KEYS.map((key) => (
              <Link
                aria-current={key === book ? "true" : undefined}
                className={`cbm-booknav-book cbm-booknav-book-${key}`}
                href={bookPath(conferenceId, key)}
                key={key}
              >
                <span aria-hidden="true" className="cbm-booknav-book-icon" />
                {BOOKS[key].title}
              </Link>
            ))}
          </div>
        </div>
        <nav aria-label={`${BOOKS[book].title} pages`} className="cbm-booknav-tabs">
          {pages.map((page) => (
            <Link
              aria-current={page === current ? "page" : undefined}
              className={`cbm-booknav-tab${page === generate ? " cbm-booknav-tab-generate" : ""}`}
              href={`${base}${page.path}`}
              key={page.label}
              title={page.hint}
            >
              {page.label}
            </Link>
          ))}
        </nav>
      </div>
    </div>
  );
}

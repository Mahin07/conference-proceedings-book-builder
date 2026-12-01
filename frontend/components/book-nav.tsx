"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { activePage, BOOKS, bookPath, booksPath, parseUniversityPath } from "../lib/site-nav";
import type { BookKey } from "../lib/site-nav";

/** Tab bar shown on every page of a book, so any page of that book is one click away. */
export function BookNav({ conferenceId, book }: { conferenceId: string; book: BookKey }) {
  const pathname = usePathname();
  const { rest } = parseUniversityPath(pathname);
  const current = activePage(book, rest);
  const other: BookKey = book === "poster" ? "research-paper" : "poster";
  const base = bookPath(conferenceId, book);
  return (
    <div className="cbm-booknav">
      <div className="cbm-booknav-inner">
        <div className="cbm-booknav-book">
          <span>{BOOKS[book].title}</span>
          <Link href={bookPath(conferenceId, other)} title={`Open the ${BOOKS[other].title}`}>
            Switch to {BOOKS[other].short.toLowerCase()}
          </Link>
          <Link href={booksPath(conferenceId)}>All books</Link>
        </div>
        <nav aria-label={`${BOOKS[book].title} pages`} className="cbm-booknav-tabs">
          {BOOKS[book].pages.map((page) => (
            <Link
              aria-current={page === current ? "page" : undefined}
              className="cbm-booknav-tab"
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

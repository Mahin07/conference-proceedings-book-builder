"use client";

import { useParams, usePathname } from "next/navigation";
import { BookNav } from "../../../../../../components/book-nav";
import { isBookKey } from "../../../../../../lib/site-nav";

/** Puts the book's tab bar on every page of that book. */
export default function BookLayout({ children }: { children: React.ReactNode }) {
  const params = useParams<{ conferenceId: string; bookType: string }>();
  const pathname = usePathname();
  // The research book preview is a full-screen viewer with its own bar and tabs.
  const ownChrome = pathname.endsWith("/books/research-paper/preview");
  return (
    <>
      {isBookKey(params.bookType) && !ownChrome && <BookNav book={params.bookType} conferenceId={params.conferenceId} />}
      {children}
    </>
  );
}

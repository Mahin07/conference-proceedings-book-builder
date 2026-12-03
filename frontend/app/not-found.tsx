import Link from "next/link";
import { PosterWall } from "../components/site/poster-wall";

export const metadata = { title: "Page not found: ConferenceBookManager" };

/** Shown for any address that does not exist. */
export default function NotFound() {
  return (
    <main className="nf">
      <div className="nf-inner">
        <div className="nf-copy">
          <Link className="auth-brand" href="/">
            ConferenceBookManager
          </Link>
          <p className="nf-code">Page not found</p>
          <h1>This page is not in the book.</h1>
          <p>The address may be mistyped, or the page has moved. These will get you back on track:</p>
          <div className="nf-actions">
            <Link className="nf-primary" href="/">
              Go to the home page
            </Link>
            <Link className="nf-secondary" href="/university/login">
              Sign in to your workspace
            </Link>
          </div>
        </div>
        <PosterWall count={6} className="nf-wall" />
      </div>
    </main>
  );
}

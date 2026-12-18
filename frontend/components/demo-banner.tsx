/**
 * Shown on every page of the public portfolio demo (NEXT_PUBLIC_DEMO_MODE=true at build time), so
 * visitors know what free hosting means before they upload anything. Renders nothing otherwise.
 */
export function DemoBanner() {
  if (process.env.NEXT_PUBLIC_DEMO_MODE !== "true") return null;
  return (
    <aside className="demo-banner" aria-label="About this demo">
      <strong>Portfolio demo on free hosting.</strong> The server sleeps when nobody is using it, so the
      first page can take up to a minute. Uploaded files and generated PDFs are temporary: they are erased
      whenever the server sleeps or restarts. All sample data is fictional; please don&apos;t upload personal
      or confidential documents. No real payments are taken.
    </aside>
  );
}

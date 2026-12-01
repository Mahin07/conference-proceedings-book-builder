import Link from "next/link";

export const metadata = { title: "ConferenceBookManager" };

/** Entry point: pick the university portal or the platform administration area. */
export default function Home() {
  return (
    <main className="cbm-portal">
      <div>
        <p className="eyebrow">ConferenceBookManager</p>
        <h1>Proceedings, from papers to print.</h1>
        <p className="cbm-portal-lede">Build conference books from your research papers and posters: import, arrange, format, preview and publish.</p>
      </div>
      <div className="cbm-portal-cards">
        <Link className="cbm-portal-card" href="/university">
          <b>University portal</b>
          <span>Open your conferences and prepare their research paper and poster books.</span>
        </Link>
        <Link className="cbm-portal-card" href="/admin">
          <b>Platform administration</b>
          <span>Manage universities, registrations and conference records.</span>
        </Link>
      </div>
      <nav aria-label="Account" className="cbm-portal-links">
        <Link href="/university/login">University sign in</Link>
        <Link href="/university/register">Register a university</Link>
        <Link href="/admin/login">Administrator sign in</Link>
      </nav>
    </main>
  );
}

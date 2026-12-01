"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useUniversityConference } from "../../../../lib/use-university-conference";

export default function UniversityConferenceDetailPage() {
  const params = useParams<{ conferenceId: string }>();
  const conferenceId = params.conferenceId;
  const { conference, loading, error } = useUniversityConference(conferenceId);

  return (
    <div className="university-conference-page">
      <div className="university-conference-page-heading">
        <div>
          <p className="eyebrow">University record</p>
          <h1>Conference details</h1>
        </div>
        <Link className="university-editorial-link" href="/university">All conferences</Link>
      </div>

      {loading ? (
        <div className="loading-panel" aria-live="polite">Loading conference details…</div>
      ) : error ? (
        <div className="error-panel" role="alert">{error}</div>
      ) : conference ? (
        <section className="university-conference-detail" aria-labelledby="conference-detail-title">
          <div>
            <p className="eyebrow">Conference, {conference.year}</p>
            <h2 id="conference-detail-title">{conference.title}</h2>
            <p className="university-conference-detail-source">
              {conference.source_system && <span>{conference.source_system}</span>}
              {conference.source_external_id && <span>Source ID {conference.source_external_id}</span>}
            </p>
          </div>
          <dl className="university-conference-detail-meta">
            <div><dt>Year</dt><dd>{conference.year}</dd></div>
            <div><dt>Organization</dt><dd>{conference.organization || "Not supplied by source"}</dd></div>
            <div><dt>Location</dt><dd>{conference.location || "Not supplied by source"}</dd></div>
            <div>
              <dt>Dates</dt>
              <dd>
                {conference.dates ||
                  [conference.start_date, conference.end_date].filter(Boolean).join(" – ") ||
                  "Not supplied by source"}
              </dd>
            </div>
            <div><dt>Record ID</dt><dd className="mono">{conference.id}</dd></div>
          </dl>
          <div className="university-detail-next">
            <p className="eyebrow">Proceedings</p>
            <h3>Choose a book</h3>
            <p>This conference can have a separate research paper book and poster book.</p>
            <Link
              className="university-editorial-link"
              href={`/university/conferences/${encodeURIComponent(conference.id)}/books`}
            >
              View book options <span aria-hidden="true">→</span>
            </Link>
          </div>
        </section>
      ) : (
        <div className="university-detail-empty" role="status">
          <h2>Conference details are unavailable.</h2>
          <p>This record may no longer be active or accessible to your university.</p>
        </div>
      )}
    </div>
  );
}

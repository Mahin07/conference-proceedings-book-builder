"use client";

import Link from "next/link";
import { ChangeEvent, useEffect, useMemo, useState } from "react";
import { apiRequest, Conference, errorMessage, UNIVERSITY_SESSION_KEY } from "../../lib/admin-api";
import { roleLabel } from "../../lib/roles";
import { useUniversityIdentity } from "../../lib/university-identity";

type SortOption = "newest" | "title" | "status";

const sortLabels: Record<SortOption, string> = {
  newest: "Newest first",
  title: "Title, A to Z",
  status: "Book status",
};

export default function UniversityDashboardPage() {
  const { user } = useUniversityIdentity();
  const [conferences, setConferences] = useState<Conference[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [year, setYear] = useState("");
  const [sort, setSort] = useState<SortOption>("newest");

  useEffect(() => {
    let active = true;
    const token = window.sessionStorage.getItem(UNIVERSITY_SESSION_KEY);
    if (!token) return;

    apiRequest<Conference[]>("/conferences", {}, token)
      .then((items) => {
        if (active) setConferences(items);
      })
      .catch((requestError: unknown) => {
        if (active) setError(errorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const years = useMemo(
    () => [...new Set(conferences.map((conference) => conference.year))].sort((a, b) => b - a),
    [conferences],
  );

  const sourceSystems = useMemo(
    () => [...new Set(conferences.flatMap((conference) => conference.source_system ? [conference.source_system] : []))],
    [conferences],
  );

  const filteredConferences = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    return conferences
      .filter(
        (conference) =>
          (!year || String(conference.year) === year) &&
          (!normalizedQuery ||
            [
              conference.title,
              conference.organization,
              conference.location,
              conference.dates,
              conference.source_system,
              conference.source_external_id,
            ].some((value) => value?.toLowerCase().includes(normalizedQuery))),
      )
      .sort((a, b) => {
        if (sort === "title") {
          return a.title.localeCompare(b.title);
        }
        if (sort === "status") {
          const statusA = a.is_active ? 1 : 0;
          const statusB = b.is_active ? 1 : 0;
          return statusB - statusA || b.year - a.year || a.title.localeCompare(b.title);
        }
        return b.year - a.year || a.title.localeCompare(b.title);
      });
  }, [conferences, query, sort, year]);

  function updateYear(event: ChangeEvent<HTMLSelectElement>) {
    setYear(event.target.value);
  }

  return (
    <div className="university-dashboard sel-wrap">
      <aside className="university-dashboard-intro sel-side" aria-labelledby="university-dashboard-heading">
        <p className="eyebrow lbl">Open a proceedings volume</p>
        <h1 id="university-dashboard-heading">Select a conference</h1>
        <p className="university-dashboard-lede lede">
          Every conference listed here already exists in the source database. Choose one to open
          its proceedings workspace.
        </p>

        <div className="university-source-note source">
          <span aria-hidden="true" className="university-source-icon" />
          <div>
            <strong>Source database</strong>
            <span>
              {sourceSystems.length > 0
                ? `Source system${sourceSystems.length === 1 ? "" : "s"}: ${sourceSystems.join(", ")}. `
                : "Source system details are not supplied. "}
              Conference details are maintained at the source, not here.
            </span>
          </div>
        </div>

        <div className="university-dashboard-controls controls" aria-label="Conference filters">
          <label className="field-label field">
            <span className="lbl">Search</span>
            <input
              autoComplete="off"
              className="inp"
              id="q"
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Title, organization or venue"
              type="search"
              value={query}
            />
          </label>
          <div className="university-dashboard-selects two">
            <label className="field-label field">
              <span className="lbl">Year</span>
              <select className="sel" id="yr" onChange={updateYear} value={year}>
                <option value="">All years</option>
                {years.map((availableYear) => (
                  <option key={availableYear} value={availableYear}>{availableYear}</option>
                ))}
              </select>
            </label>
            <label className="field-label field">
              <span className="lbl">Sort by</span>
              <select className="sel" id="sort" onChange={(event) => setSort(event.target.value as SortOption)} value={sort}>
                <option value="newest">Newest first</option>
                <option value="title">Title, A to Z</option>
                <option value="status">Book status</option>
              </select>
            </label>
          </div>
        </div>
      </aside>

      <section className="university-dashboard-records" aria-label="Available conferences">
        <div className="university-dashboard-records-head list-head">
          <span>
            <strong id="count">
              {loading
                ? "Loading conferences"
                : `${filteredConferences.length} ${filteredConferences.length === 1 ? "conference" : "conferences"}`}
            </strong>
            {!loading && <span> in the source database</span>}
          </span>
          <span id="sortnote">{sortLabels[sort]}</span>
        </div>
        {loading ? (
          <div className="loading-panel university-dashboard-state" aria-live="polite">Preparing your conference collection…</div>
        ) : error ? (
          <div className="error-panel university-dashboard-state" role="alert">{error}</div>
        ) : filteredConferences.length === 0 ? (
          <div className="university-dashboard-empty" role="status">
            <p className="eyebrow lbl">{conferences.length === 0 ? "No records" : "No matching conference"}</p>
            <h2>{conferences.length === 0 ? "No conferences are available." : "Nothing in the source database matches your search."}</h2>
            <p>{conferences.length === 0 ? "When conference records are available to your university, they will appear here." : "Try another title, venue or year. Conferences are added at the source, not in ConferenceBookManager."}</p>
          </div>
        ) : (
          <div className="university-dashboard-list" id="rows">
            {filteredConferences.map((conference, index) => {
              const booksUrl = `/university/conferences/${encodeURIComponent(conference.id)}/books`;
              const organization = conference.organization || conference.source_system;
              const venueAndDates = [conference.location, conference.dates].filter(Boolean).join(", ");

              return (
                <article className="university-conference-row crow" key={conference.id}>
                  <p className="university-conference-year yr">{conference.year}</p>
                  <div className="university-conference-details">
                    <h2>{conference.title}</h2>
                    <p className="university-conference-caption">
                      {organization && <span className="org">{organization}</span>}
                      {venueAndDates && <span className="where">{venueAndDates}</span>}
                      {!organization && !venueAndDates && (
                        <>
                          {conference.source_external_id && <span>Source ID {conference.source_external_id}</span>}
                          {!conference.source_external_id && <span>Source metadata not supplied</span>}
                        </>
                      )}
                    </p>
                    <div className="university-status-row st">
                      <b>{conference.is_active ? "In progress" : "Archived"}</b>
                      <span>
                        {conference.source_system
                          ? `Source: ${conference.source_system}`
                          : "Conference record ready"}
                      </span>
                    </div>
                    <p className="university-conference-access acc">
                      Your access: <b>{roleLabel(user.role)}</b>
                    </p>
                    <Link className="university-conference-link go" href={booksUrl}>
                      Choose a book <span aria-hidden="true">→</span>
                    </Link>
                  </div>
                  <Link
                    aria-label={`Open conference: ${conference.title}`}
                    className="university-book-cover-link"
                    href={booksUrl}
                  >
                    <div aria-hidden="true" className={`university-book-cover cover university-book-cover-${index % 3}`}>
                      <span className="university-book-cover-kicker">Proceedings</span>
                      <span className="university-book-cover-title">{conference.title}</span>
                      <span className="university-book-cover-footer">
                        <strong>{conference.year}</strong>
                        <span>{organization || "Proceedings volume"}</span>
                      </span>
                    </div>
                  </Link>
                </article>
              );
            })}
          </div>
        )}
        {!loading && !error && <p className="university-dashboard-endnote endnote" id="endnote">Missing a conference? It has to be added to the source database first.</p>}
      </section>
    </div>
  );
}

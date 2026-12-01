"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiRequest, Conference, errorMessage, UNIVERSITY_SESSION_KEY } from "../../../lib/admin-api";

export default function UniversityConferencesPage() {
  const [conferences, setConferences] = useState<Conference[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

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

  return (
    <div className="content-wrap">
      <div className="page-heading">
        <div>
          <p className="eyebrow">University records</p>
          <h1>Conferences</h1>
          <p className="page-lede">Only active conferences accessible to your university are shown.</p>
        </div>
      </div>

      {loading ? (
        <div className="loading-panel" aria-live="polite">Loading conferences…</div>
      ) : error ? (
        <div className="error-panel" role="alert">{error}</div>
      ) : conferences.length === 0 ? (
        <section className="table-panel">
          <div className="empty-state">
            <p className="eyebrow">No records</p>
            <h2>No conferences are available yet.</h2>
            <p>Your university administrator can help with access to conference records.</p>
          </div>
        </section>
      ) : (
        <section className="table-panel" aria-label="University conferences">
          <div className="table-scroll">
            <table>
              <thead>
                <tr><th scope="col">Conference</th><th scope="col">Year</th><th scope="col"><span className="visually-hidden">Details</span></th></tr>
              </thead>
              <tbody>
                {conferences.map((conference) => (
                  <tr key={conference.id}>
                    <td className="primary-cell">{conference.title}</td>
                    <td>{conference.year}</td>
                    <td className="row-actions">
                      <Link className="text-button" href={`/university/conferences/${encodeURIComponent(conference.id)}`}>
                        View details
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

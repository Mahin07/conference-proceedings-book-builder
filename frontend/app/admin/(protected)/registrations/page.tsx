"use client";

import { useCallback, useEffect, useState } from "react";
import {
  approveRegistrationRequest,
  errorMessage,
  listRegistrationRequests,
  RegistrationRequest,
  RegistrationStatus,
  rejectRegistrationRequest,
  ADMIN_SESSION_KEY,
} from "../../../../lib/admin-api";

const filters: { value: RegistrationStatus; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
];

export default function RegistrationsPage() {
  const [filter, setFilter] = useState<RegistrationStatus>("pending");
  const [items, setItems] = useState<RegistrationRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [rejectingId, setRejectingId] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [slugOverrides, setSlugOverrides] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    const token = window.sessionStorage.getItem(ADMIN_SESSION_KEY);
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      setItems(await listRegistrationRequests(token, filter));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function approve(item: RegistrationRequest) {
    const token = window.sessionStorage.getItem(ADMIN_SESSION_KEY);
    if (!token) return;
    setBusyId(item.id);
    setError("");
    setNotice("");
    try {
      await approveRegistrationRequest(item.id, token, slugOverrides[item.id]?.trim() || undefined);
      setNotice(`${item.university_name} approved. The owner can now sign in.`);
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusyId(null);
    }
  }

  async function reject(item: RegistrationRequest) {
    const token = window.sessionStorage.getItem(ADMIN_SESSION_KEY);
    if (!token) return;
    setBusyId(item.id);
    setError("");
    setNotice("");
    try {
      await rejectRegistrationRequest(item.id, reason.trim(), token);
      setNotice(`${item.university_name} rejected.`);
      setRejectingId(null);
      setReason("");
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="content-wrap">
      <div className="page-heading">
        <div>
          <p className="eyebrow">Platform records</p>
          <h1>Registration requests</h1>
          <p className="page-lede">Review universities asking for access. Nothing is created until you approve.</p>
        </div>
      </div>
      <div className="form-actions" role="tablist" aria-label="Request status">
        {filters.map((entry) => (
          <button
            aria-selected={filter === entry.value}
            className={`button${filter === entry.value ? " button-primary" : ""}`}
            key={entry.value}
            onClick={() => setFilter(entry.value)}
            role="tab"
            type="button"
          >
            {entry.label}
          </button>
        ))}
      </div>
      {error && <div className="error-panel" role="alert">{error}</div>}
      {notice && <div className="notice" role="status">{notice}</div>}
      <section className="table-panel" aria-label="Registration requests">
        {loading ? (
          <div className="loading-panel" aria-live="polite">Loading requests…</div>
        ) : items.length === 0 ? (
          <div className="empty-state">
            <p className="eyebrow">No requests</p>
            <h2>No {filter} registration requests.</h2>
          </div>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">University</th>
                  <th scope="col">Contact</th>
                  <th scope="col">Requested</th>
                  <th scope="col">Decision</th>
                  <th scope="col"><span className="visually-hidden">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <strong>{item.university_name}</strong>
                      <div className="mono">{item.requested_slug}</div>
                    </td>
                    <td>
                      {item.contact_name}
                      <div>{item.contact_email}</div>
                    </td>
                    <td>{new Date(item.created_at).toLocaleDateString()}</td>
                    <td>
                      {item.status === "pending" ? "Pending" : item.status === "approved" ? "Approved" : `Rejected: ${item.decision_reason ?? ""}`}
                    </td>
                    <td className="row-actions">
                      {item.status === "pending" && rejectingId !== item.id && (
                        <>
                          <input
                            aria-label={`Slug override for ${item.university_name}`}
                            onChange={(event) => setSlugOverrides((old) => ({ ...old, [item.id]: event.target.value }))}
                            pattern="[a-z0-9\-]{2,100}"
                            placeholder="slug (optional)"
                            value={slugOverrides[item.id] ?? ""}
                          />
                          <button className="text-button" disabled={busyId === item.id} onClick={() => void approve(item)} type="button">
                            Approve
                          </button>
                          <button className="text-button" disabled={busyId === item.id} onClick={() => { setRejectingId(item.id); setReason(""); }} type="button">
                            Reject
                          </button>
                        </>
                      )}
                      {item.status === "pending" && rejectingId === item.id && (
                        <>
                          <input
                            aria-label={`Rejection reason for ${item.university_name}`}
                            maxLength={500}
                            onChange={(event) => setReason(event.target.value)}
                            placeholder="Reason (required)"
                            value={reason}
                          />
                          <button className="text-button" disabled={busyId === item.id || reason.trim().length < 3} onClick={() => void reject(item)} type="button">
                            Confirm reject
                          </button>
                          <button className="text-button" onClick={() => setRejectingId(null)} type="button">Cancel</button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

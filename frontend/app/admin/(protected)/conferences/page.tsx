"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  apiRequest,
  Conference,
  errorMessage,
  fieldErrors,
  University,
} from "../../../../lib/admin-api";
import StatusPill from "../../../../components/status-pill";
import { ConferenceSourcePanel } from "../../../../components/conference-source-panel";

type ConferenceFields = {
  university_id: string;
  title: string;
  year: string;
  source_system: string;
  source_external_id: string;
  is_active: boolean;
};

const blankFields = (universityId = ""): ConferenceFields => ({
  university_id: universityId,
  title: "",
  year: new Date().getFullYear().toString(),
  source_system: "",
  source_external_id: "",
  is_active: true,
});

export default function ConferencesPage() {
  const [conferences, setConferences] = useState<Conference[]>([]);
  const [universities, setUniversities] = useState<University[]>([]);
  const [filterUniversity, setFilterUniversity] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [fields, setFields] = useState<ConferenceFields>(blankFields());
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [selected, setSelected] = useState<Conference | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadRecords = useCallback(async () => {
    const token = window.sessionStorage.getItem("cbm.admin.session");
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      const universityPath = "/platform-admin/universities";
      const conferencePath = filterUniversity
        ? `/platform-admin/conferences?university_id=${encodeURIComponent(filterUniversity)}`
        : "/platform-admin/conferences";
      const [universityRows, conferenceRows] = await Promise.all([
        apiRequest<University[]>(universityPath, {}, token),
        apiRequest<Conference[]>(conferencePath, {}, token),
      ]);
      setUniversities(universityRows);
      setConferences(conferenceRows);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [filterUniversity]);

  useEffect(() => {
    void loadRecords();
  }, [loadRecords]);

  const universityNames = useMemo(
    () => new Map(universities.map((university) => [university.id, university.name])),
    [universities],
  );

  function openCreateForm() {
    setEditingId(null);
    setFields(blankFields(filterUniversity));
    setErrors({});
    setFormError("");
    setFormOpen(true);
    setSelected(null);
  }

  function openEditForm(conference: Conference) {
    setEditingId(conference.id);
    setFields({
      university_id: conference.university_id,
      title: conference.title,
      year: conference.year.toString(),
      source_system: conference.source_system ?? "",
      source_external_id: conference.source_external_id ?? "",
      is_active: conference.is_active,
    });
    setErrors({});
    setFormError("");
    setFormOpen(true);
    setSelected(null);
  }

  async function showDetails(conferenceId: string) {
    const token = window.sessionStorage.getItem("cbm.admin.session");
    if (!token) return;
    setSelected(null);
    setDetailLoading(true);
    try {
      setSelected(
        await apiRequest<Conference>(
          `/platform-admin/conferences/${encodeURIComponent(conferenceId)}`,
          {},
          token,
        ),
      );
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setDetailLoading(false);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const sourceSystem = fields.source_system.trim();
    const sourceId = fields.source_external_id.trim();
    if (Boolean(sourceSystem) !== Boolean(sourceId)) {
      setFormError("Enter both source fields, or leave both empty.");
      setErrors({});
      return;
    }
    const token = window.sessionStorage.getItem("cbm.admin.session");
    if (!token) {
      setFormError("Your session has expired. Sign in again to continue.");
      return;
    }
    setSaving(true);
    setFormError("");
    setErrors({});
    const payload = {
      university_id: fields.university_id,
      title: fields.title.trim(),
      year: Number(fields.year),
      source_system: sourceSystem || null,
      source_external_id: sourceId || null,
      is_active: fields.is_active,
    };
    try {
      const path = editingId
        ? `/platform-admin/conferences/${encodeURIComponent(editingId)}`
        : "/platform-admin/conferences";
      const saved = await apiRequest<Conference>(
        path,
        { method: editingId ? "PATCH" : "POST", body: JSON.stringify(payload) },
        token,
      );
      if (filterUniversity && saved.university_id !== filterUniversity) {
        setConferences((current) => current.filter((item) => item.id !== saved.id));
      } else {
        setConferences((current) =>
          editingId
            ? current.map((item) => (item.id === saved.id ? saved : item))
            : [...current, saved].sort((a, b) => b.year - a.year || a.title.localeCompare(b.title)),
        );
      }
      setFormOpen(false);
      setFields(blankFields(filterUniversity));
    } catch (requestError) {
      setFormError(errorMessage(requestError));
      setErrors(fieldErrors(requestError));
    } finally {
      setSaving(false);
    }
  }

  async function toggleStatus(conference: Conference) {
    const token = window.sessionStorage.getItem("cbm.admin.session");
    if (!token) return;
    setBusyId(conference.id);
    setError("");
    try {
      const updated = await apiRequest<Conference>(
        `/platform-admin/conferences/${encodeURIComponent(conference.id)}`,
        {
          method: "PATCH",
          body: JSON.stringify({ is_active: !conference.is_active }),
        },
        token,
      );
      setConferences((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      if (selected?.id === updated.id) setSelected(updated);
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="content-wrap">
      <div className="page-heading page-heading-actions">
        <div>
          <p className="eyebrow">Platform records</p>
          <h1>Conferences</h1>
          <p className="page-lede">Create and maintain conference records across institutions.</p>
        </div>
        <button className="button button-primary" onClick={openCreateForm} type="button">
          Add conference
        </button>
      </div>

      {error && <div className="error-panel" role="alert">{error}</div>}

      <ConferenceSourcePanel onSynced={() => void loadRecords()} />

      <section className="filter-bar" aria-label="Conference filters">
        <label className="field-label filter-field" htmlFor="university-filter">
          Filter by university
          <select
            id="university-filter"
            onChange={(event) => setFilterUniversity(event.target.value)}
            value={filterUniversity}
          >
            <option value="">All universities</option>
            {universities.map((university) => (
              <option key={university.id} value={university.id}>{university.name}</option>
            ))}
          </select>
        </label>
        <span className="filter-count">{conferences.length} {conferences.length === 1 ? "record" : "records"}</span>
      </section>

      {formOpen && (
        <section className="form-panel" aria-labelledby="conference-form-title">
          <div className="section-heading">
            <div>
              <p className="eyebrow">{editingId ? "Update record" : "New record"}</p>
              <h2 id="conference-form-title">{editingId ? "Edit conference" : "Add a conference"}</h2>
            </div>
            <button className="text-button" onClick={() => setFormOpen(false)} type="button">Cancel</button>
          </div>
          {formError && <div className="form-error" role="alert">{formError}</div>}
          <form className="record-form" onSubmit={submit}>
            <label className="field-label" htmlFor="conference-title">
              Conference title
              <input
                aria-invalid={Boolean(errors.title)}
                id="conference-title"
                maxLength={500}
                minLength={1}
                onChange={(event) => setFields({ ...fields, title: event.target.value })}
                required
                value={fields.title}
              />
              {errors.title && <span className="field-error">{errors.title}</span>}
            </label>
            <label className="field-label" htmlFor="conference-year">
              Year
              <input
                aria-invalid={Boolean(errors.year)}
                id="conference-year"
                max={9999}
                min={1000}
                onChange={(event) => setFields({ ...fields, year: event.target.value })}
                required
                type="number"
                value={fields.year}
              />
              {errors.year && <span className="field-error">{errors.year}</span>}
            </label>
            <label className="field-label" htmlFor="conference-university">
              University
              <select
                aria-invalid={Boolean(errors.university_id)}
                id="conference-university"
                onChange={(event) => setFields({ ...fields, university_id: event.target.value })}
                required
                value={fields.university_id}
              >
                <option disabled value="">Choose a university</option>
                {universities.map((university) => (
                  <option key={university.id} value={university.id}>
                    {university.name}{university.is_active ? "" : " (inactive)"}
                  </option>
                ))}
              </select>
              {errors.university_id && <span className="field-error">{errors.university_id}</span>}
            </label>
            <div className="form-section-label">
              <span className="eyebrow">External source (optional)</span>
              <span className="field-hint">Provide both identifiers or leave both blank for a platform-managed record.</span>
            </div>
            <label className="field-label" htmlFor="conference-source">
              Source system
              <input
                aria-invalid={Boolean(errors.source_system)}
                id="conference-source"
                maxLength={100}
                onChange={(event) => setFields({ ...fields, source_system: event.target.value })}
                value={fields.source_system}
              />
              {errors.source_system && <span className="field-error">{errors.source_system}</span>}
            </label>
            <label className="field-label" htmlFor="conference-source-id">
              External ID
              <input
                aria-invalid={Boolean(errors.source_external_id)}
                id="conference-source-id"
                maxLength={255}
                onChange={(event) => setFields({ ...fields, source_external_id: event.target.value })}
                value={fields.source_external_id}
              />
              {errors.source_external_id && <span className="field-error">{errors.source_external_id}</span>}
            </label>
            <label className="check-label">
              <input
                checked={fields.is_active}
                onChange={(event) => setFields({ ...fields, is_active: event.target.checked })}
                type="checkbox"
              />
              Active conference
            </label>
            <div className="form-actions">
              <button className="button button-primary" disabled={saving} type="submit">
                {saving ? "Saving…" : editingId ? "Save changes" : "Create conference"}
              </button>
              <button className="button" onClick={() => setFormOpen(false)} type="button">Cancel</button>
            </div>
          </form>
        </section>
      )}

      {selected && (
        <section className="detail-panel" aria-labelledby="conference-detail-title">
          <div className="section-heading">
            <div>
              <p className="eyebrow">Conference details</p>
              <h2 id="conference-detail-title">{selected.title}</h2>
            </div>
            <button className="text-button" onClick={() => setSelected(null)} type="button">Close</button>
          </div>
          <dl className="detail-grid">
            <div><dt>University</dt><dd>{universityNames.get(selected.university_id) ?? "Unknown university"}</dd></div>
            <div><dt>Year</dt><dd>{selected.year}</dd></div>
            <div><dt>Status</dt><dd><StatusPill active={selected.is_active} /></dd></div>
            <div><dt>Source system</dt><dd>{selected.source_system ?? "Platform-managed"}</dd></div>
            <div><dt>External ID</dt><dd>{selected.source_external_id ?? "—"}</dd></div>
            <div><dt>Record ID</dt><dd className="mono">{selected.id}</dd></div>
          </dl>
          <button className="button" onClick={() => openEditForm(selected)} type="button">Edit conference</button>
        </section>
      )}

      {detailLoading && <div className="loading-panel" aria-live="polite">Loading conference details…</div>}

      <section className="table-panel" aria-label="Conference records">
        {loading ? (
          <div className="loading-panel" aria-live="polite">Loading conferences…</div>
        ) : conferences.length === 0 ? (
          <div className="empty-state">
            <p className="eyebrow">No records</p>
            <h2>{filterUniversity ? "No conferences for this university." : "There are no conferences yet."}</h2>
            <p>Add a conference and assign it to an existing university.</p>
            <button className="button button-primary" onClick={openCreateForm} type="button">Add conference</button>
          </div>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr><th scope="col">Conference</th><th scope="col">University</th><th scope="col">Year</th><th scope="col">Status</th><th scope="col"><span className="visually-hidden">Actions</span></th></tr>
              </thead>
              <tbody>
                {conferences.map((conference) => (
                  <tr key={conference.id}>
                    <td className="primary-cell">{conference.title}<small className="table-sub">{conference.source_system ? `${conference.source_system} · ${conference.source_external_id}` : "Platform-managed"}</small></td>
                    <td>{universityNames.get(conference.university_id) ?? "Unknown university"}</td>
                    <td>{conference.year}</td>
                    <td><StatusPill active={conference.is_active} /></td>
                    <td className="row-actions">
                      <button className="text-button" onClick={() => void showDetails(conference.id)} type="button">View</button>
                      <button className="text-button" onClick={() => openEditForm(conference)} type="button">Edit</button>
                      <button
                        className="text-button"
                        disabled={busyId === conference.id}
                        onClick={() => void toggleStatus(conference)}
                        type="button"
                      >
                        {busyId === conference.id ? "Updating…" : conference.is_active ? "Deactivate" : "Activate"}
                      </button>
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

"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  changeStaffRole,
  CreatedInvitation,
  errorMessage,
  inviteStaff,
  listStaff,
  removeStaffMember,
  revokeStaffInvitation,
  StaffOverview,
  StaffRole,
  UNIVERSITY_SESSION_KEY,
} from "../../../lib/admin-api";
import { roleLabel } from "../../../lib/roles";
import { useUniversityIdentity } from "../../../lib/university-identity";

const ROLE_HELP: Record<StaffRole, string> = {
  viewer: "Viewer: sees books and downloads PDFs.",
  editor: "Editor: also uploads, reviews, edits and generates PDFs.",
  owner: "Owner: also deletes content and manages staff.",
};

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleDateString() : "—";
}

export default function StaffPage() {
  const { canManageStaff } = useUniversityIdentity();
  const [data, setData] = useState<StaffOverview | null>(null);
  const [loadError, setLoadError] = useState("");
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<StaffRole>("editor");
  const [emailError, setEmailError] = useState("");
  const [created, setCreated] = useState<CreatedInvitation | null>(null);
  const [copied, setCopied] = useState(false);
  const linkRef = useRef<HTMLInputElement>(null);

  const token = () => window.sessionStorage.getItem(UNIVERSITY_SESSION_KEY) ?? "";

  const reload = useCallback(async () => {
    try {
      setData(await listStaff(token()));
      setLoadError("");
    } catch (failure) {
      setLoadError(errorMessage(failure));
    }
  }, []);

  useEffect(() => {
    if (canManageStaff) void reload();
  }, [canManageStaff, reload]);

  useEffect(() => {
    if (created) linkRef.current?.focus();
  }, [created]);

  async function run(key: string, action: () => Promise<string>) {
    setBusy(key);
    setActionError("");
    setNotice("");
    try {
      const message = await action();
      await reload();
      setNotice(message);
    } catch (failure) {
      setActionError(errorMessage(failure));
    } finally {
      setBusy("");
    }
  }

  async function submitInvite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setEmailError("");
    setCreated(null);
    setCopied(false);
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setEmailError("Enter a valid email address.");
      return;
    }
    setBusy("invite");
    setActionError("");
    setNotice("");
    try {
      const result = await inviteStaff(email.trim(), role, token());
      setCreated(result);
      setEmail("");
      await reload();
    } catch (failure) {
      if (failure instanceof ApiError && failure.fields?.email) setEmailError(failure.fields.email);
      else setActionError(errorMessage(failure));
    } finally {
      setBusy("");
    }
  }

  async function copyLink() {
    if (!created) return;
    try {
      await navigator.clipboard.writeText(created.invite_url);
      setCopied(true);
    } catch {
      linkRef.current?.select();
      setCopied(false);
    }
  }

  if (!canManageStaff) {
    return (
      <div className="content-wrap">
        <div className="page-heading">
          <div>
            <p className="eyebrow">University</p>
            <h1>Staff</h1>
          </div>
        </div>
        <div className="error-panel" role="alert">
          Only university owners can manage staff. Ask an owner if you need a different role.
        </div>
      </div>
    );
  }

  const owners = data?.members.filter((member) => member.role === "owner").length ?? 0;

  return (
    <div className="content-wrap">
      <div className="page-heading">
        <div>
          <p className="eyebrow">University</p>
          <h1>Staff</h1>
          <p className="page-lede">Invite colleagues, choose what they can do and remove access when they leave.</p>
        </div>
      </div>

      <div aria-live="polite" role="status">
        {notice && <div className="notice">{notice}</div>}
      </div>
      {actionError && (
        <div className="error-panel" role="alert">
          {actionError}
        </div>
      )}

      <section aria-labelledby="invite-title" className="form-panel">
        <div className="section-heading">
          <div>
            <p className="eyebrow">New colleague</p>
            <h2 id="invite-title">Invite someone</h2>
          </div>
        </div>
        <form className="record-form" noValidate onSubmit={submitInvite}>
          <div className="field-label">
            <label htmlFor="invite-email">Email address</label>
            <input
              aria-describedby={emailError ? "invite-email-error" : undefined}
              aria-invalid={Boolean(emailError)}
              autoComplete="off"
              id="invite-email"
              maxLength={320}
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
            {emailError && (
              <span className="field-error" id="invite-email-error">
                {emailError}
              </span>
            )}
          </div>
          <div className="field-label">
            <label htmlFor="invite-role">Role</label>
            <select aria-describedby="invite-role-help" id="invite-role" onChange={(event) => setRole(event.target.value as StaffRole)} value={role}>
              <option value="viewer">Viewer</option>
              <option value="editor">Editor</option>
              <option value="owner">Owner</option>
            </select>
            <span className="field-hint" id="invite-role-help">
              {ROLE_HELP[role]}
            </span>
          </div>
          <div className="form-actions">
            <button className="button button-primary" disabled={busy === "invite"} type="submit">
              {busy === "invite" ? "Creating…" : "Create invitation"}
            </button>
          </div>
        </form>

        {created && (
          <div className="staff-invite-link" role="region" aria-labelledby="invite-link-title">
            <h3 id="invite-link-title">Invitation for {created.invitation.email}</h3>
            <p className="field-hint">
              {created.email_queued ? "An email with this link is on its way. " : "Email is not configured, so send this link yourself. "}
              The link is shown only once and expires on {formatDate(created.invitation.expires_at)}.
            </p>
            <div className="staff-invite-copy">
              <label className="visually-hidden" htmlFor="invite-link">
                Invitation link
              </label>
              <input id="invite-link" onFocus={(event) => event.currentTarget.select()} readOnly ref={linkRef} value={created.invite_url} />
              <button className="button" onClick={() => void copyLink()} type="button">
                {copied ? "Copied" : "Copy link"}
              </button>
            </div>
          </div>
        )}
      </section>

      {loadError ? (
        <div className="error-panel" role="alert">
          {loadError}{" "}
          <button className="text-button" onClick={() => void reload()} type="button">
            Try again
          </button>
        </div>
      ) : !data ? (
        <div aria-live="polite" className="loading-panel">
          Loading staff…
        </div>
      ) : (
        <>
          <section aria-labelledby="members-title" className="table-panel">
            <h2 className="visually-hidden" id="members-title">
              Members
            </h2>
            <div className="table-scroll">
              <table>
                <caption className="visually-hidden">University members and their roles</caption>
                <thead>
                  <tr>
                    <th scope="col">Member</th>
                    <th scope="col">Role</th>
                    <th className="staff-joined" scope="col">Joined</th>
                    <th scope="col">
                      <span className="visually-hidden">Actions</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.members.map((member) => {
                    const lastOwner = member.role === "owner" && owners <= 1;
                    return (
                      <tr key={member.user_id}>
                        <td className="primary-cell">
                          {member.email}
                          {member.is_you && <span className="table-sub">You</span>}
                          {!member.active && <span className="table-sub">Account disabled</span>}
                        </td>
                        <td>
                          <label className="visually-hidden" htmlFor={`role-${member.user_id}`}>
                            Role for {member.email}
                          </label>
                          <select
                            className="staff-role-select"
                            disabled={Boolean(busy) || lastOwner}
                            id={`role-${member.user_id}`}
                            onChange={(event) => {
                              const next = event.target.value as StaffRole;
                              if (member.is_you && next !== "owner" && !window.confirm("You will lose staff management. Continue?")) return;
                              void run(`role-${member.user_id}`, async () => {
                                await changeStaffRole(member.user_id, next, token());
                                if (member.is_you) window.location.assign("/university");
                                return `${member.email} is now ${roleLabel(next).toLowerCase()}.`;
                              });
                            }}
                            title={lastOwner ? "A university needs at least one owner" : undefined}
                            value={member.role}
                          >
                            <option value="viewer">Viewer</option>
                            <option value="editor">Editor</option>
                            <option value="owner">Owner</option>
                          </select>
                        </td>
                        <td className="staff-joined">{formatDate(member.joined_at)}</td>
                        <td className="row-actions">
                          {!lastOwner && (
                            <button
                              aria-label={`Remove ${member.email}`}
                              className="text-button"
                              disabled={Boolean(busy)}
                              onClick={() => {
                                const question = member.is_you
                                  ? "Remove your own access to this university? You will be signed out."
                                  : `Remove ${member.email}? They are signed out at once. Their account and the work they did stay.`;
                                if (!window.confirm(question)) return;
                                void run(`remove-${member.user_id}`, async () => {
                                  await removeStaffMember(member.user_id, token());
                                  if (member.is_you) window.location.assign("/university/login");
                                  return `${member.email} no longer has access.`;
                                });
                              }}
                              type="button"
                            >
                              Remove
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {owners <= 1 && <p className="field-hint staff-footnote">The only owner cannot be removed or demoted. Make someone else an owner first.</p>}
          </section>

          <section aria-labelledby="pending-title" className="table-panel staff-pending">
            <div className="section-heading staff-pending-head">
              <h2 id="pending-title">Pending invitations</h2>
            </div>
            {data.invitations.length === 0 ? (
              <p className="field-hint staff-footnote">No pending invitations.</p>
            ) : (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Email</th>
                      <th scope="col">Role</th>
                      <th scope="col">Expires</th>
                      <th scope="col">
                        <span className="visually-hidden">Actions</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.invitations.map((invitation) => (
                      <tr key={invitation.id}>
                        <td className="primary-cell">
                          {invitation.email}
                          {invitation.invited_by && <span className="table-sub">Invited by {invitation.invited_by}</span>}
                        </td>
                        <td>{roleLabel(invitation.role)}</td>
                        <td>{formatDate(invitation.expires_at)}</td>
                        <td className="row-actions">
                          <button
                            aria-label={`Revoke the invitation for ${invitation.email}`}
                            className="text-button"
                            disabled={Boolean(busy)}
                            onClick={() => {
                              if (!window.confirm(`Revoke the invitation for ${invitation.email}? The link stops working.`)) return;
                              void run(`revoke-${invitation.id}`, async () => {
                                await revokeStaffInvitation(invitation.id, token());
                                return `The invitation for ${invitation.email} was revoked.`;
                              });
                            }}
                            type="button"
                          >
                            Revoke
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}

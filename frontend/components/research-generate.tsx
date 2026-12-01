"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  deleteDownload,
  downloadGeneratedFile,
  errorMessage,
  generateBook,
  getBookPreview,
  listDownloads,
  SESSION_KEY,
} from "../lib/admin-api";
import type { BookPreview, Conference, GeneratedDownload } from "../lib/admin-api";
import { useUniversityIdentity } from "../lib/university-identity";
import styles from "./poster-generate.module.css";

function formatSize(bytes: number): string {
  return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/** Creates the Research Paper Book PDF on the server and lists the saved files. */
export function ResearchGenerate({ conference, conferenceId }: { conference: Conference; conferenceId: string }) {
  const { canEdit } = useUniversityIdentity();
  const [book, setBook] = useState<BookPreview | null>(null);
  const [downloads, setDownloads] = useState<GeneratedDownload[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState<{ text: string; tone: "ok" | "error"; notes?: string[] } | null>(null);
  const [includeFront, setIncludeFront] = useState(true);
  const [includeCovers, setIncludeCovers] = useState(true);
  const [stamp, setStamp] = useState(false);
  const [reload, setReload] = useState(0);

  const base = `/university/conferences/${encodeURIComponent(conferenceId)}/books/research-paper`;

  const refresh = useCallback(async () => {
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token) return;
    try {
      setDownloads(await listDownloads(conferenceId, token, "research-paper"));
    } catch (failure) {
      setMessage({ text: `The saved PDFs could not be listed. ${errorMessage(failure)}`, tone: "error" });
    }
  }, [conferenceId]);

  useEffect(() => {
    let active = true;
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token) {
      setError("Your university session is unavailable. Sign in again.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    getBookPreview(conferenceId, "research-paper", token)
      .then((result) => active && setBook(result))
      .catch((failure: unknown) => active && setError(errorMessage(failure)))
      .finally(() => active && setLoading(false));
    void refresh();
    return () => {
      active = false;
    };
  }, [conferenceId, reload, refresh]);

  const create = async () => {
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token || busy) return;
    setBusy("generate");
    setMessage(null);
    try {
      const created = await generateBook(
        conferenceId,
        "research-paper",
        { include_front_matter: includeFront, include_covers: includeCovers, stamp_page_numbers: stamp },
        token,
      );
      setMessage({ text: `PDF created: ${created.page_count} pages, ${formatSize(created.size_bytes)}.`, tone: "ok", notes: created.warnings ?? [] });
      await refresh();
    } catch (failure) {
      setMessage({ text: errorMessage(failure), tone: "error" });
    } finally {
      setBusy("");
    }
  };

  const save = async (item: GeneratedDownload) => {
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token || busy) return;
    setBusy(item.id);
    try {
      const url = URL.createObjectURL(await downloadGeneratedFile(conferenceId, item.id, token));
      const link = document.createElement("a");
      link.href = url;
      link.download = item.filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1500);
    } catch (failure) {
      setMessage({ text: errorMessage(failure), tone: "error" });
    } finally {
      setBusy("");
    }
  };

  const remove = async (item: GeneratedDownload) => {
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token || busy || !window.confirm(`Delete ${item.filename}? This cannot be undone.`)) return;
    setBusy(item.id);
    try {
      await deleteDownload(conferenceId, item.id, token);
      await refresh();
    } catch (failure) {
      setMessage({ text: errorMessage(failure), tone: "error" });
    } finally {
      setBusy("");
    }
  };

  if (loading) return <p className={styles.state} role="status">Loading the book…</p>;
  if (error) {
    return (
      <div className={styles.state} role="alert">
        <p>{error}</p>
        <button className={styles.btn} onClick={() => setReload((value) => value + 1)} type="button">
          Try again
        </button>
      </div>
    );
  }
  const papers = book?.papers ?? [];
  if (papers.length === 0) {
    return (
      <div className={styles.state} role="status">
        <p>This Research Paper Book has no papers yet, so there is nothing to generate.</p>
        <Link className={styles.btn} href={base}>
          Upload papers
        </Link>
      </div>
    );
  }
  const pdfCount = papers.filter((paper) => paper.content_type === "application/pdf").length;

  return (
    <div className={styles.wrap}>
      <p className={styles.lede}>
        Create the finished proceedings of {conference.title} as an A4 PDF. Papers uploaded as PDF keep their original pages; Word papers are typeset from their
        extracted text with your saved formatting. The contents page lists each paper’s real starting page.
      </p>

      <section className={styles.stats} aria-label="Book summary">
        <div>
          <b>{papers.length}</b>
          <span>Papers</span>
        </div>
        <div>
          <b>{pdfCount}</b>
          <span>Kept as original PDF</span>
        </div>
        <div>
          <b>{papers.length - pdfCount}</b>
          <span>Typeset from Word</span>
        </div>
        <div>
          <b>A4</b>
          <span>Page size</span>
        </div>
      </section>

      <section className={styles.server} aria-labelledby="research-pdf-title">
        <div className={styles.serverHead}>
          <div>
            <h2 id="research-pdf-title">Create the PDF</h2>
            <p className={styles.hint}>The file is stored on the server, recorded in History, and available to everyone in your university. The newest 10 files are kept.</p>
          </div>
          {canEdit ? (
            <button className={`${styles.btn} ${styles.primary}`} disabled={Boolean(busy)} onClick={() => void create()} type="button">
              {busy === "generate" ? "Creating PDF…" : "Create PDF"}
            </button>
          ) : (
            <span className={styles.hint}>Only the university owner can create a PDF.</span>
          )}
        </div>
        <div className={styles.serverOptions}>
          <label className={styles.toggle}>
            <input checked={includeFront} onChange={(event) => setIncludeFront(event.target.checked)} type="checkbox" />
            Include front matter
          </label>
          <label className={styles.toggle}>
            <input checked={includeCovers} onChange={(event) => setIncludeCovers(event.target.checked)} type="checkbox" />
            Include front and back cover
          </label>
          <label className={styles.toggle} title="Leave off if your papers already carry their own page numbers">
            <input checked={stamp} onChange={(event) => setStamp(event.target.checked)} type="checkbox" />
            Print the book’s page number on original PDF pages
          </label>
        </div>
        {message && (
          <div className={message.tone === "error" ? styles.errorBox : styles.okBox} role={message.tone === "error" ? "alert" : "status"}>
            <p style={{ margin: 0 }}>{message.text}</p>
            {message.notes?.map((note) => (
              <p key={note} style={{ margin: "6px 0 0" }}>
                {note}
              </p>
            ))}
          </div>
        )}
        {downloads.length === 0 ? (
          <p className={styles.hint}>No PDF has been created yet.</p>
        ) : (
          <ul className={styles.files}>
            {downloads.map((item) => (
              <li key={item.id}>
                <div>
                  <b>{item.filename}</b>
                  <small>
                    {item.page_count} pages · {formatSize(item.size_bytes)} · {item.created_at ? new Date(item.created_at).toLocaleString() : "date unknown"}
                    {item.created_by ? ` · ${item.created_by}` : ""}
                  </small>
                </div>
                <div className={styles.fileActions}>
                  <button className={styles.btn} disabled={Boolean(busy)} onClick={() => void save(item)} type="button">
                    {busy === item.id ? "Working…" : "Download"}
                  </button>
                  {canEdit && (
                    <button className={styles.btn} disabled={Boolean(busy)} onClick={() => void remove(item)} type="button">
                      Delete
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <p className={styles.hint}>
        Check the result first in the <Link href={`${base}/preview`}>preview</Link>. Page numbers in the contents count from the first paper page.
      </p>
    </div>
  );
}

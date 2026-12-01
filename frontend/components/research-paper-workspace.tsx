"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import type { ChangeEvent, DragEvent, KeyboardEvent } from "react";
import {
  deleteResearchPaper,
  errorMessage,
  listResearchPapers,
  processUploadedPaper,
  replaceResearchPaper,
  retryPaperExtraction,
  savePaperOrder,
  SESSION_KEY,
  uploadResearchPaper,
} from "../lib/admin-api";
import type { Conference, ResearchPaper } from "../lib/admin-api";
import { useModalFocus } from "../lib/use-modal-focus";
import { useUniversityIdentity } from "../lib/university-identity";

type PendingUpload = {
  id: string;
  file: File;
  status: "uploading" | "processing" | "failed";
  error?: string;
};

type Props = {
  conference: Conference;
  conferenceId: string;
};

function displayTitle(paper: ResearchPaper): string {
  const title = paper.reviewed_metadata?.title ?? paper.extracted_metadata?.title;
  if (title?.trim()) return title;
  return paper.original_filename.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
}

function metadataFor(paper: ResearchPaper) {
  return paper.reviewed_metadata ?? paper.extracted_metadata;
}

export function ResearchPaperWorkspace({ conference, conferenceId }: Props) {
  const [papers, setPapers] = useState<ResearchPaper[]>([]);
  const { canEdit, canDelete } = useUniversityIdentity();
  const [pending, setPending] = useState<PendingUpload[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [listError, setListError] = useState("");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [previewEmpty, setPreviewEmpty] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [previewPaper, setPreviewPaper] = useState<ResearchPaper | null>(null);
  const [deletePaper, setDeletePaper] = useState<ResearchPaper | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [replacePaper, setReplacePaper] = useState<ResearchPaper | null>(null);
  const [replacing, setReplacing] = useState(false);
  const [replaceError, setReplaceError] = useState("");
  const [insertAfterPaper, setInsertAfterPaper] = useState<ResearchPaper | null>(null);
  const [inserting, setInserting] = useState(false);
  const [insertError, setInsertError] = useState("");
  const [reordering, setReordering] = useState(false);
  const [notice, setNotice] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const replaceInputRef = useRef<HTMLInputElement>(null);
  const insertInputRef = useRef<HTMLInputElement>(null);
  const draggedPaperId = useRef<string | null>(null);

  const showNotice = useCallback((message: string) => {
    setNotice(message);
    window.setTimeout(() => setNotice(""), 3500);
  }, []);

  const loadPapers = useCallback(async () => {
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token) {
      setLoadError("Your university session is unavailable. Sign in again to continue.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError("");
    try {
      setPapers(await listResearchPapers(conferenceId, token));
    } catch (error: unknown) {
      setLoadError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [conferenceId]);

  useEffect(() => {
    void loadPapers();
  }, [loadPapers]);

  useModalFocus(Boolean(uploadOpen || previewPaper || deletePaper || replacePaper || insertAfterPaper));

  useEffect(() => {
    if (!uploadOpen && !previewPaper && !deletePaper && !replacePaper && !insertAfterPaper) return;
    const closeOnEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape" && !deleting && !replacing && !inserting) {
        setUploadOpen(false);
        setPreviewPaper(null);
        setDeletePaper(null);
        setReplacePaper(null);
        setInsertAfterPaper(null);
      }
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [deletePaper, deleting, insertAfterPaper, inserting, previewPaper, replacePaper, replacing, uploadOpen]);

  const processUpload = async (entry: PendingUpload) => {
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token) {
      setPending((current) =>
        current.map((item) =>
          item.id === entry.id
            ? { ...item, status: "failed", error: "Your session has expired. Sign in again." }
            : item,
        ),
      );
      return;
    }

    setPending((current) =>
      current.map((item) =>
        item.id === entry.id ? { ...item, status: "uploading", error: undefined } : item,
      ),
    );

    let uploaded: ResearchPaper;
    try {
      uploaded = await uploadResearchPaper(conferenceId, entry.file, token);
    } catch (error: unknown) {
      setPending((current) =>
        current.map((item) =>
          item.id === entry.id ? { ...item, status: "failed", error: errorMessage(error) } : item,
        ),
      );
      return;
    }

    setPapers((current) => [...current.filter((item) => item.id !== uploaded.id), uploaded]);
    if (uploaded.duplicate_of) {
      showNotice(
        `“${entry.file.name}” is identical to “${uploaded.duplicate_of.original_filename}”, which is already in this book. Delete one copy if it was uploaded twice by mistake.`,
      );
    }
    setPending((current) =>
      current.map((item) =>
        item.id === entry.id ? { ...item, status: "processing", error: undefined } : item,
      ),
    );

    try {
      const processed = await processUploadedPaper(conferenceId, uploaded.id, token);
      setPapers((current) => current.map((item) => (item.id === processed.id ? processed : item)));
    } catch (error: unknown) {
      setListError(errorMessage(error));
    } finally {
      setPending((current) => current.filter((item) => item.id !== entry.id));
    }
  };

  const acceptFiles = async (files: FileList | File[]) => {
    const entries = Array.from(files).map((file) => ({
      id: crypto.randomUUID(),
      file,
      status: "uploading" as const,
    }));
    if (entries.length === 0) return;
    setPending((current) => [...current, ...entries]);
    for (const entry of entries) await processUpload(entry);
  };

  const onFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    if (event.target.files) void acceptFiles(event.target.files);
    event.target.value = "";
  };

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    void acceptFiles(event.dataTransfer.files);
  };

  const removePaper = async () => {
    if (!deletePaper) return;
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token) {
      setListError("Your university session is unavailable. Sign in again to continue.");
      setDeletePaper(null);
      return;
    }
    setDeleting(true);
    setListError("");
    try {
      await deleteResearchPaper(conferenceId, deletePaper.id, token);
      setPapers((current) => current.filter((item) => item.id !== deletePaper.id));
      setDeletePaper(null);
      showNotice("Paper removed from this volume.");
    } catch (error: unknown) {
      setListError(errorMessage(error));
    } finally {
      setDeleting(false);
    }
  };

  const executeReplace = async (file: File) => {
    if (!replacePaper) return;
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token) {
      setReplaceError("Your session has expired. Sign in again.");
      return;
    }
    setReplacing(true);
    setReplaceError("");
    try {
      const updated = await replaceResearchPaper(conferenceId, replacePaper.id, file, token);
      setPapers((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setReplacePaper(null);
      showNotice(`“${file.name}” replaced successfully.`);
    } catch (error: unknown) {
      setReplaceError(errorMessage(error));
    } finally {
      setReplacing(false);
    }
  };

  const executeInsert = async (file: File) => {
    if (!insertAfterPaper) return;
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token) {
      setInsertError("Your session has expired. Sign in again.");
      return;
    }
    setInserting(true);
    setInsertError("");
    try {
      const uploaded = await uploadResearchPaper(conferenceId, file, token, {
        insertAfterId: insertAfterPaper.id,
      });
      const processed = await processUploadedPaper(conferenceId, uploaded.id, token);
      await loadPapers();
      setInsertAfterPaper(null);
      showNotice(`Paper inserted after “${displayTitle(insertAfterPaper)}”.`);
    } catch (error: unknown) {
      setInsertError(errorMessage(error));
    } finally {
      setInserting(false);
    }
  };

  const persistReorder = async (nextPapers: ResearchPaper[]) => {
    const token = window.sessionStorage.getItem(SESSION_KEY);
    if (!token) {
      showNotice("Sign in to save paper order.");
      return;
    }
    setReordering(true);
    setPapers(nextPapers);
    try {
      const ordered = await savePaperOrder(
        conferenceId,
        "research-paper",
        nextPapers.map((paper) => paper.id),
        token,
      );
      setPapers(ordered);
      showNotice("Paper order saved.");
    } catch (error: unknown) {
      showNotice(`Could not save paper order: ${errorMessage(error)}`);
      await loadPapers();
    } finally {
      setReordering(false);
    }
  };

  const movePaperStep = (paperId: string, direction: "up" | "down") => {
    const currentIndex = papers.findIndex((paper) => paper.id === paperId);
    if (currentIndex < 0) return;
    const targetIndex = direction === "up" ? currentIndex - 1 : currentIndex + 1;
    if (targetIndex < 0 || targetIndex >= papers.length) return;
    const reordered = [...papers];
    const [moved] = reordered.splice(currentIndex, 1);
    reordered.splice(targetIndex, 0, moved);
    void persistReorder(reordered);
  };

  const onDragStartItem = (paperId: string) => {
    draggedPaperId.current = paperId;
  };

  const onDropItem = (targetPaperId: string) => {
    const sourcePaperId = draggedPaperId.current;
    draggedPaperId.current = null;
    if (!sourcePaperId || sourcePaperId === targetPaperId) return;

    const fromIndex = papers.findIndex((paper) => paper.id === sourcePaperId);
    const toIndex = papers.findIndex((paper) => paper.id === targetPaperId);
    if (fromIndex < 0 || toIndex < 0 || fromIndex === toIndex) return;

    const reordered = [...papers];
    const [moved] = reordered.splice(fromIndex, 1);
    reordered.splice(toIndex, 0, moved);
    void persistReorder(reordered);
  };

  const reviewedCount = papers.filter((paper) => paper.reviewed_metadata !== null || paper.processing_status === "reviewed").length;
  const normalizedQuery = query.trim().toLowerCase();
  const filteredPapers = papers
    .map((paper, index) => ({ paper, index }))
    .filter(({ paper }) => {
      if (statusFilter && paper.processing_status !== statusFilter) return false;
      const metadata = metadataFor(paper);
      const matchesQuery =
        !normalizedQuery ||
        [displayTitle(paper), ...(metadata?.authors ?? [])]
          .some((value) => value.toLowerCase().includes(normalizedQuery));
      return matchesQuery;
    });

  const showEmptyState = previewEmpty || (!loading && !loadError && papers.length === 0);
  const noMatches = !loading && !loadError && papers.length > 0 && filteredPapers.length === 0;

  return (
    <main className="research-papers-page">
      <section className="research-paper-heading">
        <div>
          <p className="research-paper-label">{conference.title}, {conference.year}, proceedings volume</p>
          <h1>Research Papers</h1>
          <p className="research-paper-count">
            {loading ? "Loading manuscripts…" : loadError ? "" : papers.length === 0
              ? "No manuscripts yet"
              : `${papers.length} manuscript${papers.length === 1 ? "" : "s"} in this volume, ${reviewedCount} reviewed.`}
          </p>
        </div>
        {canEdit && (
          <button className="research-paper-button is-primary" onClick={() => setUploadOpen(true)} type="button">
            Upload paper
          </button>
        )}
      </section>

      <section aria-label="Filter research papers" className="research-paper-tools">
        <label className="research-paper-field">
          <span className="research-paper-label">Search</span>
          <input
            autoComplete="off"
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Title or author"
            type="search"
            value={query}
          />
        </label>
        <label className="research-paper-field">
          <span className="research-paper-label">Status</span>
          <select
            className="research-paper-select"
            onChange={(event) => setStatusFilter(event.target.value)}
            value={statusFilter}
          >
            <option value="">All statuses</option>
            <option value="reviewed">Reviewed</option>
            <option value="finalized">Finalized</option>
            <option value="needs_review">Needs review</option>
            <option value="uploaded">Uploaded</option>
            <option value="failed">Failed</option>
          </select>
        </label>
        <span className="research-paper-hint">
          Drag papers or use Move Up/Down to reorder. Page numbers and contents follow.
        </span>
        <button
          className="research-paper-button is-quiet is-small"
          onClick={() => setPreviewEmpty((current) => !current)}
          type="button"
        >
          {previewEmpty ? "Show papers" : "Preview empty state"}
        </button>
      </section>

      <section className="research-paper-list-wrap" aria-label="Conference collection">
        {listError && <p className="research-paper-error" role="alert">{listError}</p>}
        {loading ? (
          <p className="research-paper-message" role="status">Loading papers…</p>
        ) : loadError ? (
          <div className="research-paper-message" role="alert">
            <p>{loadError}</p>
            <button className="research-paper-link-button" onClick={() => void loadPapers()} type="button">
              Try loading again
            </button>
          </div>
        ) : showEmptyState ? (
          <div className="research-paper-empty">
            <p className="research-paper-label">No research papers yet</p>
            <h2>
              {canEdit
                ? "Upload the first manuscript to begin building this proceedings volume."
                : "No manuscripts have been uploaded to this proceedings volume yet."}
            </h2>
            {canEdit && (
              <>
                <p>Accepted files are DOCX and PDF. Each one becomes a single A4 page in the book.</p>
                <button
                  className="research-paper-button is-primary"
                  onClick={() => setUploadOpen(true)}
                  type="button"
                >
                  Upload paper
                </button>
              </>
            )}
          </div>
        ) : noMatches ? (
          <div className="research-paper-empty">
            <p className="research-paper-label">No matching paper</p>
            <h2>Nothing in this volume matches that search.</h2>
            <p>Try another title, author or status.</p>
          </div>
        ) : (
          <div className="research-paper-list">
            {filteredPapers.map(({ paper, index }) => (
              <PaperRecord
                key={paper.id}
                number={index + 1}
                paper={paper}
                totalCount={papers.length}
                onPreview={() => setPreviewPaper(paper)}
                onReplace={() => {
                  setReplaceError("");
                  setReplacePaper(paper);
                }}
                onInsert={() => {
                  setInsertError("");
                  setInsertAfterPaper(paper);
                }}
                onRemove={() => setDeletePaper(paper)}
                onMoveUp={() => movePaperStep(paper.id, "up")}
                onMoveDown={() => movePaperStep(paper.id, "down")}
                onDragStart={() => onDragStartItem(paper.id)}
                onDrop={() => onDropItem(paper.id)}
                canEdit={canEdit}
                canDelete={canDelete}
                conferenceId={conferenceId}
              />
            ))}
          </div>
        )}
      </section>

      {pending.length > 0 && (
        <div aria-live="polite" className="research-paper-upload-progress">
          {pending.map((item) => (
            <div className="research-paper-queue-row" key={item.id}>
              <strong>{item.file.name}</strong>
              <span className={item.status === "failed" ? "is-error" : ""}>
                {item.status === "uploading" ? "Uploading" : item.status === "processing" ? "Extracting" : item.error}
              </span>
              <div className="research-paper-progress"><i className={`is-${item.status}`} /></div>
              <div className={`research-paper-stages${item.status === "failed" ? " is-error" : ""}`}>
                <span className={item.status !== "uploading" ? "is-done" : "is-active"}>Uploaded</span>
                <span className={item.status === "processing" ? "is-active" : ""}>Extracting</span>
                <span>Extracted</span>
              </div>
              {item.status === "failed" && (
                <div className="research-paper-queue-actions">
                  <button className="research-paper-link-button" onClick={() => void processUpload(item)} type="button">
                    Retry upload
                  </button>
                  <button
                    className="research-paper-link-button"
                    onClick={() => setPending((current) => current.filter((entry) => entry.id !== item.id))}
                    type="button"
                  >
                    Remove
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {uploadOpen && (
        <div
          className="research-paper-modal"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setUploadOpen(false);
          }}
          role="presentation"
        >
          <section aria-labelledby="upload-modal-title" aria-modal="true" className="research-paper-modal-panel" role="dialog">
            <p className="research-paper-label">Research papers</p>
            <h2 id="upload-modal-title">Add manuscripts</h2>
            <p className="research-paper-modal-copy">
              Each manuscript is read automatically. You will check the extracted title, authors,
              abstract and keywords before the paper joins the book.
            </p>
            <div
              className={`research-paper-dropzone${dragging ? " is-over" : ""}`}
              onDragEnter={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragOver={(event) => event.preventDefault()}
              onDragLeave={(event) => {
                if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
              }}
              onDrop={onDrop}
            >
              <h3>Drop document here</h3>
              <p>DOCX or PDF, up to 20 MB each</p>
              <input
                ref={inputRef}
                accept=".pdf,.docx"
                hidden
                multiple
                onChange={onFileChange}
                type="file"
              />
              <button className="research-paper-button" onClick={() => inputRef.current?.click()} type="button">
                Browse files
              </button>
            </div>
            <div className="research-paper-modal-queue">
              {pending.map((item) => (
                <div className="research-paper-queue-row" key={item.id}>
                  <strong>{item.file.name}</strong>
                  <span className={item.status === "failed" ? "is-error" : ""}>
                    {item.status === "uploading" ? "Uploading" : item.status === "processing" ? "Extracting" : "Not added"}
                  </span>
                  {item.error && <p className="research-paper-queue-error">{item.error}</p>}
                  <div className="research-paper-progress"><i className={`is-${item.status}`} /></div>
                  <div className={`research-paper-stages${item.status === "failed" ? " is-error" : ""}`}>
                    <span className={item.status !== "uploading" ? "is-done" : "is-active"}>Uploaded</span>
                    <span className={item.status === "processing" ? "is-active" : ""}>Extracting</span>
                    <span>Extracted</span>
                  </div>
                  {item.status === "failed" && (
                    <div className="research-paper-queue-actions">
                      <button className="research-paper-link-button" onClick={() => void processUpload(item)} type="button">
                        Retry upload
                      </button>
                      <button
                        className="research-paper-link-button"
                        onClick={() => setPending((current) => current.filter((entry) => entry.id !== item.id))}
                        type="button"
                      >
                        Remove
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
            <div className="research-paper-modal-actions">
              <button className="research-paper-button" onClick={() => setUploadOpen(false)} type="button">
                Done
              </button>
            </div>
          </section>
        </div>
      )}

      {replacePaper && (
        <div
          className="research-paper-modal"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !replacing) setReplacePaper(null);
          }}
          role="presentation"
        >
          <section aria-labelledby="replace-modal-title" aria-modal="true" className="research-paper-modal-panel" role="dialog">
            <p className="research-paper-label">Replace paper file</p>
            <h2 id="replace-modal-title">Replace “{displayTitle(replacePaper)}”</h2>
            <p className="research-paper-modal-copy">
              Choose a replacement DOCX or PDF file (up to 20 MB). The position and numbering of this paper
              will remain unchanged, and metadata extraction will run on the new file.
            </p>
            {replaceError && <p className="research-paper-error" role="alert">{replaceError}</p>}
            <div className="research-paper-dropzone">
              <h3>Select replacement document</h3>
              <p>DOCX or PDF up to 20 MB</p>
              <input
                ref={replaceInputRef}
                accept=".pdf,.docx"
                hidden
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) void executeReplace(file);
                  event.target.value = "";
                }}
                type="file"
              />
              <button
                className="research-paper-button is-primary"
                disabled={replacing}
                onClick={() => replaceInputRef.current?.click()}
                type="button"
              >
                {replacing ? "Replacing & Extracting…" : "Browse replacement file"}
              </button>
            </div>
            <div className="research-paper-modal-actions">
              <button
                className="research-paper-button"
                disabled={replacing}
                onClick={() => setReplacePaper(null)}
                type="button"
              >
                Cancel
              </button>
            </div>
          </section>
        </div>
      )}

      {insertAfterPaper && (
        <div
          className="research-paper-modal"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !inserting) setInsertAfterPaper(null);
          }}
          role="presentation"
        >
          <section aria-labelledby="insert-modal-title" aria-modal="true" className="research-paper-modal-panel" role="dialog">
            <p className="research-paper-label">Insert manuscript</p>
            <h2 id="insert-modal-title">Insert after Paper {String(papers.findIndex((p) => p.id === insertAfterPaper.id) + 1).padStart(2, "0")}</h2>
            <p className="research-paper-modal-copy">
              The uploaded file will be inserted directly after “{displayTitle(insertAfterPaper)}”.
              All subsequent papers and page numbers will shift automatically.
            </p>
            {insertError && <p className="research-paper-error" role="alert">{insertError}</p>}
            <div className="research-paper-dropzone">
              <h3>Select manuscript to insert</h3>
              <p>DOCX or PDF up to 20 MB</p>
              <input
                ref={insertInputRef}
                accept=".pdf,.docx"
                hidden
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) void executeInsert(file);
                  event.target.value = "";
                }}
                type="file"
              />
              <button
                className="research-paper-button is-primary"
                disabled={inserting}
                onClick={() => insertInputRef.current?.click()}
                type="button"
              >
                {inserting ? "Uploading & Extracting…" : "Browse file to insert"}
              </button>
            </div>
            <div className="research-paper-modal-actions">
              <button
                className="research-paper-button"
                disabled={inserting}
                onClick={() => setInsertAfterPaper(null)}
                type="button"
              >
                Cancel
              </button>
            </div>
          </section>
        </div>
      )}

      {deletePaper && (
        <div
          className="research-paper-modal"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !deleting) setDeletePaper(null);
          }}
          role="presentation"
        >
          <section aria-labelledby="delete-modal-title" aria-modal="true" className="research-paper-modal-panel is-delete" role="dialog">
            <p className="research-paper-label">Remove from this volume</p>
            <h2 id="delete-modal-title">Remove paper {String(papers.findIndex((paper) => paper.id === deletePaper.id) + 1).padStart(2, "0")}?</h2>
            <p>
              “{displayTitle(deletePaper)}” and its uploaded file will be permanently removed.
              This cannot be undone.
            </p>
            <div className="research-paper-modal-actions">
              <button className="research-paper-button" disabled={deleting} onClick={() => setDeletePaper(null)} type="button">
                Keep paper
              </button>
              <button className="research-paper-button is-primary" disabled={deleting} onClick={() => void removePaper()} type="button">
                {deleting ? "Removing…" : "Remove paper"}
              </button>
            </div>
          </section>
        </div>
      )}

      {previewPaper && (
        <div
          className="research-paper-modal"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setPreviewPaper(null);
          }}
          role="presentation"
        >
          <section aria-labelledby="page-preview-title" aria-modal="true" className="research-paper-modal-panel is-preview" role="dialog">
            <div className="research-paper-preview-heading">
              <div>
                <p className="research-paper-label">Paper {String(papers.findIndex((paper) => paper.id === previewPaper.id) + 1).padStart(2, "0")}, one-page entry</p>
                <h2 id="page-preview-title">{displayTitle(previewPaper)}</h2>
              </div>
              <button aria-label="Close preview" className="research-paper-icon-button" onClick={() => setPreviewPaper(null)} type="button">
                ×
              </button>
            </div>
            <PaperPagePreview paper={previewPaper} conference={conference} />
          </section>
        </div>
      )}

      {notice && <div className="research-paper-toast" role="status">{notice}</div>}
    </main>
  );
}

type PaperRecordProps = {
  paper: ResearchPaper;
  number: number;
  totalCount: number;
  conferenceId: string;
  onPreview: () => void;
  onReplace: () => void;
  onInsert: () => void;
  onRemove: () => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onDragStart: () => void;
  onDrop: () => void;
  canEdit: boolean;
  canDelete: boolean;
};

function PaperRecord({
  paper,
  number,
  totalCount,
  conferenceId,
  onPreview,
  onReplace,
  onInsert,
  onRemove,
  onMoveUp,
  onMoveDown,
  onDragStart,
  onDrop,
  canEdit,
  canDelete,
}: PaperRecordProps) {
  const metadata = metadataFor(paper);
  const authors = metadata?.authors.length ? metadata.authors.join(", ") : "Authors not yet extracted";
  const affiliations = metadata?.affiliations.length
    ? `${metadata.affiliations[0]}${metadata.affiliations.length > 1 ? ` and ${metadata.affiliations.length - 1} more` : ""}`
    : "Affiliations not yet extracted";
  const abstractState = paper.processing_status === "uploaded" || paper.processing_status === "processing"
    ? "Pending"
    : paper.extraction_error
      ? "Check"
      : metadata?.abstract?.trim()
        ? "Available"
        : "Missing";
  const keywords = metadata ? String(metadata.keywords.length) : "—";
  const isFirst = number === 1;
  const isLast = number === totalCount;

  return (
    <article
      className="research-paper-row"
      draggable={canEdit}
      onDragOver={(event) => {
        if (canEdit) event.preventDefault();
      }}
      onDragStart={() => {
        if (canEdit) onDragStart();
      }}
      onDrop={(event) => {
        if (canEdit) {
          event.preventDefault();
          onDrop();
        }
      }}
    >
      <span
        aria-hidden="true"
        className="research-paper-grip"
        style={{ cursor: canEdit ? "grab" : "default" }}
        title="Drag to reorder"
      >
        <GripIcon />
      </span>
      <span className="research-paper-number">{String(number).padStart(2, "0")}</span>
      <div className="research-paper-record-main">
        <h2>{displayTitle(paper)}</h2>
        <p className={`research-paper-authors${metadata?.authors.length ? "" : " is-missing"}`}>{authors}</p>
        <p className="research-paper-affiliations">{affiliations}</p>
        <div className="research-paper-actions">
          <Link
            href={`/university/conferences/${encodeURIComponent(conferenceId)}/books/research-paper/papers/${encodeURIComponent(paper.id)}/review`}
          >
            Open
          </Link>
          {canEdit && (
            <>
              {!isFirst && <button onClick={onMoveUp} type="button">Move up</button>}
              {!isLast && <button onClick={onMoveDown} type="button">Move down</button>}
              <button onClick={onReplace} type="button">Replace</button>
              <button onClick={onInsert} type="button">Insert after</button>
              {canDelete && <button onClick={onRemove} type="button">Delete</button>}
            </>
          )}
        </div>
      </div>
      <div className="research-paper-meta">
        <div><span className="research-paper-label">Abstract</span><b className={abstractState === "Check" || abstractState === "Missing" ? "is-warn" : ""}>{abstractState}</b></div>
        <div><span className="research-paper-label">Keywords</span><b>{keywords}</b></div>
        <div><span className="research-paper-label">Page</span><b>{String(number).padStart(2, "0")}</b></div>
        <div><span className="research-paper-label">Status</span><b>{paper.processing_status.replace("_", " ")}</b></div>
      </div>
      {/* The miniature page is a picture; the transparent button over it is what assistive tech sees. */}
      <div className="research-paper-thumb">
        <span aria-hidden="true">
          <PaperPagePreview paper={paper} />
        </span>
        <button aria-label={`Preview page ${number}`} className="research-paper-thumb-hit" onClick={onPreview} type="button" />
      </div>

      {paper.extraction_error && (
        <p className={`research-paper-extraction-note${paper.extraction_status === "failed" ? " is-error" : ""}`} role="status">
          {paper.extraction_error}
        </p>
      )}
    </article>
  );
}

function GripIcon() {
  return (
    <svg aria-hidden="true" className="research-paper-grip-icon" viewBox="0 0 16 16">
      <circle cx="5" cy="3" r="1" />
      <circle cx="11" cy="3" r="1" />
      <circle cx="5" cy="8" r="1" />
      <circle cx="11" cy="8" r="1" />
      <circle cx="5" cy="13" r="1" />
      <circle cx="11" cy="13" r="1" />
    </svg>
  );
}

function PaperPagePreview({ paper, conference }: { paper: ResearchPaper; conference?: Conference }) {
  const metadata = metadataFor(paper);
  const title = displayTitle(paper);
  return (
    <span className="research-paper-page-preview">
      <span className="research-paper-page-header">
        <b>{conference?.title ?? "Proceedings"}</b>
        {metadata?.affiliations[0] && <span>{metadata.affiliations[0]}</span>}
      </span>
      <strong>{title}</strong>
      {metadata?.authors.length ? <span className="research-paper-page-authors">{metadata.authors.join(", ")}</span> : null}
      {metadata?.abstract && <span className="research-paper-page-abstract">{metadata.abstract}</span>}
      {metadata?.keywords.length ? <span className="research-paper-page-keywords">Keywords: {metadata.keywords.join(", ")}</span> : null}
      <span className="research-paper-page-number">— 001</span>
    </span>
  );
}

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { apiRequest, solspireProjectFiles } from "../../canonical";

type ProjectFile = {
  id: string;
  project_id: string;
  name: string;
  size?: number;
  mime_type?: string;
  created_at?: number;
  updated_at?: number;
};
type FileDetail = ProjectFile & { content: string };
type UploadResult = {
  ok: boolean;
  file: ProjectFile;
  knowledge_ingestion?: { status: "complete" | "failed"; note_id?: string | number | null };
  message?: string;
};

function formatBytes(value = 0): string {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

export function FilesWorkspace({ projectId, projectName }: { projectId: string | null; projectName: string }) {
  const [files, setFiles] = useState<ProjectFile[]>([]);
  const [selected, setSelected] = useState<FileDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const base = projectId ? solspireProjectFiles(projectId) : null;

  const refresh = useCallback(async () => {
    if (!base) { setFiles([]); setSelected(null); return; }
    setLoading(true);
    setError(null);
    try {
      const result = await apiRequest<{ files?: ProjectFile[] }>(base);
      setFiles(Array.isArray(result?.files) ? result.files : []);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load project files.");
    } finally { setLoading(false); }
  }, [base]);

  useEffect(() => { void refresh(); }, [refresh]);

  const visibleFiles = useMemo(() => files.filter((file) =>
    file.name.toLowerCase().includes(query.trim().toLowerCase())
  ), [files, query]);

  const inspect = async (file: ProjectFile) => {
    if (!projectId) return;
    setError(null); setNotice(null);
    try {
      const detail = await apiRequest<FileDetail>(`${base}/${encodeURIComponent(file.id)}`);
      if (detail.project_id !== projectId) throw new Error("The server returned a file outside the active project.");
      setSelected(detail);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not open this file.");
      setSelected(null);
    }
  };

  const upload = async (file?: File) => {
    if (!file || !projectId || !base) return;
    setUploading(true); setError(null); setNotice(null);
    try {
      const body = new FormData();
      body.append("file", file);
      const result = await apiRequest<UploadResult>(`${base}/upload`, { method: "POST", body });
      if (!result?.ok || !result.file || result.file.project_id !== projectId) {
        throw new Error("Upload response did not confirm a file stored in the active project.");
      }
      await refresh();
      setSelected(await apiRequest<FileDetail>(`${base}/${encodeURIComponent(result.file.id)}`));
      const ingestion = result.knowledge_ingestion;
      setNotice(ingestion?.status === "complete" && ingestion.note_id != null
        ? `File saved. Knowledge OS ingestion confirmed (note ${ingestion.note_id}).`
        : "File saved to this project. Knowledge OS ingestion failed; the file remains available here.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Upload failed.");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  if (!projectId) return <section className="files-workspace"><p className="eyebrow">Files</p><h2>Select a project</h2><p className="muted">Choose a project before browsing or uploading files.</p></section>;

  return (
    <section className="files-workspace" data-testid="files-workspace">
      <header className="files-head">
        <div><p className="eyebrow">Project files</p><h2>{projectName || "Current project"}</h2><p className="muted">Stored in the canonical project file store · scoped to this project</p></div>
        <div className="files-actions">
          <button type="button" className="ghost" onClick={() => void refresh()} disabled={loading}>Refresh</button>
          <button type="button" onClick={() => inputRef.current?.click()} disabled={uploading} data-testid="files-upload-trigger">{uploading ? "Uploading…" : "Upload file"}</button>
          <input ref={inputRef} type="file" hidden onChange={(event) => void upload(event.target.files?.[0])} data-testid="files-upload-input" />
        </div>
      </header>
      {notice ? <p className="files-notice" role="status" data-testid="files-upload-status">{notice}</p> : null}
      {error ? <p className="error files-error" role="alert">{error}</p> : null}
      <div className="files-layout">
        <div className="files-list-panel">
          <label className="files-search"><span className="eyebrow">Find a file</span><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search this project…" /></label>
          <div className="files-list" aria-live="polite">
            {loading ? <p className="muted">Loading project files…</p> : visibleFiles.length === 0 ? <p className="muted">{files.length ? "No files match this search." : "No files in this project yet."}</p> : visibleFiles.map((file) => (
              <button type="button" key={file.id} className={selected?.id === file.id ? "file-row is-selected" : "file-row"} onClick={() => void inspect(file)} data-testid={`file-row-${file.id}`}>
                <span className="file-icon" aria-hidden>▤</span><span className="file-row-main"><strong>{file.name}</strong><small>{file.mime_type || "Document"} · {formatBytes(file.size)}</small></span><span className="file-chevron">›</span>
              </button>
            ))}
          </div>
          <p className="files-count">{visibleFiles.length} of {files.length} files</p>
        </div>
        <div className="files-preview-panel">
          {selected ? <>
            <div className="files-preview-head"><div><p className="eyebrow">File preview</p><h3>{selected.name}</h3><p className="muted">{selected.mime_type || "text/plain"} · {formatBytes(selected.size)}</p></div><span className="status-pill">Project-scoped</span></div>
            <pre className="files-preview" data-testid="file-preview">{selected.content}</pre>
          </> : <div className="files-preview-empty"><span className="file-preview-mark">▤</span><h3>Inspect a project file</h3><p className="muted">Select a file to read its stored content. Uploads are retained even when Knowledge OS ingestion cannot be completed.</p></div>}
        </div>
      </div>
    </section>
  );
}

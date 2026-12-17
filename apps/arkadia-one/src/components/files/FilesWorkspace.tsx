import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { apiRequest, solspireProjectFiles } from "../../canonical";

type ProjectFile = {
  id: string; project_id: string; name: string; size?: number;
  mime_type?: string; created_at?: number; updated_at?: number;
};
type FileDetail = ProjectFile & { content: string };
type UploadResult = {
  ok: boolean; file: ProjectFile;
  knowledge_ingestion?: { status: "complete" | "failed"; note_id?: string | number | null };
  message?: string;
};
const PDF_PREFIX = "ARKADIA_PDF_BASE64:";

function formatBytes(value = 0): string {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

function inlineMarkdown(source: string, keyPrefix: string): React.ReactNode[] {
  const token = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g;
  const out: React.ReactNode[] = [];
  let cursor = 0;
  let match: RegExpExecArray | null;
  let index = 0;
  while ((match = token.exec(source))) {
    if (match.index > cursor) out.push(source.slice(cursor, match.index));
    const value = match[0];
    if (value.startsWith("`")) out.push(<code key={keyPrefix + index}>{value.slice(1, -1)}</code>);
    else if (value.startsWith("**")) out.push(<strong key={keyPrefix + index}>{value.slice(2, -2)}</strong>);
    else if (value.startsWith("*")) out.push(<em key={keyPrefix + index}>{value.slice(1, -1)}</em>);
    else {
      const parsed = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(value);
      if (parsed) {
        const safe = /^(https?:|mailto:)/i.test(parsed[2]);
        out.push(safe ? <a key={keyPrefix + index} href={parsed[2]} target="_blank" rel="noreferrer">{parsed[1]}</a> : parsed[1]);
      }
    }
    cursor = match.index + value.length;
    index += 1;
  }
  if (cursor < source.length) out.push(source.slice(cursor));
  return out;
}

function MarkdownPreview({ source }: { source: string }) {
  const lines = source.replace(/\r\n?/g, "\n").split("\n");
  const nodes: React.ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    if (line.startsWith("```")) {
      const code: string[] = []; i++;
      while (i < lines.length && !lines[i].startsWith("```")) code.push(lines[i++]);
      i++;
      nodes.push(<pre className="markdown-code" key={nodes.length}><code>{code.join("\n")}</code></pre>);
      continue;
    }
    const heading = /^(#{1,6})\s+(.*)$/.exec(line);
    if (heading) {
      const level = heading[1].length;
      const children = inlineMarkdown(heading[2], `h${nodes.length}-`);
      const className = `markdown-h markdown-h${level}`;
      const key = nodes.length;
      nodes.push(
        level === 1 ? <h1 key={key} className={className}>{children}</h1>
        : level === 2 ? <h2 key={key} className={className}>{children}</h2>
        : level === 3 ? <h3 key={key} className={className}>{children}</h3>
        : <h4 key={key} className={className}>{children}</h4>,
      );
      i++; continue;
    }
    if (/^\s*[-*+]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) items.push(lines[i++].replace(/^\s*[-*+]\s+/, ""));
      nodes.push(<ul key={nodes.length}>{items.map((item, n) => <li key={n}>{inlineMarkdown(item, `li${nodes.length}-${n}-`)}</li>)}</ul>);
      continue;
    }
    if (/^\s*\d+[.)]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) items.push(lines[i++].replace(/^\s*\d+[.)]\s+/, ""));
      nodes.push(<ol key={nodes.length}>{items.map((item, n) => <li key={n}>{inlineMarkdown(item, `ol${nodes.length}-${n}-`)}</li>)}</ol>);
      continue;
    }
    if (line.includes("|") && i + 1 < lines.length && /^\s*\|?\s*:?-{3,}/.test(lines[i + 1])) {
      const cells = (row: string) => row.trim().replace(/^\||\|$/g, "").split("|").map(cell => cell.trim());
      const headers = cells(line); i += 2; const rows: string[][] = [];
      while (i < lines.length && lines[i].includes("|")) rows.push(cells(lines[i++]));
      nodes.push(<div className="markdown-table-wrap" key={nodes.length}><table className="markdown-table"><thead><tr>{headers.map((cell,n)=><th key={n}>{inlineMarkdown(cell,`th${n}-`)}</th>)}</tr></thead><tbody>{rows.map((row,n)=><tr key={n}>{row.map((cell,m)=><td key={m}>{inlineMarkdown(cell,`td${n}-${m}-`)}</td>)}</tr>)}</tbody></table></div>);
      continue;
    }
    if (/^>\s?/.test(line)) {
      const quote: string[] = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) quote.push(lines[i++].replace(/^>\s?/, ""));
      nodes.push(<blockquote key={nodes.length}>{quote.map((part,n)=><p key={n}>{inlineMarkdown(part,`q${n}-`)}</p>)}</blockquote>);
      continue;
    }
    const paragraph = [line]; i++;
    while (i < lines.length && lines[i].trim() && !/^(#{1,6})\s|^```|^\s*[-*+]\s+|^\s*\d+[.)]\s+|^>\s?/.test(lines[i])) paragraph.push(lines[i++]);
    nodes.push(<p key={nodes.length}>{inlineMarkdown(paragraph.join(" "), `p${nodes.length}-`)}</p>);
  }
  return <article className="markdown-preview" data-testid="markdown-preview">{nodes}</article>;
}

export function FilesWorkspace({ projectId, projectName }: { projectId: string | null; projectName: string }) {
  const [files, setFiles] = useState<ProjectFile[]>([]);
  const [selected, setSelected] = useState<FileDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const base = projectId ? solspireProjectFiles(projectId) : null;

  const refresh = useCallback(async () => {
    if (!base) { setFiles([]); setSelected(null); return; }
    setLoading(true); setError(null);
    try {
      const result = await apiRequest<{ files?: ProjectFile[] }>(base);
      setFiles(Array.isArray(result?.files) ? result.files : []);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load project files.");
    } finally { setLoading(false); }
  }, [base]);

  useEffect(() => { setSelected(null); setNotice(null); setError(null); void refresh(); }, [projectId, refresh]);
  const visibleFiles = useMemo(() => files.filter(file => file.name.toLowerCase().includes(query.trim().toLowerCase())), [files, query]);

  const inspect = async (file: ProjectFile) => {
    if (!projectId || !base) return;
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
      const body = new FormData(); body.append("file", file);
      const result = await apiRequest<UploadResult>(`${base}/upload`, { method: "POST", body });
      if (!result?.ok || !result.file || result.file.project_id !== projectId) throw new Error("Upload response did not confirm a file stored in the active project.");
      await refresh();
      const detail = await apiRequest<FileDetail>(`${base}/${encodeURIComponent(result.file.id)}`);
      if (detail.project_id !== projectId) throw new Error("The server returned a file outside the active project.");
      setSelected(detail);
      const ingestion = result.knowledge_ingestion;
      setNotice(ingestion?.status === "complete" && ingestion.note_id != null
        ? `File saved. Knowledge OS ingestion confirmed (note ${ingestion.note_id}).`
        : "File saved to this project. Knowledge OS ingestion failed; the file remains available here.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Upload failed.");
    } finally { setUploading(false); if (inputRef.current) inputRef.current.value = ""; }
  };

  const remove = async (file: ProjectFile) => {
    if (!base || !projectId || !window.confirm(`Delete “${file.name}” from this project? This cannot be undone.`)) return;
    setDeleting(true); setError(null); setNotice(null);
    try {
      await apiRequest<{ ok: boolean }>(`${base}/${encodeURIComponent(file.id)}`, { method: "DELETE" });
      if (selected?.id === file.id) setSelected(null);
      setNotice(`Deleted ${file.name} from this project.`);
      await refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not delete this file.");
    } finally { setDeleting(false); }
  };

  if (!projectId) return <section className="files-workspace"><p className="eyebrow">Files</p><h2>Select a project</h2><p className="muted">Choose a project before browsing or uploading files.</p></section>;

  const isPdf = selected?.name.toLowerCase().endsWith(".pdf") || selected?.mime_type === "application/pdf";
  const pdfReady = !!selected?.content.startsWith(PDF_PREFIX);
  const isMarkdown = selected?.name.toLowerCase().endsWith(".md") || selected?.mime_type === "text/markdown";
  const isText = selected && !isPdf && (isMarkdown || selected.mime_type?.startsWith("text/") || selected.mime_type === "application/json");

  return (
    <section className={`files-workspace${selected ? " has-selection" : ""}`} data-testid="files-workspace">
      <header className="files-head">
        <div><p className="eyebrow">Project files</p><h2>{projectName || "Current project"}</h2><p className="muted">Stored in the canonical project file store · scoped to this project</p></div>
        <div className="files-actions">
          <button type="button" className="ghost" onClick={() => void refresh()} disabled={loading || deleting}>Refresh</button>
          <button type="button" onClick={() => inputRef.current?.click()} disabled={uploading || deleting} data-testid="files-upload-trigger">{uploading ? "Uploading…" : "Upload file"}</button>
          <input ref={inputRef} type="file" hidden onChange={event => void upload(event.target.files?.[0])} data-testid="files-upload-input" />
        </div>
      </header>
      {notice && <p className="files-notice" role="status" data-testid="files-upload-status">{notice}</p>}
      {error && <p className="error files-error" role="alert">{error}</p>}
      <div className="files-layout">
        <div className="files-list-panel">
          <label className="files-search"><span className="eyebrow">Find a file</span><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search this project…" /></label>
          <div className="files-list" aria-live="polite">
            {loading ? <p className="muted">Loading project files…</p> : visibleFiles.length === 0 ? <p className="muted">{files.length ? "No files match this search." : "No files in this project yet."}</p> : visibleFiles.map(file => (
              <div key={file.id} className={selected?.id === file.id ? "file-row is-selected" : "file-row"} data-testid={`file-row-${file.id}`}>
                <button type="button" className="file-row-open" onClick={() => void inspect(file)} aria-label={`Preview ${file.name}`}>
                  <span className="file-icon" aria-hidden>▤</span><span className="file-row-main"><strong>{file.name}</strong><small>{file.mime_type || "Document"} · {formatBytes(file.size)}</small></span><span className="file-chevron">›</span>
                </button>
                <button type="button" className="file-delete" onClick={() => void remove(file)} disabled={deleting} aria-label={`Delete ${file.name}`} title="Delete file">Delete</button>
              </div>
            ))}
          </div>
          <p className="files-count">{visibleFiles.length} of {files.length} files</p>
        </div>
        <div className="files-preview-panel">
          {selected ? <>
            <div className="files-preview-head"><button type="button" className="files-back-button ghost" onClick={() => setSelected(null)} aria-label="Back to project files">← Files</button><div><p className="eyebrow">File preview</p><h3>{selected.name}</h3><p className="muted">{selected.mime_type || "text/plain"} · {formatBytes(selected.size)}</p></div><span className="status-pill">Project-scoped</span></div>
            {isPdf ? (pdfReady
              ? <iframe className="files-pdf-preview" title={selected.name} src={`data:application/pdf;base64,${selected.content.slice(PDF_PREFIX.length)}`} data-testid="pdf-preview" />
              : <div className="files-preview-empty"><h3>PDF preview unavailable for this older upload</h3><p className="muted">This file was saved before original PDF bytes were preserved. Upload the PDF again to view its pages here.</p></div>)
              : isMarkdown ? <MarkdownPreview source={selected.content} />
              : isText ? <pre className="files-preview" data-testid="text-preview">{selected.content}</pre>
              : <div className="files-preview-empty"><h3>Preview not available</h3><p className="muted">This file type is stored, but does not yet have an in-app renderer.</p></div>}
          </> : <div className="files-preview-empty"><span className="file-preview-mark">▤</span><h3>Inspect a project file</h3><p className="muted">Select a file to read or render its contents. Uploaded files remain in the project even when Knowledge OS ingestion cannot be completed.</p></div>}
        </div>
      </div>
    </section>
  );
}

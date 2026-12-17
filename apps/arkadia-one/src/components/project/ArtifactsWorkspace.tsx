/**
 * The Solariun artifact canvas.
 *
 * An artifact is a structured work product that an Arkana reply actually
 * carried. This surface aggregates the artifacts of the active conversation and
 * renders the selected one on an expansive canvas with its provenance. When the
 * conversation carried none, it says so — it never fabricates a document, a
 * chart or a version history the backend does not have.
 */
import { useEffect, useMemo, useState } from "react";
import { artifactToMarkdown, parseArtifacts, type Artifact } from "../../lib/artifacts";
import type { WorkspaceTurn } from "../../lib/useWorkspace";
import { ArtifactView } from "../artifacts/ArtifactRenderer";

export interface ConversationArtifact {
  artifact: Artifact;
  /** 1-based position of the carrying turn in the conversation. */
  turn: number;
  conversationTitle: string;
}

const KIND_LABEL: Record<Artifact["kind"], string> = {
  code: "Code",
  diff: "Diff",
  table: "Table",
  chart: "Chart",
  diagram: "Diagram",
  timeline: "Timeline",
  decision: "Decision record",
  brief: "Research brief",
  document: "Document",
};

export function collectArtifacts(
  messages: WorkspaceTurn[],
  conversationTitle: string,
): ConversationArtifact[] {
  const collected: ConversationArtifact[] = [];
  messages.forEach((turn, index) => {
    if (turn.role !== "assistant" || !turn.content.trim()) return;
    const parsed = parseArtifacts(turn.id, turn.content);
    parsed.artifacts.forEach((artifact) => {
      collected.push({ artifact, turn: index + 1, conversationTitle });
    });
  });
  return collected;
}

function artifactTitle(entry: ConversationArtifact, index: number): string {
  const artifact = entry.artifact;
  if (artifact.kind === "code" && artifact.path) return artifact.path;
  if (artifact.kind === "diff") return artifact.path;
  if (artifact.kind === "table" && artifact.caption) return artifact.caption;
  if (artifact.kind === "chart" && artifact.caption) return artifact.caption;
  if ((artifact.kind === "brief" || artifact.kind === "document") && artifact.title) return artifact.title;
  return `${KIND_LABEL[artifact.kind]} ${index + 1}`;
}

export function ArtifactsWorkspace({
  messages,
  conversationTitle,
  projectName,
}: {
  messages: WorkspaceTurn[];
  conversationTitle: string;
  projectName: string | null;
}) {
  const entries = useMemo(
    () => collectArtifacts(messages, conversationTitle),
    [messages, conversationTitle],
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  useEffect(() => {
    setSelectedId((current) =>
      current && entries.some((entry) => entry.artifact.id === current)
        ? current
        : (entries[0]?.artifact.id ?? null),
    );
  }, [entries]);

  const selected = entries.find((entry) => entry.artifact.id === selectedId) ?? null;

  const copy = async (entry: ConversationArtifact) => {
    const markdown = artifactToMarkdown(entry.artifact);
    try {
      await navigator.clipboard?.writeText(markdown);
      setCopied(entry.artifact.id);
      window.setTimeout(() => setCopied(null), 2000);
    } catch {
      setCopied(null);
    }
  };

  if (entries.length === 0) {
    return (
      <section className="artifacts-workspace is-empty" data-testid="artifacts-workspace">
        <header className="lens-head">
          <div>
            <p className="eyebrow">Solariun · artifact canvas</p>
            <h2>No artifacts in this conversation</h2>
          </div>
        </header>
        <p className="muted">
          Solariun renders work products that a reply actually carried. Ask Arkana for a document,
          a research brief, a table, a chart, a diagram, a timeline, a decision record or a diff —
          a typed block in the reply becomes an artifact here with its provenance.
        </p>
        <p className="muted">
          {projectName ? `Project: ${projectName}. ` : ""}
          Artifacts are read from the conversation record; this surface stores nothing of its own.
        </p>
      </section>
    );
  }

  return (
    <section
      className={`artifacts-workspace${selected ? " has-selection" : ""}`}
      data-testid="artifacts-workspace"
    >
      <header className="lens-head">
        <div>
          <p className="eyebrow">Solariun · artifact canvas</p>
          <h2>{conversationTitle}</h2>
        </div>
        <span className="status-pill">{entries.length} {entries.length === 1 ? "artifact" : "artifacts"}</span>
      </header>

      <div className="artifacts-layout">
        <div className="artifacts-list-panel">
          <ul className="artifacts-list" data-testid="artifacts-list">
            {entries.map((entry, index) => (
              <li key={entry.artifact.id}>
                <button
                  type="button"
                  className={`artifact-row${entry.artifact.id === selectedId ? " is-selected" : ""}`}
                  aria-pressed={entry.artifact.id === selectedId}
                  onClick={() => setSelectedId(entry.artifact.id)}
                  data-testid={`artifact-row-${entry.artifact.id}`}
                >
                  <span className="artifact-kind">{KIND_LABEL[entry.artifact.kind]}</span>
                  <span className="artifact-title">{artifactTitle(entry, index)}</span>
                  <span className="artifact-meta">turn {entry.turn}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>

        <div className="artifacts-canvas">
          {selected ? (
            <>
              <div className="artifacts-canvas-head">
                <button
                  type="button"
                  className="files-back-button ghost"
                  onClick={() => setSelectedId(null)}
                  data-testid="artifacts-back"
                >
                  ← Artifacts
                </button>
                <div>
                  <p className="eyebrow">{KIND_LABEL[selected.artifact.kind]}</p>
                  <h3 data-testid="artifact-title">
                    {artifactTitle(selected, entries.indexOf(selected))}
                  </h3>
                  <p className="muted" data-testid="artifact-provenance">
                    {selected.conversationTitle} · turn {selected.turn} · block{" "}
                    {selected.artifact.provenance.block}
                  </p>
                </div>
                <button
                  type="button"
                  className="ghost"
                  onClick={() => void copy(selected)}
                  data-testid="artifact-copy"
                >
                  {copied === selected.artifact.id ? "Copied" : "Copy Markdown"}
                </button>
              </div>
              <div className="artifacts-canvas-body" data-testid="artifact-canvas">
                <ArtifactView artifact={selected.artifact} />
              </div>
              <p className="muted artifacts-note">
                Provenance is the conversation turn the block was parsed from. Version history is
                not claimed: the conversation record is the only stored copy.
              </p>
            </>
          ) : (
            <div className="artifacts-placeholder">
              <p className="muted">Select an artifact to open it on the canvas.</p>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

/**
 * Solariun artifact renderer.
 *
 * Everything here is drawn from the validated values in `lib/artifacts.ts`.
 * The renderer never injects model-authored markup: charts and diagrams are
 * built from numbers and strings we coerced ourselves, and no node carries a
 * handler, an href or a role="button". A diagram renders state; it cannot
 * dispatch an operation.
 */
import { useState, type ReactNode } from "react";
import { MarkdownViewer } from "../../canonical";
import { artifactToMarkdown, type Artifact } from "../../lib/artifacts";

const KEYWORDS: Record<string, Set<string>> = {
  ts: new Set("const let var function return if else for while import from export default class interface type extends implements new async await try catch finally throw switch case break continue of in as satisfies readonly public private static void null undefined true false".split(" ")),
  js: new Set("const let var function return if else for while import from export default class extends new async await try catch finally throw switch case break continue of in typeof instanceof null undefined true false".split(" ")),
  python: new Set("def class return if elif else for while import from as with try except finally raise pass lambda None True False and or not in is global nonlocal yield async await".split(" ")),
  bash: new Set("if then else fi for while do done case esac function echo export local return exit set unset".split(" ")),
  sql: new Set("select from where join left right inner outer on group by order limit insert update delete create table alter drop and or not null as values into".split(" ")),
  json: new Set("true false null".split(" ")),
};

function languageFamily(language: string): string {
  const lang = language.toLowerCase();
  if (lang === "ts" || lang === "tsx" || lang === "typescript") return "ts";
  if (lang === "js" || lang === "jsx" || lang === "javascript") return "js";
  if (lang === "py" || lang === "python") return "python";
  if (lang === "sh" || lang === "bash" || lang === "shell" || lang === "zsh") return "bash";
  if (lang === "sql") return "sql";
  if (lang === "json") return "json";
  return "";
}

function commentPrefix(family: string): string | null {
  if (family === "python" || family === "bash") return "#";
  if (family === "sql") return "--";
  if (family === "ts" || family === "js") return "//";
  return null;
}

/** A small, conservative highlighter. Unknown languages render as plain text. */
function highlight(code: string, language: string): ReactNode[] {
  const family = languageFamily(language);
  const keywords = KEYWORDS[family];
  const prefix = commentPrefix(family);
  if (!keywords && !prefix) return [code];
  const nodes: ReactNode[] = [];
  const lines = code.split("\n");
  lines.forEach((line, lineIndex) => {
    const trimmed = line.trimStart();
    if (prefix && trimmed.startsWith(prefix)) {
      nodes.push(
        <span key={`c${lineIndex}`} className="tok-comment">
          {line}
        </span>,
      );
      if (lineIndex < lines.length - 1) nodes.push("\n");
      return;
    }
    const pattern =
      /("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_$][\w$]*)|([^\w$]+)/g;
    let match: RegExpExecArray | null;
    let cursor = 0;
    while ((match = pattern.exec(line)) !== null) {
      if (match.index > cursor) nodes.push(line.slice(cursor, match.index));
      const [token, stringToken, numberToken, wordToken] = match;
      if (stringToken) nodes.push(<span key={`s${lineIndex}-${match.index}`} className="tok-string">{token}</span>);
      else if (numberToken) nodes.push(<span key={`n${lineIndex}-${match.index}`} className="tok-number">{token}</span>);
      else if (wordToken) {
        nodes.push(
          keywords?.has(wordToken) ? (
            <span key={`k${lineIndex}-${match.index}`} className="tok-keyword">{token}</span>
          ) : (
            token
          ),
        );
      } else nodes.push(token);
      cursor = match.index + token.length;
    }
    if (cursor < line.length) nodes.push(line.slice(cursor));
    if (lineIndex < lines.length - 1) nodes.push("\n");
  });
  return nodes;
}

function ExportButton({ artifact }: { artifact: Artifact }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    const text = artifactToMarkdown(artifact);
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  };
  return (
    <button type="button" className="artifact-export" onClick={() => void copy()} aria-label="Copy artifact as Markdown">
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

function Frame({
  artifact,
  label,
  children,
}: {
  artifact: Artifact;
  label: string;
  children: ReactNode;
}) {
  return (
    <figure className="artifact" data-testid={`artifact-${artifact.kind}`} data-artifact-id={artifact.id}>
      <figcaption className="artifact-cap">
        <span className="artifact-kind">{label}</span>
        <span className="artifact-prov">
          turn {artifact.provenance.turnId} · block {artifact.provenance.block}
        </span>
        <ExportButton artifact={artifact} />
      </figcaption>
      {children}
    </figure>
  );
}

function ChartView({ artifact }: { artifact: Extract<Artifact, { kind: "chart" }> }) {
  const width = 520;
  const height = 220;
  const pad = 34;
  const innerW = width - pad * 2;
  const innerH = height - pad * 2;
  const max = Math.max(...artifact.series.map((point) => Math.abs(point.value)), 1);
  const step = innerW / Math.max(artifact.series.length, 1);
  return (
    <Frame artifact={artifact} label={`${artifact.chart} chart`}>
      {artifact.caption ? <p className="artifact-caption">{artifact.caption}</p> : null}
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="artifact-svg"
        role="img"
        aria-label={`${artifact.chart} chart: ${artifact.series
          .map((point) => `${point.label} ${point.value}${artifact.unit ?? ""}`)
          .join(", ")}`}
      >
        <line x1={pad} y1={pad + innerH} x2={width - pad} y2={pad + innerH} className="chart-axis" />
        {artifact.chart === "bar"
          ? artifact.series.map((point, index) => {
              const barH = (Math.abs(point.value) / max) * innerH;
              return (
                <g key={`${point.label}-${index}`}>
                  <rect
                    x={pad + index * step + step * 0.2}
                    y={pad + innerH - barH}
                    width={step * 0.6}
                    height={barH}
                    rx={3}
                    className="chart-bar"
                  />
                  <text x={pad + index * step + step * 0.5} y={height - 10} textAnchor="middle" className="chart-label">
                    {point.label}
                  </text>
                </g>
              );
            })
          : (
            <polyline
              className="chart-line"
              points={artifact.series
                .map(
                  (point, index) =>
                    `${pad + index * step + step * 0.5},${pad + innerH - (Math.abs(point.value) / max) * innerH}`,
                )
                .join(" ")}
            />
          )}
      </svg>
      <p className="artifact-note">
        Rendered from {artifact.series.length} structured data point(s) returned by the reply.
      </p>
    </Frame>
  );
}

function DiagramView({ artifact }: { artifact: Extract<Artifact, { kind: "diagram" }> }) {
  const byId = new Map(artifact.nodes.map((node) => [node.id, node]));
  const markerId = `arrow-${artifact.id.replace(/[^a-z0-9]/gi, "")}`;
  return (
    <Frame artifact={artifact} label={`${artifact.variant} diagram`}>
      {artifact.caption ? <p className="artifact-caption">{artifact.caption}</p> : null}
      <svg
        viewBox="0 0 520 260"
        className="artifact-svg"
        role="img"
        aria-label={`${artifact.variant} diagram: ${artifact.nodes.map((node) => node.label).join(" → ")}`}
      >
        <defs>
          <marker id={markerId} markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
            <path d="M0,0 L8,4 L0,8 z" className="diagram-arrowhead" />
          </marker>
        </defs>
        {artifact.edges.map((edge, index) => {
          const from = byId.get(edge.from);
          const to = byId.get(edge.to);
          if (!from || !to) return null;
          return (
            <g key={`${edge.from}-${edge.to}-${index}`}>
              <line
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                className="diagram-edge"
                markerEnd={`url(#${markerId})`}
              />
              {edge.label ? (
                <text x={(from.x + to.x) / 2} y={(from.y + to.y) / 2 - 6} textAnchor="middle" className="chart-label">
                  {edge.label}
                </text>
              ) : null}
            </g>
          );
        })}
        {artifact.nodes.map((node) => (
          <g key={node.id}>
            <rect
              x={node.x - 66}
              y={node.y - 18}
              width={132}
              height={36}
              rx={8}
              className={`diagram-node tone-${node.tone}`}
            />
            <text x={node.x} y={node.y + 4} textAnchor="middle" className="diagram-label">
              {node.label}
            </text>
          </g>
        ))}
      </svg>
      <p className="artifact-note">Nodes are inert: a diagram renders state, it never dispatches an operation.</p>
    </Frame>
  );
}

function TimelineView({ artifact }: { artifact: Extract<Artifact, { kind: "timeline" }> }) {
  const tone = (state: string): string => {
    const value = state.toLowerCase();
    if (value === "done" || value === "complete" || value === "completed") return "done";
    if (value === "running" || value === "active") return "running";
    if (value === "blocked" || value === "refused" || value === "failed") return "blocked";
    return "pending";
  };
  return (
    <Frame artifact={artifact} label="timeline">
      {artifact.caption ? <p className="artifact-caption">{artifact.caption}</p> : null}
      <ol className="timeline">
        {artifact.steps.map((step, index) => (
          <li key={`${step.label}-${index}`} className="timeline-step">
            <span className={`timeline-dot ${tone(step.state)}`} aria-hidden />
            <div>
              <p className="timeline-label">
                {step.label}
                <span className="timeline-state">{step.state}</span>
              </p>
              {step.detail ? <p className="timeline-detail">{step.detail}</p> : null}
            </div>
          </li>
        ))}
      </ol>
    </Frame>
  );
}

function DecisionView({ artifact }: { artifact: Extract<Artifact, { kind: "decision" }> }) {
  return (
    <Frame artifact={artifact} label="decision record">
      <div className="decision">
        <div className="decision-head">
          <h4>{artifact.title}</h4>
          <span className="status-pill">{artifact.status}</span>
        </div>
        {artifact.date ? <p className="muted">Date: {artifact.date}</p> : null}
        {artifact.deciders.length ? <p className="muted">Deciders: {artifact.deciders.join(", ")}</p> : null}
        {artifact.context ? (
          <>
            <h5>Context</h5>
            <p>{artifact.context}</p>
          </>
        ) : null}
        <h5>Decision</h5>
        <p>{artifact.decision}</p>
        {artifact.consequences.length ? (
          <>
            <h5>Consequences</h5>
            <ul>
              {artifact.consequences.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          </>
        ) : null}
      </div>
    </Frame>
  );
}

function BriefView({ artifact }: { artifact: Extract<Artifact, { kind: "brief" }> }) {
  return (
    <Frame artifact={artifact} label="research brief">
      <div className="brief">
        <h4>{artifact.title}</h4>
        <p>{artifact.summary}</p>
        {artifact.findings.length ? (
          <>
            <h5>Findings</h5>
            <ul>
              {artifact.findings.map((finding, index) => (
                <li key={index}>
                  <strong>{finding.title}</strong>
                  {finding.detail ? ` — ${finding.detail}` : ""}
                </li>
              ))}
            </ul>
          </>
        ) : null}
        {artifact.sources.length ? (
          <>
            <h5>Sources</h5>
            <ul>
              {artifact.sources.map((source, index) => (
                <li key={index}>
                  {source.label}
                  {source.detail ? ` — ${source.detail}` : ""}
                </li>
              ))}
            </ul>
          </>
        ) : null}
      </div>
    </Frame>
  );
}

export function ArtifactView({ artifact }: { artifact: Artifact }): ReactNode {
  switch (artifact.kind) {
    case "code":
      return (
        <Frame artifact={artifact} label={artifact.language || "code"}>
          <pre className="artifact-pre">
            <code>{highlight(artifact.content, artifact.language)}</code>
          </pre>
        </Frame>
      );
    case "diff":
      return (
        <Frame artifact={artifact} label="diff">
          <p className="artifact-path">{artifact.path}</p>
          <div className="artifact-diff">
            {artifact.hunks.map((hunk, hunkIndex) => (
              <div key={hunkIndex}>
                <p className="diff-header">{hunk.header}</p>
                {hunk.lines.map((line, lineIndex) => (
                  <p key={lineIndex} className={`diff-line ${line.type}`}>
                    <span className="diff-gutter" aria-hidden>
                      {line.type === "add" ? "+" : line.type === "del" ? "-" : line.type === "meta" ? "\\" : " "}
                    </span>
                    {line.text}
                  </p>
                ))}
              </div>
            ))}
          </div>
        </Frame>
      );
    case "table":
      return (
        <Frame artifact={artifact} label="table">
          {artifact.caption ? <p className="artifact-caption">{artifact.caption}</p> : null}
          <div className="artifact-scroll">
            <table className="artifact-table">
              <thead>
                <tr>
                  {artifact.columns.map((column, index) => (
                    <th key={`${column}-${index}`} scope="col">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {artifact.rows.map((row, rowIndex) => (
                  <tr key={rowIndex}>
                    {artifact.columns.map((_, columnIndex) => (
                      <td key={columnIndex}>{row[columnIndex] ?? ""}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Frame>
      );
    case "chart":
      return <ChartView artifact={artifact} />;
    case "diagram":
      return <DiagramView artifact={artifact} />;
    case "timeline":
      return <TimelineView artifact={artifact} />;
    case "decision":
      return <DecisionView artifact={artifact} />;
    case "brief":
      return <BriefView artifact={artifact} />;
    case "document":
      return (
        <Frame artifact={artifact} label="document">
          <MarkdownViewer content={artifact.content} />
        </Frame>
      );
    default:
      return null;
  }
}

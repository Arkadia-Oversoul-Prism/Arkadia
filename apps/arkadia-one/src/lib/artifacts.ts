/**
 * Solariun typed-artifact contract.
 *
 * A reply is ordinary Markdown. A *typed artifact* is only produced when the
 * reply actually carried structured content in a fenced block, or a Markdown
 * table. Nothing here fabricates a visualization for a prose answer.
 *
 * Security posture:
 *
 *  - Only JSON data is parsed. Raw SVG/HTML is never interpreted; a ```svg
 *    block is rendered as code text, not markup.
 *  - Numbers are coerced and clamped, strings are length-capped, and unknown
 *    fields are dropped. A diagram node can never carry a handler, an href or a
 *    script because the model has no field in which to put one.
 *  - The renderer draws its own SVG from these validated values; it never
 *    injects model-authored markup.
 */

export type ArtifactKind =
  | "code"
  | "diff"
  | "table"
  | "chart"
  | "diagram"
  | "timeline"
  | "decision"
  | "brief"
  | "document";

export interface ArtifactProvenance {
  /** The conversation turn the artifact was parsed from. */
  turnId: string;
  /** Position of the source block within the turn. */
  block: number;
  source: "assistant" | "knowledge";
}

interface Base {
  id: string;
  provenance: ArtifactProvenance;
}

export interface CodeArtifact extends Base {
  kind: "code";
  language: string;
  content: string;
  path?: string;
}

export interface DiffLine {
  type: "add" | "del" | "ctx" | "meta";
  text: string;
}

export interface DiffArtifact extends Base {
  kind: "diff";
  path: string;
  hunks: Array<{ header: string; lines: DiffLine[] }>;
}

export interface TableArtifact extends Base {
  kind: "table";
  columns: string[];
  rows: string[][];
  caption?: string;
}

export interface ChartArtifact extends Base {
  kind: "chart";
  chart: "bar" | "line";
  series: Array<{ label: string; value: number }>;
  unit?: string;
  caption?: string;
}

export interface DiagramNode {
  id: string;
  label: string;
  x: number;
  y: number;
  tone: "gold" | "teal" | "neutral";
}

export interface DiagramArtifact extends Base {
  kind: "diagram";
  variant: "architecture" | "workflow";
  nodes: DiagramNode[];
  edges: Array<{ from: string; to: string; label?: string }>;
  caption?: string;
}

export interface TimelineArtifact extends Base {
  kind: "timeline";
  steps: Array<{ label: string; state: string; detail?: string }>;
  caption?: string;
}

export interface DecisionArtifact extends Base {
  kind: "decision";
  title: string;
  status: string;
  context: string;
  decision: string;
  consequences: string[];
  deciders: string[];
  date?: string;
}

export interface BriefArtifact extends Base {
  kind: "brief";
  title: string;
  summary: string;
  findings: Array<{ title: string; detail?: string }>;
  sources: Array<{ label: string; detail?: string }>;
}

export interface DocumentArtifact extends Base {
  kind: "document";
  title?: string;
  content: string;
}

export type Artifact =
  | CodeArtifact
  | DiffArtifact
  | TableArtifact
  | ChartArtifact
  | DiagramArtifact
  | TimelineArtifact
  | DecisionArtifact
  | BriefArtifact
  | DocumentArtifact;

export interface ParsedArtifacts {
  /** Markdown with extracted typed blocks/tables removed. */
  prose: string;
  artifacts: Artifact[];
}

type RawArtifact =
  | Omit<CodeArtifact, "id" | "provenance">
  | Omit<DiffArtifact, "id" | "provenance">
  | Omit<TableArtifact, "id" | "provenance">
  | Omit<ChartArtifact, "id" | "provenance">
  | Omit<DiagramArtifact, "id" | "provenance">
  | Omit<TimelineArtifact, "id" | "provenance">
  | Omit<DecisionArtifact, "id" | "provenance">
  | Omit<BriefArtifact, "id" | "provenance">
  | Omit<DocumentArtifact, "id" | "provenance">;

const MAX_ARTIFACTS = 40;
const MAX_CODE_CHARS = 40000;
const MAX_SERIES = 60;
const MAX_NODES = 40;
const MAX_EDGES = 80;
const MAX_ROWS = 200;

function record(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function asString(value: unknown, max = 2000): string | null {
  if (typeof value === "number" && Number.isFinite(value)) return String(value).slice(0, max);
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed ? trimmed.slice(0, max) : null;
}

function asNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim()) {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) return parsed;
  }
  return null;
}

function asStringList(value: unknown, maxItems = 40, maxLen = 400): string[] {
  if (typeof value === "string") {
    const trimmed = value.trim();
    return trimmed ? [trimmed.slice(0, maxLen)] : [];
  }
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => asString(item, maxLen))
    .filter(present)
    .slice(0, maxItems);
}

function present<T>(value: T | null): value is T {
  return value !== null;
}

function parseJsonBlock(body: string): unknown {
  const trimmed = body.trim();
  if (!trimmed) return null;
  try {
    return JSON.parse(trimmed);
  } catch {
    return null;
  }
}

function parseChart(body: string): RawArtifact | null {
  const data = record(parseJsonBlock(body));
  if (!data) return null;
  const seriesRaw = Array.isArray(data.series) ? data.series : Array.isArray(data.data) ? data.data : [];
  const series = seriesRaw
    .map((item) => {
      const row = record(item);
      if (!row) return null;
      const label = asString(row.label ?? row.name ?? row.x, 80);
      const value = asNumber(row.value ?? row.y);
      return label && value !== null ? { label, value } : null;
    })
    .filter(present)
    .slice(0, MAX_SERIES);
  if (series.length === 0) return null;
  const chart = data.chart === "line" || data.type === "line" ? "line" : "bar";
  return {
    kind: "chart",
    chart,
    series,
    unit: asString(data.unit, 24) ?? undefined,
    caption: asString(data.caption ?? data.title, 200) ?? undefined,
  };
}

function autoLayout(index: number, total: number): { x: number; y: number } {
  const columns = Math.min(4, Math.max(1, Math.ceil(Math.sqrt(total))));
  const col = index % columns;
  const row = Math.floor(index / columns);
  const rows = Math.max(1, Math.ceil(total / columns));
  const x = 90 + col * (340 / Math.max(1, columns - 1 || 1));
  const y = 60 + row * (120 / Math.max(1, rows - 1 || 1));
  return { x, y };
}

function parseDiagram(body: string): RawArtifact | null {
  const data = record(parseJsonBlock(body));
  if (!data) return null;
  const nodesRaw = Array.isArray(data.nodes) ? data.nodes.slice(0, MAX_NODES) : [];
  const nodes: DiagramNode[] = [];
  const seen = new Set<string>();
  nodesRaw.forEach((item, index) => {
    const row = record(item);
    if (!row) return;
    const id = asString(row.id ?? row.key, 60);
    const label = asString(row.label ?? row.name ?? id, 60);
    if (!id || !label || seen.has(id)) return;
    seen.add(id);
    const layout = autoLayout(index, nodesRaw.length);
    const x = asNumber(row.x);
    const y = asNumber(row.y);
    const tone = row.tone === "gold" || row.tone === "teal" ? row.tone : "neutral";
    nodes.push({
      id,
      label,
      x: Math.min(500, Math.max(20, x ?? layout.x)),
      y: Math.min(220, Math.max(20, y ?? layout.y)),
      tone,
    });
  });
  if (nodes.length === 0) return null;
  const edges = (Array.isArray(data.edges) ? data.edges : [])
    .map((item) => {
      const row = record(item);
      if (!row) return null;
      const from = asString(row.from ?? row.source, 60);
      const to = asString(row.to ?? row.target, 60);
      if (!from || !to || !seen.has(from) || !seen.has(to)) return null;
      return { from, to, label: asString(row.label, 40) ?? undefined };
    })
    .filter(present)
    .slice(0, MAX_EDGES);
  return {
    kind: "diagram",
    variant: data.variant === "architecture" ? "architecture" : "workflow",
    nodes,
    edges,
    caption: asString(data.caption ?? data.title, 200) ?? undefined,
  };
}

function parseTimeline(body: string): RawArtifact | null {
  const data = parseJsonBlock(body);
  const stepsRaw = Array.isArray(data)
    ? data
    : Array.isArray(record(data)?.steps)
      ? (record(data)?.steps as unknown[])
      : [];
  const steps = stepsRaw
    .map((item) => {
      const row = record(item);
      if (!row) return null;
      const label = asString(row.label ?? row.title ?? row.name, 120);
      if (!label) return null;
      return {
        label,
        state: (asString(row.state ?? row.status, 24) ?? "pending").toLowerCase(),
        detail: asString(row.detail ?? row.description, 400) ?? undefined,
      };
    })
    .filter(present)
    .slice(0, 40);
  if (steps.length === 0) return null;
  return {
    kind: "timeline",
    steps,
    caption: asString(record(data)?.caption ?? record(data)?.title, 200) ?? undefined,
  };
}

function parseDecision(body: string): RawArtifact | null {
  const data = record(parseJsonBlock(body));
  if (!data) return null;
  const title = asString(data.title ?? data.name, 200);
  const decision = asString(data.decision ?? data.choice, 4000);
  if (!title || !decision) return null;
  return {
    kind: "decision",
    title,
    status: asString(data.status, 40) ?? "proposed",
    context: asString(data.context ?? data.background, 4000) ?? "",
    decision,
    consequences: asStringList(data.consequences, 20, 600),
    deciders: asStringList(data.deciders ?? data.owners, 10, 120),
    date: asString(data.date, 40) ?? undefined,
  };
}

function parseBrief(body: string): RawArtifact | null {
  const data = record(parseJsonBlock(body));
  if (!data) return null;
  const title = asString(data.title ?? data.name, 200);
  const summary = asString(data.summary ?? data.abstract, 4000);
  if (!title || !summary) return null;
  const findings = (Array.isArray(data.findings) ? data.findings : [])
    .map((item) => {
      if (typeof item === "string") return { title: item.slice(0, 300) };
      const row = record(item);
      if (!row) return null;
      const label = asString(row.title ?? row.label ?? row.finding, 300);
      return label ? { title: label, detail: asString(row.detail ?? row.description, 1200) ?? undefined } : null;
    })
    .filter(present)
    .slice(0, 30);
  const sources = (Array.isArray(data.sources) ? data.sources : [])
    .map((item) => {
      if (typeof item === "string") return { label: item.slice(0, 300) };
      const row = record(item);
      if (!row) return null;
      const label = asString(row.label ?? row.title ?? row.source, 300);
      return label ? { label, detail: asString(row.detail ?? row.url, 600) ?? undefined } : null;
    })
    .filter(present)
    .slice(0, 30);
  return { kind: "brief", title, summary, findings, sources };
}

function parseDiff(body: string): RawArtifact {
  const lines = body.replace(/\r/g, "").split("\n");
  const hunks: Array<{ header: string; lines: DiffLine[] }> = [];
  let current: { header: string; lines: DiffLine[] } | null = null;
  let path = "diff";
  for (const line of lines) {
    if (line.startsWith("+++ ")) {
      const candidate = line.slice(4).replace(/^b\//, "").trim();
      if (candidate && candidate !== "/dev/null") path = candidate;
      continue;
    }
    if (line.startsWith("--- ")) continue;
    if (line.startsWith("@@")) {
      current = { header: line.slice(0, 200), lines: [] };
      hunks.push(current);
      continue;
    }
    if (!current) continue;
    if (line.startsWith("+")) current.lines.push({ type: "add", text: line.slice(1) });
    else if (line.startsWith("-")) current.lines.push({ type: "del", text: line.slice(1) });
    else if (line.startsWith("\\")) current.lines.push({ type: "meta", text: line });
    else current.lines.push({ type: "ctx", text: line.replace(/^ /, "") });
  }
  if (hunks.length === 0) {
    return { kind: "code", language: "diff", content: body.slice(0, MAX_CODE_CHARS), path };
  }
  return { kind: "diff", path, hunks };
}

/** Parse a Markdown table starting at `start`; returns rows and the next index. */
function parseMarkdownTable(
  lines: string[],
  start: number,
): { header: string[]; rows: string[][]; next: number } | null {
  const headerLine = lines[start];
  const separator = lines[start + 1];
  if (!headerLine?.includes("|") || !separator) return null;
  if (!/^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(separator)) return null;
  const split = (line: string): string[] =>
    line
      .trim()
      .replace(/^\|/, "")
      .replace(/\|$/, "")
      .split("|")
      .map((cell) => cell.trim().slice(0, 300));
  const header = split(headerLine);
  if (header.length < 2) return null;
  const rows: string[][] = [];
  let i = start + 2;
  while (i < lines.length && lines[i].includes("|") && lines[i].trim()) {
    rows.push(split(lines[i]));
    i += 1;
    if (rows.length >= MAX_ROWS) break;
  }
  if (rows.length === 0) return null;
  return { header, rows, next: i };
}

const TYPED_LANGUAGES = new Set(["chart", "diagram", "timeline", "decision", "brief"]);

/**
 * Parse a reply into prose plus typed artifacts.
 *
 * Extraction is sequential so artifacts keep their document order, and an
 * unparseable typed block degrades to a code artifact instead of vanishing.
 */
export function parseArtifacts(
  turnId: string,
  content: string,
  source: ArtifactProvenance["source"] = "assistant",
): ParsedArtifacts {
  const lines = content.replace(/\r/g, "").split("\n");
  const prose: string[] = [];
  const raw: Array<{ item: RawArtifact; block: number }> = [];

  const push = (artifact: RawArtifact | null) => {
    if (!artifact) return;
    if (raw.length >= MAX_ARTIFACTS) return;
    raw.push({ item: artifact, block: raw.length });
  };

  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const fence = line.match(/^\s*```([\w-]*)\s*$/);
    if (fence) {
      const language = fence[1].toLowerCase();
      const body: string[] = [];
      i += 1;
      while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) {
        body.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1;
      const text = body.join("\n");
      if (TYPED_LANGUAGES.has(language)) {
        const parsed =
          language === "chart"
            ? parseChart(text)
            : language === "diagram"
              ? parseDiagram(text)
              : language === "timeline"
                ? parseTimeline(text)
                : language === "decision"
                  ? parseDecision(text)
                  : parseBrief(text);
        push(parsed ?? { kind: "code", language, content: text.slice(0, MAX_CODE_CHARS) });
      } else if (language === "diff") {
        push(parseDiff(text));
      } else if (language === "markdown" || language === "md") {
        push({ kind: "document", content: text.slice(0, MAX_CODE_CHARS) });
      } else {
        push({
          kind: "code",
          language: language || "text",
          content: text.slice(0, MAX_CODE_CHARS),
        });
      }
      continue;
    }

    const table = parseMarkdownTable(lines, i);
    if (table) {
      push({ kind: "table", columns: table.header, rows: table.rows });
      i = table.next;
      continue;
    }

    prose.push(line);
    i += 1;
  }

  const artifacts: Artifact[] = [];
  const ordinal = new Map<string, number>();
  for (const { item, block } of raw) {
    const count = ordinal.get(item.kind) ?? 0;
    ordinal.set(item.kind, count + 1);
    artifacts.push({
      ...item,
      id: `${turnId}:${item.kind}:${count}`,
      provenance: { turnId, block, source },
    } as Artifact);
  }

  return { prose: prose.join("\n").replace(/\n{3,}/g, "\n\n").trim(), artifacts };
}

/** Render an artifact back to portable Markdown for export/copy. */
export function artifactToMarkdown(artifact: Artifact): string {
  switch (artifact.kind) {
    case "code":
      return `\`\`\`${artifact.language}\n${artifact.content}\n\`\`\``;
    case "diff":
      return [
        `\`\`\`diff`,
        ...artifact.hunks.flatMap((hunk) => [
          hunk.header,
          ...hunk.lines.map((line) =>
            line.type === "add"
              ? `+${line.text}`
              : line.type === "del"
                ? `-${line.text}`
                : line.type === "meta"
                  ? line.text
                  : ` ${line.text}`,
          ),
        ]),
        "```",
      ].join("\n");
    case "table":
      return [
        `| ${artifact.columns.join(" | ")} |`,
        `| ${artifact.columns.map(() => "---").join(" | ")} |`,
        ...artifact.rows.map((row) => `| ${artifact.columns.map((_, i) => row[i] ?? "").join(" | ")} |`),
      ].join("\n");
    case "chart":
      return `\`\`\`chart\n${JSON.stringify(
        { chart: artifact.chart, series: artifact.series, unit: artifact.unit, caption: artifact.caption },
        null,
        2,
      )}\n\`\`\``;
    case "diagram":
      return `\`\`\`diagram\n${JSON.stringify(
        {
          variant: artifact.variant,
          nodes: artifact.nodes,
          edges: artifact.edges,
          caption: artifact.caption,
        },
        null,
        2,
      )}\n\`\`\``;
    case "timeline":
      return `\`\`\`timeline\n${JSON.stringify({ steps: artifact.steps, caption: artifact.caption }, null, 2)}\n\`\`\``;
    case "decision":
      return [
        `# Decision record: ${artifact.title}`,
        "",
        `- Status: ${artifact.status}`,
        artifact.date ? `- Date: ${artifact.date}` : "",
        artifact.deciders.length ? `- Deciders: ${artifact.deciders.join(", ")}` : "",
        "",
        "## Context",
        "",
        artifact.context,
        "",
        "## Decision",
        "",
        artifact.decision,
        "",
        "## Consequences",
        "",
        ...artifact.consequences.map((item) => `- ${item}`),
      ]
        .filter((line) => line !== "")
        .join("\n");
    case "brief":
      return [
        `# Research brief: ${artifact.title}`,
        "",
        artifact.summary,
        "",
        ...(artifact.findings.length
          ? ["## Findings", "", ...artifact.findings.map((f) => `- **${f.title}**${f.detail ? ` — ${f.detail}` : ""}`), ""]
          : []),
        ...(artifact.sources.length
          ? ["## Sources", "", ...artifact.sources.map((s) => `- ${s.label}${s.detail ? ` — ${s.detail}` : ""}`)]
          : []),
      ].join("\n");
    case "document":
      return artifact.content;
  }
}

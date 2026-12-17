/**
 * Contextual capability reads.
 *
 * Every function here is a thin, defensive reader over a route that already
 * exists. The unified canvas (`GET /api/canvas`) is the single projection over
 * Engineering Lab, Arkana and Weaver; Knowledge OS and SolSpire keep their own
 * contracts. Nothing is cached and nothing is invented: a section the backend
 * did not return renders as unavailable, not as empty success.
 */
import { apiRequest, endpoints } from "../canonical";
import type { KnowledgeSearchData } from "../canonical";
import type { RepositoryObservation } from "./missionApi";

const CAPABILITY_TIMEOUT_MS = 15000;

function isAbort(error: unknown): boolean {
  if (error instanceof DOMException && error.name === "AbortError") return true;
  return error instanceof Error && error.name === "AbortError";
}

/**
 * Bound every contextual read. A backend probe that never answers must become a
 * visible unavailable state, not an indefinite spinner.
 */
async function withTimeout<T>(
  run: (signal: AbortSignal) => Promise<T>,
  ms: number = CAPABILITY_TIMEOUT_MS,
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    return await run(controller.signal);
  } catch (error) {
    if (isAbort(error) || (error instanceof Error && /abort/i.test(error.message))) {
      throw new Error(`The capability did not respond within ${Math.round(ms / 1000)}s.`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

function record(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function rows(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value)
    ? value.filter((item): item is Record<string, unknown> => record(item) !== null)
    : [];
}

function str(value: unknown, max = 400): string {
  return typeof value === "string" ? value.slice(0, max) : "";
}

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export interface LabSessionRow {
  sessionId: string;
  state: string;
  objective: string;
  projectRef: string | null;
  repositoryRef: string | null;
  authorizationRef: string | null;
  updatedAt: string | null;
}

export interface CanvasRead {
  subjectRef: string;
  surfaces: string[];
  readOnly: boolean;
  lab: {
    counts: Record<string, number>;
    sessions: LabSessionRow[];
    agents: number;
    automations: number;
    authority: Record<string, unknown> | null;
  };
  arkana: { threadCount: number };
  weaver: {
    sessions: number;
    runs: number;
    blocked: number;
    failed: number;
    updatedAt: string | null;
    pollMode: string | null;
  };
}

function readSession(row: Record<string, unknown>): LabSessionRow {
  return {
    sessionId: str(row.session_id ?? row.id, 200),
    state: str(row.state, 40) || "UNKNOWN",
    objective: str(row.objective, 400),
    projectRef: str(row.project_ref, 200) || null,
    repositoryRef: str(row.repository_ref, 200) || null,
    authorizationRef: str(row.authorization_ref, 200) || null,
    updatedAt: str(row.updated_at, 60) || null,
  };
}

export function readCanvas(payload: unknown): CanvasRead {
  const root = record(payload);
  const sections = record(root?.sections);
  if (!root || !sections) {
    throw new Error("The unified canvas returned an unrecognised shape.");
  }
  const lab = record(sections["engineering-lab"]) ?? {};
  const arkana = record(sections.arkana) ?? {};
  const weaver = record(sections.weaver) ?? {};
  const countsRaw = record(lab.counts) ?? {};
  const counts: Record<string, number> = {};
  for (const [key, value] of Object.entries(countsRaw)) {
    const parsed = num(value);
    if (parsed !== null) counts[key] = parsed;
  }
  const weaverSessions = rows(weaver.sessions);
  const weaverRuns = rows(weaver.runs);
  const orchestration = record(weaver.orchestration);
  const poll = record(orchestration?.poll);
  return {
    subjectRef: str(root.subject_ref, 200),
    surfaces: Array.isArray(root.surfaces) ? root.surfaces.map((item) => str(item, 60)).filter(Boolean) : [],
    readOnly: root.read_only === true,
    lab: {
      counts,
      sessions: rows(lab.sessions).map(readSession).filter((session) => session.sessionId),
      agents: rows(lab.agents).length,
      automations: rows(lab.automations).length,
      authority: record(lab.authority),
    },
    arkana: {
      threadCount: num(arkana.count) ?? rows(arkana.threads).length,
    },
    weaver: {
      sessions: weaverSessions.length,
      runs: weaverRuns.length,
      blocked: weaverRuns.filter((run) => str(run.state, 40).toUpperCase() === "BLOCKED").length,
      failed: weaverRuns.filter((run) => str(run.state, 40).toUpperCase() === "FAILED").length,
      updatedAt: str(poll?.updated_at, 60) || null,
      pollMode: str(poll?.mode, 20) || null,
    },
  };
}

export function loadCanvas(projectId: string | null): Promise<CanvasRead> {
  const numeric = projectId && /^\d+$/.test(projectId) ? `?project_id=${encodeURIComponent(projectId)}` : "";
  return withTimeout((signal) =>
    apiRequest<unknown>(`${endpoints.canvas}${numeric}`, { signal }).then(readCanvas),
  );
}

export interface KnowledgeStatus {
  notes: number;
  projects: number;
  edges: number;
  timeline: number;
  nodesByType: Array<{ type: string; count: number }>;
  relationships: Array<{ relationship: string; count: number }>;
}

export function readKnowledgeStatus(payload: unknown): KnowledgeStatus {
  const root = record(payload);
  if (!root || Object.keys(root).length === 0) {
    throw new Error("The Knowledge OS status returned an unrecognised shape.");
  }
  const vault = record(root.vault) ?? {};
  const graph = record(root.graph) ?? {};
  const timeline = record(root.timeline) ?? {};
  const nodesByType = record(root.nodes_by_type) ?? {};
  const relationships = record(root.relationships_by_type) ?? {};
  const countOf = (value: unknown): number => num(value) ?? 0;
  return {
    notes: countOf(vault.notes ?? root.total_notes ?? root.notes),
    projects: countOf(vault.projects ?? root.total_projects ?? root.projects),
    edges: countOf(graph.edges ?? root.total_edges ?? root.edges),
    timeline: countOf(timeline.events ?? root.total_timeline ?? root.timeline),
    nodesByType: Object.entries(nodesByType)
      .map(([type, count]) => ({ type, count: countOf(count) }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 12),
    relationships: Object.entries(relationships)
      .map(([relationship, count]) => ({ relationship, count: countOf(count) }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 12),
  };
}

export function loadKnowledgeStatus(): Promise<KnowledgeStatus> {
  return withTimeout((signal) =>
    apiRequest<unknown>(endpoints.knowledgeStatus, { signal }).then(readKnowledgeStatus),
  );
}

export const KNOWLEDGE_SEARCH_MODES = [
  "semantic",
  "fulltext",
  "tag",
  "timeline",
  "project",
  "people",
  "reference",
] as const;

export async function searchKnowledge(
  query: string,
  topK = 12,
  signal?: AbortSignal,
): Promise<KnowledgeSearchData> {
  const payload = await withTimeout((timeoutSignal) =>
    apiRequest<unknown>(endpoints.knowledgeSearch, {
      method: "POST",
      body: JSON.stringify({ query, modes: [...KNOWLEDGE_SEARCH_MODES], top_k: topK }),
      signal: signal ?? timeoutSignal,
    }),
  );
  const root = record(payload);
  if (!root || !Object.values(root).every((value) => Array.isArray(value))) {
    throw new Error("The Knowledge OS search contract returned an unrecognised shape.");
  }
  return payload as KnowledgeSearchData;
}

export interface KnowledgeGraph {
  nodes: number;
  edges: number;
  relationships: Array<{ relationship: string; weight: number }>;
}

export function readKnowledgeGraph(payload: unknown): KnowledgeGraph {
  const root = record(payload);
  if (!root || (!Array.isArray(root.nodes) && !Array.isArray(root.edges))) {
    throw new Error("The Knowledge OS graph returned an unrecognised shape.");
  }
  const edges = rows(root.edges);
  const byRelationship = new Map<string, number>();
  for (const edge of edges) {
    const relationship = str(edge.relationship, 60) || "related";
    const weight = num(edge.weight) ?? 1;
    byRelationship.set(relationship, (byRelationship.get(relationship) ?? 0) + weight);
  }
  return {
    nodes: rows(root.nodes).length,
    edges: edges.length,
    relationships: [...byRelationship.entries()]
      .map(([relationship, weight]) => ({ relationship, weight }))
      .sort((a, b) => b.weight - a.weight)
      .slice(0, 12),
  };
}

export function loadKnowledgeGraph(): Promise<KnowledgeGraph> {
  return withTimeout((signal) =>
    apiRequest<unknown>(endpoints.knowledgeGraph, { signal }).then(readKnowledgeGraph),
  );
}

export interface ProjectRuntime {
  project: { id: string; name: string; status: string } | null;
  tasks: Array<{ id: string; title: string; status: string }>;
  files: Array<{ id: string; name: string }>;
  events: Array<{ id: string; type: string; detail: string }>;
  repositories: Array<{ id: string; name: string }>;
  bindingState: Record<string, string>;
}

export function readProjectRuntime(payload: unknown): ProjectRuntime {
  const root = record(payload);
  if (!root || (!record(root.project) && !record(root.project_store))) {
    throw new Error("The project runtime context returned an unrecognised shape.");
  }
  const project = record(root.project);
  const store = record(root.project_store) ?? {};
  const bindings = record(root.binding_state) ?? {};
  const bindingState: Record<string, string> = {};
  for (const [key, value] of Object.entries(bindings)) {
    if (typeof value === "string") bindingState[key] = value;
  }
  return {
    project: project
      ? { id: str(project.id, 200), name: str(project.name, 200), status: str(project.status, 60) }
      : null,
    tasks: rows(store.tasks).map((task) => ({
      id: str(task.id ?? task.task_id, 200),
      title: str(task.title ?? task.name ?? task.description, 300),
      status: str(task.status, 60) || "unknown",
    })),
    files: rows(store.files).map((file) => ({
      id: str(file.id ?? file.file_id, 200),
      name: str(file.name, 300),
    })),
    events: rows(store.events).map((event) => ({
      id: str(event.id ?? event.event_id, 200),
      type: str(event.event_type ?? event.type, 100),
      detail: str(event.detail ?? event.summary ?? event.payload, 400),
    })),
    repositories: rows(store.repositories).map((repo) => ({
      id: str(repo.id ?? repo.repo_id, 200),
      name: str(repo.name ?? repo.url ?? repo.path, 300),
    })),
    bindingState,
  };
}

/**
 * Validate a `GET /api/lab/engineering/repository` observation.
 *
 * An empty or partial body is not a clean repository: it is an unrecognised
 * contract and must render as unavailable, not as "no changes".
 */
export function readRepositoryObservation(payload: unknown): RepositoryObservation {
  const root = record(payload);
  if (!root || !record(root.repository)) {
    throw new Error("The repository observation returned an unrecognised shape.");
  }
  return payload as RepositoryObservation;
}

export function loadProjectRuntime(projectId: string): Promise<ProjectRuntime> {
  return withTimeout((signal) =>
    apiRequest<unknown>(
      `${endpoints.solspireProjects}/${encodeURIComponent(projectId)}/runtime-context`,
      { signal },
    ).then(readProjectRuntime),
  );
}

export function loadRepositoryObservation(): Promise<RepositoryObservation> {
  return withTimeout((signal) =>
    apiRequest<unknown>(endpoints.labRepository, { signal }).then(readRepositoryObservation),
  );
}

export interface ProjectActivityEvent {
  id: string;
  type: string;
  summary: string;
  /** ISO string when the record carried a parseable time, else null. */
  createdAt: string | null;
}

function isoTime(value: unknown): string | null {
  if (typeof value === "number" && Number.isFinite(value)) {
    const ms = value > 0 && value < 1e12 ? value * 1000 : value;
    const parsed = new Date(ms);
    return Number.isNaN(parsed.getTime()) ? null : parsed.toISOString();
  }
  if (typeof value === "string" && value.trim()) {
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? null : parsed.toISOString();
  }
  return null;
}

/**
 * Validate the canonical project activity stream (`GET
 * /solspire/projects/{id}/events`). An unrecognised body is a contract failure,
 * not an empty activity feed.
 */
export function readProjectEvents(payload: unknown): ProjectActivityEvent[] {
  const root = record(payload);
  if (!root || !Array.isArray(root.events)) {
    throw new Error("The project activity stream returned an unrecognised shape.");
  }
  return rows(root.events).map((event) => ({
    id: str(event.id ?? event.event_id, 200),
    type: str(event.event_type ?? event.type, 100) || "event",
    summary: str(event.summary ?? event.detail, 400),
    createdAt: isoTime(event.created_at ?? event.createdAt),
  }));
}

export function loadProjectEvents(projectId: string): Promise<ProjectActivityEvent[]> {
  return withTimeout((signal) =>
    apiRequest<unknown>(`${endpoints.solspireProjects}/${encodeURIComponent(projectId)}/events`, {
      signal,
    }).then(readProjectEvents),
  );
}

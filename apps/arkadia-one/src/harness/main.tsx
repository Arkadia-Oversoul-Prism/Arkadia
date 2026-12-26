/**
 * Verification harness entry point.
 *
 * It mounts the REAL `ArkadiaOneApp` — the same providers, shell, console,
 * inspector and lenses — against deterministic local fixtures instead of the
 * backend. It exists so the responsive and interaction evidence can be captured
 * without an authenticated session and without touching any real project.
 *
 * Every image produced from this entry point is harness evidence, never an
 * authenticated acceptance run.
 */
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../index.css";
import "../workspace.css";
import "../polish.css";
import "../flagship.css";
import "../empty-state.css";
import "../conversation-header.css";
import "../mobile-touch.css";
import "../files-activity.css";

const NOW = Math.floor(Date.now() / 1000);
const PROJECT_ID = "7f3c2a1e-0000-4000-8000-00000000c0de";
const PROJECT_NAME = "Aurora Continuity";

const MARKDOWN_FILE = [
  "# Aurora continuity brief",
  "",
  "The project binds one identity, one workspace and one evidence trail.",
  "",
  "## Scope",
  "",
  "- Canonical project identity",
  "- Files, knowledge and missions in one console",
  "- Human authorization before any execution",
  "",
  "| Surface | State |",
  "| --- | --- |",
  "| Files | ready |",
  "| Knowledge | ready |",
  "| Missions | awaiting approval |",
].join("\n");

const TXT_FILE = "Plain-text note stored with the project.\nLine two of the note.";

const ARTIFACT_REPLY = [
  "Here is the decision record for the workspace reconciliation, with the supporting table.",
  "",
  "```decision",
  JSON.stringify({
    title: "Reconcile the workspace into one shell",
    decision: "Adopt one three-region workspace shell for Arkana and the project console",
    rationale: ["One identity", "One project model", "One evidence trail"],
    status: "proposed",
  }),
  "```",
  "",
  "| Option | Effort | Risk |",
  "| --- | --- | --- |",
  "| One shell | 3 | low |",
  "| Five surfaces | 8 | high |",
  "",
  "```diagram",
  JSON.stringify({
    nodes: [
      { id: "a", label: "Identity", x: 10, y: 30 },
      { id: "b", label: "Project", x: 50, y: 30 },
      { id: "c", label: "Evidence", x: 90, y: 30 },
    ],
    edges: [
      { from: "a", to: "b" },
      { from: "b", to: "c" },
    ],
  }),
  "```",
].join("\n");

function json(payload: unknown): Response {
  return new Response(JSON.stringify(payload), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

const conversations = [
  {
    id: "conv-aurora-1",
    project_id: PROJECT_ID,
    title: "Workspace reconciliation",
    status: "active",
    messages: [
      { role: "user", content: "Draft a decision record for the workspace reconciliation." },
      { role: "arkana", content: ARTIFACT_REPLY },
    ],
    created_at: NOW - 86_400,
    updated_at: NOW - 1_800,
  },
  {
    id: "conv-aurora-2",
    project_id: PROJECT_ID,
    title: "Evidence review",
    status: "active",
    messages: [
      { role: "user", content: "Which evidence supports the canonical workspace?" },
      { role: "arkana", content: "The bounded run recorded `READ` and `GIT_STATUS` evidence." },
    ],
    created_at: NOW - 172_800,
    updated_at: NOW - 90_000,
  },
];

const files = [
  { id: "file-md", project_id: PROJECT_ID, name: "continuity-brief.md", size: 1840, mime_type: "text/markdown", created_at: NOW - 86_400 },
  { id: "file-txt", project_id: PROJECT_ID, name: "operator-note.txt", size: 96, mime_type: "text/plain", created_at: NOW - 86_400 },
  { id: "file-pdf", project_id: PROJECT_ID, name: "signed-authorization.pdf", size: 24122, mime_type: "application/pdf", created_at: NOW - 86_400 },
];

function fileDetail(id: string) {
  if (id === "file-txt") return { ...files[1], content: TXT_FILE };
  if (id === "file-pdf") return { ...files[2], content: "ARKADIA_PDF_BASE64:JVBERi0xLjQK" };
  return { ...files[0], content: MARKDOWN_FILE };
}

function installFixtures() {
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = (init?.method ?? "GET").toUpperCase();

    if (url.endsWith("/solspire/projects") && method === "GET") {
      return json({
        projects: [{ project_id: PROJECT_ID, name: PROJECT_NAME, status: "active", metadata: { description: "Continuity workstream" } }],
        count: 1,
      });
    }
    if (url.endsWith("/solspire/projects") && method === "POST") {
      return json({ ok: true, project: { id: PROJECT_ID, name: PROJECT_NAME, status: "active" }, integration_health: {} });
    }
    if (url.endsWith("/solspire/workspace")) {
      return json({ workspace: { id: "ws-canonical", display_name: "Canonical", workspace_type: "canonical" } });
    }
    if (url.endsWith("/conversations")) {
      return json({ conversations, count: conversations.length });
    }
    if (url.match(/\/conversations\/[^/]+\/messages$/)) {
      return json({ messages: conversations[0].messages });
    }
    if (url.endsWith("/files")) {
      return json({ files });
    }
    const fileMatch = url.match(/\/files\/([^/]+)$/);
    if (fileMatch && method === "GET") {
      return json(fileDetail(decodeURIComponent(fileMatch[1])));
    }
    if (url.endsWith("/events")) {
      return json({
        events: [
          { id: "e1", project_id: PROJECT_ID, event_type: "project_created", summary: "Project created", created_at: NOW - 86_400 },
          { id: "e2", project_id: PROJECT_ID, event_type: "file_uploaded", summary: "continuity-brief.md uploaded", created_at: NOW - 80_000 },
          { id: "e3", project_id: PROJECT_ID, event_type: "conversation_turn", summary: "Workspace reconciliation · turn recorded", created_at: NOW - 1_800 },
        ],
      });
    }
    if (url.endsWith("/runtime-context")) {
      return json({
        project: { id: PROJECT_ID, name: PROJECT_NAME, status: "active" },
        project_store: {
          tasks: [{ id: "T1", title: "Reconcile the workspace shell", status: "in_progress" }],
          files,
          events: [{ id: "e1", event_type: "project_created", summary: "Project created" }],
          repositories: [{ id: "R1", name: "Arkadia-Oversoul-Prism/Arkadia" }],
        },
        binding_state: { arkana: "PROJECT_CONTEXT_CAPABLE", knowledge: "GRAPH_BOUND" },
      });
    }
    if (url.includes("/api/canvas")) {
      return json({
        subject_ref: "harness",
        surfaces: ["engineering-lab", "arkana", "weaver"],
        read_only: true,
        sections: {
          "engineering-lab": {
            counts: { sessions: 1 },
            sessions: [
              {
                session_id: "SES-7f3c2a1e",
                state: "READY_FOR_REVIEW",
                objective: "Observe the repository for the continuity brief",
                project_ref: PROJECT_ID,
                authorization_ref: "AUTH-9f21c4",
                updated_at: new Date(Date.now() - 600_000).toISOString(),
              },
            ],
            agents: [{ id: "AG-1" }],
            automations: [],
            authority: { capabilities: ["READ", "LIST", "GIT_STATUS"] },
          },
          arkana: { count: 2 },
          weaver: {
            sessions: [{ id: "WS-1" }],
            runs: [{ id: "RUN-1", state: "READY_FOR_REVIEW" }],
            blocked: 0,
            failed: 0,
            orchestration: { poll: { mode: "poll" } },
          },
        },
      });
    }
    if (url.includes("/api/lab/engineering/repository")) {
      return json({
        repository: { branch: "feat/arkadia-one-flagship-workspace", short_head: "1385700e", clean: true },
        changes: { status: "empty", count: 0, files: [] },
      });
    }
    if (url.endsWith("/api/knowledge/status")) {
      return json({ total_notes: 128, total_projects: 4, total_edges: 311, total_timeline: 42 });
    }
    if (url.endsWith("/api/knowledge/graph")) {
      return json({ nodes: [{ id: 1 }, { id: 2 }], edges: [{ relationship: "supports", weight: 3 }] });
    }
    if (url.endsWith("/api/knowledge/search")) {
      return json({
        fulltext: [{ uuid: "note-1", title: "Continuity brief", content: "The canonical workspace binds the project." }],
      });
    }
    if (url.endsWith("/api/commune/threads")) return json({ threads: [] });
    if (url.endsWith("/api/lab/engineering/gateway")) {
      return json({
        local_providers: ["local-echo"],
        remote_providers: ["n_atlas", "gemini"],
        catalog: [
          { provider: "local-echo", model: "echo", config_class: "Local", configured: true, status: "AVAILABLE", dispatchable: false },
          { provider: "n_atlas", model: "N-ATLaS", config_class: "Remote", configured: true, status: "AVAILABLE", dispatchable: true },
          { provider: "gemini", model: "flash", config_class: "Remote", configured: false, status: "UNCONFIGURED" },
        ],
      });
    }
    if (url.endsWith("/api/lab/engineering/agents")) return json({ agents: [] });
    if (url.endsWith("/api/me")) {
      return json({ user: { uid: "harness-identity", email: "harness@test.invalid", display_name: "Harness Identity" } });
    }
    return json({});
  };
}

installFixtures();

async function boot() {
  const { AuthProvider } = await import("../canonical");
  const { ProjectProvider } = await import("../canonical");
  const { ArkadiaOneApp } = await import("../ArkadiaOneApp");
  const root = createRoot(document.getElementById("root") as HTMLElement);
  root.render(
    <StrictMode>
      <AuthProvider>
        <ProjectProvider>
          <ArkadiaOneApp />
        </ProjectProvider>
      </AuthProvider>
    </StrictMode>,
  );
}

void boot();

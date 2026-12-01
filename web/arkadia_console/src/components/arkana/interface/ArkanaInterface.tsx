/**
 * The Arkana Interface — one unified agentic canvas chat UI.
 *
 * Arkana, Weaver, Workspace and the Engineering Lab were four surfaces with
 * four different frames: a conversation shell, an orchestration page, a
 * conversational workspace and a diagnostics page. They read as four products
 * sharing a repository, which is exactly what they were not.
 *
 * This is the one frame all four now render:
 *
 *   ┌──────────────────────────────────────────────────────────────┐
 *   │ Arkadia Chief · entry lens · status                          │
 *   ├───────────────────────────────┬──────────────────────────────┤
 *   │ conversation (the ask)        │ agentic canvas (the work)    │
 *   │ — page-owned or the Chief's   │ — lanes, canvas read, work   │
 *   ├───────────────────────────────┴──────────────────────────────┤
 *   │ expandable panels · composer dock · inspector                │
 *   └──────────────────────────────────────────────────────────────┘
 *
 * It is a *frame*, not an engine. The conversation belongs to the surface
 * that owns it (Arkana's mode engine, the workspace's capability tokens), or
 * to `ChiefConversation` when the surface has none. The chrome — the single
 * navigation column, the header, the identity block — belongs to the one
 * canonical `Shell`; a surface publishes its rail to that shell through
 * `useSurfaceChrome`, so this frame renders no navigation of its own.
 *
 * The layout is `WorkspaceShell`, unchanged: the panels slot, the composer
 * dock, and the inspector as an inline column above 1280px and a sheet below
 * it. Nothing here duplicates it.
 */
import { type ReactNode } from "react";
import { WorkspaceShell } from "../../workspace/WorkspaceShell";
import { CHIEF } from "../../../lib/arkadiaChief";
import { ChiefConversation } from "./ChiefConversation";
import { ArkanaWorkCanvas, type WorkItem } from "./ArkanaWorkCanvas";
import "./arkana-interface.css";

/** The four unified entry lenses, plus the project-scoped SolSpire lens. */
export type ArkanaEntry = "workspace" | "arkana" | "weaver" | "lab" | "solspire";

const ENTRIES: Array<{ id: ArkanaEntry; label: string }> = [
  { id: "workspace", label: "Converse" },
  { id: "arkana", label: "Arkana" },
  { id: "weaver", label: "Weaver" },
  { id: "lab", label: "Lab" },
  { id: "solspire", label: "Project" },
];

export function ArkanaInterface({
  entry,
  children,
  composer,
  canvas,
  panels,
  inspector,
  status,
  work,
}: {
  /** Which lens of the one interface this surface is. */
  entry: ArkanaEntry;
  /** The surface's own conversation. Absent renders the Chief's. */
  children?: ReactNode;
  /** The surface's own composer dock. Absent leaves the Chief's inside its column. */
  composer?: ReactNode;
  /** A surface-specific canvas (Weaver's orchestration, the Lab's evidence). */
  canvas?: ReactNode;
  /** The expandable execution / inspection panels. */
  panels?: ReactNode;
  /** The contextual inspector — live state about the work in front of you. */
  inspector?: ReactNode;
  /** The live status line this lens reports. */
  status?: string;
  /** Work the owning surface reports as in flight. */
  work?: WorkItem[];
}) {
  return (
    <div className="aki-root" data-testid="arkana-interface">
      <header className="aki-chief" data-testid="arkana-interface-chief">
        <span className="aki-chief-orb" aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="aki-chief-name">{CHIEF.name}</p>
          <p className="aki-chief-summary">{CHIEF.summary}</p>
        </div>
        <div className="aki-chief-meta">
          <span className="aki-status" data-testid="arkana-interface-status">
            <span className="aki-status-dot" aria-hidden="true" />
            {status ?? "Online"}
          </span>
          {/* Reading-order labels, not controls: the shell owns navigation, so
              naming the lenses here must not become a second way to move. */}
          <ol className="aki-lenses" aria-label="Unified interface lens">
            {ENTRIES.map((item) => (
              <li
                key={item.id}
                className={"aki-lens " + (item.id === entry ? "is-current" : "")}
                aria-current={item.id === entry ? "true" : undefined}
              >
                {item.label}
              </li>
            ))}
          </ol>
        </div>
      </header>

      <WorkspaceShell panels={panels} composer={composer} inspector={inspector}>
        <div className="aki-split">
          <section className="aki-conversation" aria-label="Conversation">
            {children ?? <ChiefConversation entry={entry} />}
          </section>

          <aside className="aki-canvas" aria-label="Agentic canvas" data-testid="arkana-interface-canvas">
            {canvas ?? <ArkanaWorkCanvas entry={entry} work={work} />}
          </aside>
        </div>
      </WorkspaceShell>
    </div>
  );
}

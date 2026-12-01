/**
 * The Arkana Interface — one conversation, in one frame.
 *
 * Arkana, Weaver, Workspace and the Engineering Lab were four surfaces with
 * four different frames: a conversation shell, an orchestration page, a
 * conversational workspace and a diagnostics page. They read as four products
 * sharing a repository, which is exactly what they were not.
 *
 * This is the one frame all four now render:
 *
 *   ┌──────────────────────────────────────────────────────────────┐
 *   │ conversation — the ask, and the answer to it                   │
 *   ├──────────────────────────────────────────────────────────────┤
 *   │ expandable panels · composer dock · inspector                 │
 *   └──────────────────────────────────────────────────────────────┘
 *
 * It is a *frame*, not an engine. The conversation belongs to the surface
 * that owns it, or to `ChiefConversation` when the surface has none. The
 * chrome — the single navigation column, the header, the identity block —
 * belongs to the one canonical `Shell`; a surface publishes its rail to that
 * shell through `useSurfaceChrome`, so this frame renders no navigation of its
 * own.
 *
 * No banner, no lens strip and no capability inventory: the shell's header
 * already names the surface, and a turn names the capability it is about from
 * the prompt itself (`lib/intent.ts`). The interface never makes the user
 * select a mode, nor read a list of lanes, to find out what they can ask.
 *
 * The layout is `WorkspaceShell`, unchanged: the panels slot, the composer
 * dock, and the inspector as an inline column above 1280px and a sheet below
 * it. Nothing here duplicates it.
 */
import { type ReactNode } from "react";
import { WorkspaceShell } from "../../workspace/WorkspaceShell";
import { ChiefConversation } from "./ChiefConversation";
import "./arkana-interface.css";

/** The four unified entry lenses, plus the project-scoped SolSpire lens. */
export type ArkanaEntry = "workspace" | "arkana" | "weaver" | "lab" | "solspire";

export function ArkanaInterface({
  entry,
  children,
  composer,
  canvas,
  panels,
  inspector,
  status,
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
  /** The live status line this lens reports to the one shell. */
  status?: string;
}) {
  return (
    <div
      className="aki-root"
      data-testid="arkana-interface"
      data-lens={entry}
      data-status={status}
    >
      <WorkspaceShell panels={panels} composer={composer} inspector={inspector}>
        <section className="aki-conversation" aria-label="Conversation">
          {children ?? <ChiefConversation entry={entry} />}
        </section>
        {canvas ? (
          <aside
            className="aki-canvas"
            aria-label="Surface canvas"
            data-testid="arkana-interface-canvas"
          >
            {canvas}
          </aside>
        ) : null}
      </WorkspaceShell>
    </div>
  );
}

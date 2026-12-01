/**
 * The SolSpire project workspace.
 *
 * SolSpire used to be a read-only enterprise page: a lens strip over the
 * project field and four "not yet wired" contracts. It could not *work* on a
 * project — the project workspace lived only in the Workspace surface, so a
 * user who started on SolSpire had to leave it to do anything.
 *
 * This is the same unified Arkana Interface, bound to the selected project:
 *
 *   - the frame, the Chief conversation, the capability lanes and the agentic
 *     canvas are `ArkanaInterface` — the one component Arkana, Weaver, the
 *     Workspace and the Engineering Lab render. There is no second
 *     conversational engine, no second capability list and no second canvas;
 *   - the project scope is `lib/projectContext.tsx` — the one shared answer to
 *     "which project am I in" — so a turn here is recorded against the same
 *     project the Workspace and the Lab are scoped to.
 *
 * It reads and streams. Authorization, execution and acceptance remain the
 * separate human acts they are on every other surface.
 */
import { ArkanaInterface } from "../arkana/interface/ArkanaInterface";

export function ProjectWorkspace({
  projectId,
  projectName,
}: {
  /** The shared project selection, or null when nothing is bound. */
  projectId: string | null;
  projectName: string | null;
}) {
  return (
    <section data-testid="solspire-project-workspace">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <p className="font-mono text-[11px] uppercase tracking-widest text-white/40">
          Project workspace
        </p>
        <p className="font-mono text-[10px] uppercase tracking-widest text-gold/70">
          {projectId ? projectName ?? projectId : "no project selected"}
        </p>
      </div>
      <p className="mb-4 max-w-2xl text-[12px] leading-relaxed text-white/45">
        One interface, every capability. The conversation below is the Arkana Chief's, scoped to
        the selected project; the canvas beside it is the work itself.
      </p>

      <ArkanaInterface
        entry="solspire"
        status={projectId ? projectName ?? "Project" : "Unscoped"}
      />
    </section>
  );
}

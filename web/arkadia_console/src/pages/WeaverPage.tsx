import { NotYetWired } from "../components/ui";
import { WeaverOrchestration } from "../components/weaver/WeaverOrchestration";
// Weaver is a lens of the one unified Arkana Interface, not a separate
// application: the frame supplies the Chief conversation and the agentic
// canvas, and this surface contributes its orchestration view and the honest
// statement of the acts it does not wire.
import { ArkanaInterface } from "../components/arkana/interface/ArkanaInterface";

/**
 * Weaver — governed execution and orchestration.
 *
 * The surface composes the real read models (approval ledger, canonical work
 * loop, session ladder with runs/events/evidence/artifacts, deployed agents) and
 * declares the orchestration dimensions the contracts do not publish. It does
 * not invent workers, progress or telemetry, and it wires no mutating act:
 * authorizing, executing and transitioning are human decisions taken on the
 * Engineering Lab's mission workspace, not here.
 */
export function WeaverPage() {
  return (
    <ArkanaInterface
      entry="weaver"
      canvas={<WeaverOrchestration />}
      status="Governed orchestration"
    >
      <div className="space-y-4">
        <div className="mx-auto max-w-3xl">
          <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-white/35">Weaver lens</p>
          <h1 className="mt-1 font-display text-[24px] leading-tight text-white/90">Weaver</h1>
          <p className="mt-2 max-w-2xl text-[13px] leading-relaxed text-white/55">
            Governed execution and orchestration. Proposal, approval, execution, and verification
            remain distinct stages — the orchestration view beside this conversation is the same
            read-only one it always was.
          </p>
        </div>

        <div className="mx-auto max-w-3xl">
          <NotYetWired
            contract="/api/lab/engineering/sessions/{id}/execute"
            note="Authorize, execute, transition, and run-agent are mutating Lab-state acts on the session view beside this conversation. They require a human decision and are not wired to this read-only surface — an approval is not an execution, and a run at the review boundary is not acceptance."
          />
        </div>
      </div>
    </ArkanaInterface>
  );
}

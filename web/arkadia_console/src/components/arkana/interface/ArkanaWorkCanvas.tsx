/**
 * The agentic canvas — the right-hand region of the unified interface.
 *
 * This is the "canvas" half of an agentic canvas chat: the conversation is
 * what you ask, the canvas is what the work *is* — the lanes the Chief can
 * reach, the unified read over Arkana / Weaver / Engineering Lab, and the
 * artifacts those surfaces already produced.
 *
 * Nothing here is invented:
 *
 *   - the lanes are the capability registry (`lib/capabilities.ts`), each with
 *     its own verified/unverified state and the token that scopes a turn. A
 *     lane is a *contract*, not a spawned process, and the note under the list
 *     says so;
 *   - the unified read is `CanvasOrchestration`, the existing AO-006 consumer
 *     of `GET /api/canvas`. It is composed, never re-implemented: one read,
 *     one honest empty/unavailable state, no second polling loop;
 *   - "in flight" is whatever the owning surface passes in — the canvas never
 *     guesses that work is running.
 */
import { CHIEF_CAPABILITIES, CHIEF_DOMAIN_LABEL } from "../../../lib/arkadiaChief";
import { CanvasOrchestration } from "../../weaver/CanvasOrchestration";

export interface WorkItem {
  id: string;
  label: string;
  state: "queued" | "running" | "blocked" | "done";
}

const STATE_CLASS: Record<WorkItem["state"], string> = {
  queued: "aki-state-queued",
  running: "aki-state-running",
  blocked: "aki-state-blocked",
  done: "aki-state-done",
};

export function ArkanaWorkCanvas({
  entry,
  work,
}: {
  /** The interface lens in view, named so the canvas states its own scope. */
  entry: string;
  /** Work the owning surface reports as in flight. Absent means none. */
  work?: WorkItem[];
}) {
  return (
    <div className="aki-work" data-testid="arkana-work-canvas">
      <section className="aki-work-section">
        <p className="aki-eyebrow">Agent lanes</p>
        <ul className="aki-lanes">
          {CHIEF_CAPABILITIES.map((capability) => (
            <li key={capability.id} className="aki-lane" data-testid={`arkana-lane-${capability.token}`}>
              <span className="aki-lane-token">@{capability.token}</span>
              <span className="aki-lane-label">{capability.label}</span>
              <span
                className={
                  "aki-lane-state " +
                  (capability.status === "verified" ? "is-verified" : "is-unverified")
                }
              >
                {capability.status}
              </span>
              <span className="aki-lane-domain">{CHIEF_DOMAIN_LABEL[capability.domain]}</span>
            </li>
          ))}
        </ul>
        <p className="aki-note">
          A lane names a verified contract, not a running process. A turn scopes itself with the
          lane's token; it does not start, authorize or accept anything.
        </p>
      </section>

      {work && work.length > 0 ? (
        <section className="aki-work-section" data-testid="arkana-work-in-flight">
          <p className="aki-eyebrow">In flight · {entry}</p>
          <ul className="aki-work-list">
            {work.map((item) => (
              <li key={item.id} className="aki-work-item">
                <span className={"aki-work-dot " + STATE_CLASS[item.state]} aria-hidden="true" />
                <span className="min-w-0 break-words">{item.label}</span>
                <span className="aki-lane-state">{item.state}</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="aki-work-section">
        <p className="aki-eyebrow">Unified canvas</p>
        <CanvasOrchestration />
      </section>
    </div>
  );
}

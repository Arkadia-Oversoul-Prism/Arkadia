/**
 * Prompt intent analysis — the one place a turn decides *which capability* it
 * is about.
 *
 * The Arkana surface used to ask the user to pick one of four operating modes
 * (Research / Reason / Create / Plan) before they could type anything, and the
 * capability behind the turn was whatever the last button press said. That made
 * the conversation a mode picker: the answer was scoped by a control, not by
 * the question.
 *
 * This module reads the prompt and names the lens and the capability it is
 * about, so the surface never asks the user to select identity, authority or
 * scope by hand.
 *
 * What this is, stated plainly:
 *
 *   - it is a **lexical reading of the prompt**, computed on the client. It is
 *     not a model call and not a backend classification, so it cannot know
 *     anything the words do not say;
 *   - the capability it can pick is the *existing* registry
 *     (`lib/capabilities.ts`) — the same verified, dispatchable set the
 *     composer already offers as `@token`. This module declares no capability
 *     of its own and reaches no endpoint directly;
 *   - a prompt that names no capability is scoped to its **lens only**. It is
 *     never silently attributed to a tool it did not ask for;
 *   - the reading is *stated in the UI* (the detected lens and capability are
 *     shown before and on the turn), so a wrong reading is visible rather than
 *     hidden behind an automatic dispatch.
 *
 * It only reads. Authorizing, executing and accepting remain separate human
 * acts on their own governed surfaces.
 */
import { CAPABILITIES, type Capability } from "./capabilities";

/** The four lenses a conversational turn can be read as. */
export type IntentLens = "research" | "reason" | "create" | "plan";

export interface IntentLensDef {
  id: IntentLens;
  label: string;
  /** How a turn read as this lens is answered. Shown in the UI, not hidden. */
  scope: string;
  /** The words the reading is decided on, declared once here. */
  signals: string[];
}

/**
 * The lenses, in tie-break order.
 *
 * The order is load-bearing: when two lenses score the same, the earlier one
 * wins, so the reading is deterministic rather than dependent on iteration
 * order.
 */
export const INTENT_LENSES: IntentLensDef[] = [
  {
    id: "research",
    label: "Research",
    scope:
      "Answer from the accessible Knowledge OS corpus, with the retrieved records kept visible as evidence. No external source is invented.",
    signals: [
      "research",
      "search",
      "find",
      "look up",
      "source",
      "sources",
      "evidence",
      "corpus",
      "knowledge os",
      "cite",
      "citation",
      "retrieved",
      "records",
      "documentation",
    ],
  },
  {
    id: "plan",
    label: "Plan",
    scope:
      "Turn the objective into sequenced steps, dependencies and verification points. A recommendation is not an authorized execution.",
    signals: [
      "plan",
      "roadmap",
      "milestone",
      "milestones",
      "sequence",
      "sequenced",
      "step",
      "steps",
      "schedule",
      "dependency",
      "dependencies",
      "phase",
      "phases",
      "deliver",
      "backlog",
    ],
  },
  {
    id: "create",
    label: "Create",
    scope:
      "Shape the request into structured writing or an artifact. Nothing is saved, published or executed by writing it.",
    signals: [
      "write",
      "draft",
      "compose",
      "create",
      "outline",
      "summarise",
      "summarize",
      "rewrite",
      "generate",
      "copy",
      "story",
      "email",
      "brief",
      "artifact",
    ],
  },
  {
    id: "reason",
    label: "Reason",
    scope:
      "Examine assumptions, compare alternatives and explain the logic. Evidence and inference are kept apart.",
    signals: [
      "why",
      "reason",
      "explain",
      "analyse",
      "analyze",
      "compare",
      "trade-off",
      "tradeoff",
      "assumption",
      "assumptions",
      "risk",
      "risks",
      "decide",
      "decision",
      "logic",
      "difference",
      "better",
    ],
  },
];

/** The lens a prompt is read as when no signal matches. */
export const DEFAULT_LENS: IntentLens = "reason";

export interface Intent {
  /** The lens the turn is answered from. */
  lens: IntentLens;
  /** The lens definition above, so the UI never restates a label. */
  lensDef: IntentLensDef;
  /**
   * The capability the prompt names, from the one registry.
   *
   * `null` means the prompt named no capability: the turn is scoped to its lens
   * only, rather than being attributed to a tool the user did not ask for.
   */
  capability: Capability | null;
  /** The bounded scope statement carried into the turn. */
  scope: string;
}

/**
 * The capabilities intent analysis may route to.
 *
 * The same filter the composer applies: a capability that is verified **and**
 * dispatchable. An entry that is verified but automatic (`dispatchable: false`)
 * is not a conversational action, so reading it from a prompt would claim a
 * dispatch that cannot happen.
 */
const ROUTABLE: Capability[] = CAPABILITIES.filter(
  (c) => c.status === "verified" && c.dispatchable !== false,
);

function score(text: string, signals: string[]): number {
  return signals.reduce((total, signal) => (text.includes(signal) ? total + 1 : total), 0);
}

/** Words that name a capability: its token, its label and its domain. */
function capabilityWords(capability: Capability): string[] {
  return [
    "@" + capability.token,
    capability.token,
    capability.label.toLowerCase(),
    capability.domain,
  ];
}

/**
 * Read a prompt as a lens and, when it names one, a capability.
 *
 * Deterministic: the same prompt always reads the same way, because the lens is
 * the highest-scoring `INTENT_LENSES` entry and ties resolve to its declared
 * order.
 */
export function analyzeIntent(message: string): Intent {
  const text = " " + message.toLowerCase().replace(/\s+/g, " ") + " ";

  let lensDef = INTENT_LENSES.find((lens) => lens.id === DEFAULT_LENS) ?? INTENT_LENSES[0];
  let best = 0;
  for (const lens of INTENT_LENSES) {
    const hits = score(text, lens.signals);
    if (hits > best) {
      best = hits;
      lensDef = lens;
    }
  }

  let capability: Capability | null = null;
  let capabilityScore = 0;
  for (const candidate of ROUTABLE) {
    const hits = score(text, capabilityWords(candidate));
    if (hits > capabilityScore) {
      capabilityScore = hits;
      capability = candidate;
    }
  }

  const scope = capability
    ? `Lens ${lensDef.label.toLowerCase()} · capability ${capability.label} (@${capability.token})`
    : `Lens ${lensDef.label.toLowerCase()} · no capability named`;

  return { lens: lensDef.id, lensDef, capability, scope };
}

/**
 * The bounded preamble a turn carries.
 *
 * It names the lens, the scope statement the surface answered from, and — when
 * one was named — the capability registry entry with its surface and boundary.
 * It is a *scope statement*, not a corpus: the model is told what the turn is
 * about, not handed records.
 */
export function intentPreamble(intent: Intent, message: string): string {
  const lines = [
    "ARKANA INTENT",
    "Lens: " + intent.lensDef.label + ".",
    intent.lensDef.scope,
  ];
  if (intent.capability) {
    lines.push(
      "Capability: " + intent.capability.label + " (@" + intent.capability.token + ").",
      intent.capability.summary,
      "Contract: " + intent.capability.endpoint.toString() + " · read by " + intent.capability.surface + ".",
    );
  } else {
    lines.push(
      "No capability was named by this prompt, so this turn reads the conversation only.",
    );
  }
  lines.push("Task: " + message);
  return lines.join("\n");
}

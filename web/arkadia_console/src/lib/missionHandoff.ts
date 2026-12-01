/**
 * The instruction → mission handoff.
 *
 * The unified interface closed the *frame* gap: Arkana, the Workspace, Weaver
 * and the Lab now render one shell. It did not close the *loop* gap. The Chief
 * could read and stream, and the Lab could create, authorize and execute a
 * mission — but nothing carried an instruction from the conversation into the
 * mission form. The Lab's objective was a hardcoded default
 * ("Read-only investigation of repository entry points"), so the founder's
 * sentence never reached the substrate. The mandate's first acceptance test —
 * one natural-language instruction creates a persistent engineering mission —
 * was therefore not demonstrable, even though every individual step worked.
 *
 * This module is that missing link, and it is deliberately the smallest one
 * that closes the loop without collapsing a boundary:
 *
 *   - it carries a **draft**, never a session. A handoff writes an objective
 *     and a target list into `sessionStorage` and navigates to the Lab. It
 *     creates nothing, authorizes nothing and executes nothing;
 *   - the Lab **seeds its form** from the draft and then discards it. The
 *     operator still presses Create mission, then Authorize, then Execute —
 *     three distinct human acts against three distinct endpoints, exactly as
 *     before. A handoff that auto-created a session would turn a human
 *     decision into a side effect of typing, which is the one thing the
 *     mission workspace exists to prevent;
 *   - it is **scoped to the identity that wrote it**. A draft left by one
 *     operator is not offered to another, because an objective is a statement
 *     of intent and intent is not transferable;
 *   - it **expires**. A draft is a proposal about what to do next, not a
 *     durable record; a stale one would silently pre-fill a form days later.
 *
 * Nothing here is a store of record. The mission's own state lives in the
 * substrate (`lab/engineering_lab/`), and the session id is the only identity
 * that matters once Create mission succeeds.
 */

/** The key a draft is written under. Versioned so a shape change cannot be
 *  read as the previous shape. */
const DRAFT_KEY = "arkadia.mission.draft.v1";

/** How long a draft stays offerable. Long enough to cross a navigation and a
 *  sign-in round trip; short enough that it is never a stale instruction. */
const DRAFT_TTL_MS = 30 * 60 * 1000;

/** A proposed mission, as the conversation left it. */
export interface MissionDraft {
  /** The instruction, verbatim. Never rewritten, summarised or "cleaned up" —
   *  the operator must be able to see that the mission says what they said. */
  objective: string;
  /** The paths the instruction named, if any. Empty means the operator picks. */
  targets: string[];
  /** The identity that proposed it. A draft is not offered across identities. */
  uid: string;
  /** When it was proposed, for expiry. */
  at: number;
  /** The surface it came from, so the Lab can say where it came from. */
  from: string;
}

/** The shape actually persisted. Kept separate from `MissionDraft` so a
 *  malformed or older payload is rejected rather than half-read. */
interface StoredDraft extends MissionDraft {
  v: 1;
}

function storage(): Storage | null {
  try {
    // `sessionStorage` rather than `localStorage`: a draft is about the tab the
    // operator is working in, and it should not outlive that tab.
    return typeof window === "undefined" ? null : window.sessionStorage;
  } catch {
    // A browser with storage disabled is not an error — the handoff simply
    // does not persist, and the Lab opens with its own default.
    return null;
  }
}

/**
 * Propose a mission from a conversation turn.
 *
 * Returns the draft it wrote, or `null` when storage is unavailable. A `null`
 * return is not a failure the caller must report as one: the navigation still
 * happens, and the Lab still works — it just opens unseeded.
 */
export function proposeMission(
  objective: string,
  targets: string[],
  uid: string,
  from: string,
): MissionDraft | null {
  const cleaned = objective.trim();
  if (!cleaned) return null;

  const draft: StoredDraft = {
    v: 1,
    objective: cleaned,
    targets: targets.map((t) => t.trim()).filter(Boolean),
    uid,
    at: Date.now(),
    from,
  };

  const store = storage();
  if (!store) return draft;
  try {
    store.setItem(DRAFT_KEY, JSON.stringify(draft));
  } catch {
    // Quota or a locked store: the draft is still returned so the caller can
    // navigate, it just will not survive the page change.
    return draft;
  }
  return draft;
}

/**
 * Read the draft this identity may still act on.
 *
 * Returns `null` when there is none, when it belongs to another identity, when
 * it has expired, or when the stored payload is not the shape this version
 * writes. Every one of those is a normal outcome, not an error: the Lab opens
 * with its own default and the operator types their own objective.
 */
export function readMissionDraft(uid: string | null): MissionDraft | null {
  if (!uid) return null;
  const store = storage();
  if (!store) return null;

  let raw: string | null = null;
  try {
    raw = store.getItem(DRAFT_KEY);
  } catch {
    return null;
  }
  if (!raw) return null;

  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return null;
  }

  if (!isStoredDraft(parsed)) return null;
  if (parsed.uid !== uid) return null;
  if (Date.now() - parsed.at > DRAFT_TTL_MS) {
    clearMissionDraft();
    return null;
  }

  return {
    objective: parsed.objective,
    targets: parsed.targets,
    uid: parsed.uid,
    at: parsed.at,
    from: parsed.from,
  };
}

/**
 * Discard the draft.
 *
 * Called by the Lab the moment it seeds its form, so a reload does not
 * re-apply an instruction the operator has already seen and possibly edited.
 * A draft is consumed once, like a proposal that has been read.
 */
export function clearMissionDraft(): void {
  const store = storage();
  if (!store) return;
  try {
    store.removeItem(DRAFT_KEY);
  } catch {
    // Nothing to do: an unremovable draft expires on its own.
  }
}

/** A structural check, so a payload from another version is rejected whole. */
function isStoredDraft(value: unknown): value is StoredDraft {
  if (typeof value !== "object" || value === null) return false;
  const d = value as Record<string, unknown>;
  return (
    d.v === 1 &&
    typeof d.objective === "string" &&
    d.objective.trim().length > 0 &&
    Array.isArray(d.targets) &&
    d.targets.every((t) => typeof t === "string") &&
    typeof d.uid === "string" &&
    typeof d.at === "number" &&
    typeof d.from === "string"
  );
}

/**
 * Pull the paths an instruction names.
 *
 * Deliberately conservative: it recognises a path-shaped token (a segment with
 * a dot-extension, or a slash-separated path) and nothing else. It does not
 * guess, does not expand a directory, and does not invent a target the
 * operator did not write. An instruction naming no path yields an empty list,
 * and the Lab leaves its own default in place for the operator to edit.
 */
export function targetsFromInstruction(instruction: string): string[] {
  const tokens = instruction.split(/[\s,;]+/);
  const found: string[] = [];
  for (const token of tokens) {
    const cleaned = token.replace(/^[`'"(]+|[`'").,;:]+$/g, "");
    if (!cleaned) continue;
    const looksLikePath =
      /^[\w.-]+\/[\w./-]+$/.test(cleaned) || /^[\w-]+\.[A-Za-z0-9]{1,8}$/.test(cleaned);
    if (looksLikePath && !found.includes(cleaned)) found.push(cleaned);
  }
  return found;
}

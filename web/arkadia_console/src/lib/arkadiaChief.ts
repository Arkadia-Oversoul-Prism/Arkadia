/**
 * Arkadia Chief — one conversational orchestrator over every Arkadia capability.
 *
 * The console presented Arkana, Weaver, Workspace and the Engineering Lab as
 * four destinations with four different conversational frames (or none at all).
 * The Chief is the *one* intelligence the unified interface speaks to: a single
 * conversational front door that names every capability the product verifies and
 * routes a turn to the contract behind it.
 *
 * This is a *declaration*, not a store and not a second registry:
 *
 *   - the capability list is `lib/capabilities.ts`, the one registry that maps
 *     a `@token` to a verified endpoint and the surface that already reads it.
 *     This module only groups it for the canvas and composes the preamble a
 *     turn carries; it never adds a capability of its own;
 *   - the status of a capability is the registry's `status` field verbatim. A
 *     capability whose contract is not serviceable is reported as unverified,
 *     never as an available lane.
 *
 * The Chief originates no authority. It can describe, retrieve, plan and
 * synthesize; authorizing, executing and accepting remain separate human acts
 * recorded on their own governed surfaces.
 */
import { CAPABILITIES, type Capability, type CapabilityDomain } from "./capabilities";

export const CHIEF = {
  name: "Arkadia Chief",
  role: "Orchestrator",
  summary:
    "One conversation reaches every capability Arkadia verifies — research, orchestration, engineering and the knowledge field.",
  /** Where the Chief's authority ends, stated wherever it is introduced. */
  boundary:
    "The Chief proposes and reads. Authorizing, executing and accepting remain separate human acts.",
} as const;

/** The domain labels the canvas groups capability lanes under. */
export const CHIEF_DOMAIN_LABEL: Record<CapabilityDomain, string> = {
  engineering: "Engineering Lab",
  knowledge: "Knowledge OS",
  missions: "Missions",
  workspace: "Workspace",
};

/** Every capability the Chief can reach — the one registry, unmodified. */
export const CHIEF_CAPABILITIES: Capability[] = CAPABILITIES;

/** The verified capabilities, in registry order. */
export const CHIEF_VERIFIED: Capability[] = CAPABILITIES.filter((c) => c.status === "verified");

/**
 * The bounded operating context a turn carries.
 *
 * It names the surface the user is looking at and, when a project is active,
 * that project — never a corpus. An unbounded dump would make every turn
 * expensive and would leak one scope into another; a stated scope keeps the
 * answer attributable to what the user is actually looking at.
 */
export function chiefPreamble(entry: string, projectName?: string | null): string {
  const lines = [
    "ARKADIA CHIEF — UNIFIED INTERFACE",
    "You are the Arkana Chief speaking from the one unified agentic canvas.",
    "Surface in view: " + entry + ".",
    projectName
      ? "Active project: " + projectName + " (this turn is scoped to that project)."
      : "No project is active, so this turn is unscoped.",
    "Available capabilities: " + CHIEF_VERIFIED.map((c) => "@" + c.token).join(", ") + ".",
    CHIEF.boundary,
  ];
  return lines.join("\n");
}

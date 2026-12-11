/**
 * Reading the project runtime contract, and the binding vocabulary around it.
 *
 * `runtime-context` returns `project.runtime_contract` as an object, and the
 * canvas used to render `JSON.stringify(contract)` into a single `Facts` row.
 * On the canonical origin that produced a ~1.1k-character brace soup as ordinary
 * body text — the first thing a reader saw, in the place where the project's
 * identity and readiness belong.
 *
 * These are pure functions so the parse is testable without a browser: nothing
 * here reads, mutates or infers. A field the contract does not carry is reported
 * as absent; a field whose value this module does not recognise is passed through
 * verbatim rather than dropped.
 */

/** How a contract value was delivered. */
export type ContractKind = "absent" | "opaque" | "object";

export interface ContractField {
  label: string;
  value: string;
}

export interface ContractModule {
  name: string;
  state: string;
  /** `true` when the state says the module still needs a live check. */
  unverified: boolean;
}

export interface RuntimeContractView {
  kind: ContractKind;
  /** Identity: template id/version and contract version. */
  identity: ContractField[];
  /** Capabilities the template requested (names only — they are a request). */
  capabilities: string[];
  /** Runtime modules and the state each reports. */
  modules: ContractModule[];
  /** Verification declarations, including the "configuration is not proof" flag. */
  verification: ContractField[];
  /** Governance requirements. */
  governance: ContractField[];
  /** Keys this module does not model, rendered verbatim. */
  additional: ContractField[];
  /** The contract exactly as served, for the diagnostics disclosure. */
  raw: string;
}

const IDENTITY_KEYS = ["template_id", "template_version", "contract_version"] as const;

/** `requires_live_probe` -> "Requires live probe"; `UNKNOWN` stays "UNKNOWN". */
export function humanise(value: string): string {
  if (value === "UNKNOWN" || value === "UNAVAILABLE") return value;
  const spaced = value.replace(/[_-]+/g, " ").trim();
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function scalar(value: unknown): string {
  if (value === null) return "null";
  if (value === undefined) return "absent";
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value === "string") return value;
  if (typeof value === "number") return String(value);
  if (Array.isArray(value)) return value.map((entry) => scalar(entry)).join(", ");
  return JSON.stringify(value);
}

/**
 * A module state is *unverified* when it declares that a live check is still
 * required. Nothing else in the contract can promote it to verified: the
 * contract carries configuration, not an observation.
 */
export function stateIsUnverified(state: string): boolean {
  return /requires_live|requires_verification|not_verified|unverified/i.test(state);
}

function modules(value: unknown): ContractModule[] {
  if (!isRecord(value)) return [];
  return Object.entries(value).map(([name, entry]) => {
    if (isRecord(entry)) {
      const reported = typeof entry.state === "string" ? entry.state : scalar(entry.state);
      const display = typeof entry.name === "string" && entry.name !== name ? `${name} → ${entry.name}` : name;
      return { name: display, state: reported, unverified: stateIsUnverified(reported) };
    }
    const reported = scalar(entry);
    return { name, state: reported, unverified: stateIsUnverified(reported) };
  });
}

/**
 * Flatten a declaration group into rows.
 *
 * A nested object is expanded into `prefix + key` rows instead of being
 * stringified: the whole point of this module is that a contract is not a blob
 * of JSON rendered as prose. A leaf keeps its own label and value.
 */
function declarationRows(value: unknown, prefix: string): ContractField[] {
  if (isRecord(value)) {
    return Object.entries(value).flatMap(([key, entry]) =>
      isRecord(entry) ? declarationRows(entry, `${prefix}${key}.`) : [{ label: `${prefix}${key}`, value: scalar(entry) }],
    );
  }
  if (value === undefined) return [];
  return [{ label: prefix.replace(/\.$/, "") || "value", value: scalar(value) }];
}

/**
 * Read `project.runtime_contract` into a display model.
 *
 * - absent (`null`/`undefined`/empty) -> `kind: "absent"`, nothing rendered as a
 *   zero;
 * - a string or array -> `kind: "opaque"` with the value preserved verbatim;
 * - an object -> the structured model, with unmodelled keys kept in `additional`.
 */
export function readRuntimeContract(value: unknown): RuntimeContractView {
  const empty: RuntimeContractView = {
    kind: "absent",
    identity: [],
    capabilities: [],
    modules: [],
    verification: [],
    governance: [],
    additional: [],
    raw: "",
  };

  if (value === null || value === undefined) return empty;
  if (typeof value === "string") {
    return { ...empty, kind: value.trim() ? "opaque" : "absent", raw: value };
  }
  if (!isRecord(value)) {
    return { ...empty, kind: "opaque", raw: JSON.stringify(value, null, 2) ?? String(value) };
  }

  const known = new Set<string>([
    ...IDENTITY_KEYS,
    "requested_capabilities",
    "runtime",
    "verification",
    "governance",
    "domain",
  ]);

  const identity: ContractField[] = IDENTITY_KEYS.filter((key) => key in value).map((key) => ({
    label: key,
    value: scalar(value[key]),
  }));

  const capabilities = Array.isArray(value.requested_capabilities)
    ? value.requested_capabilities.map((entry) => scalar(entry))
    : [];

  const verification = declarationRows(value.verification, "");
  // `domain` is a top-level declaration on the canonical template (not nested
  // inside `governance`), so it is folded into the same group with a `domain.`
  // prefix rather than left as an unmodelled key rendered as a JSON blob.
  const governance = [
    ...declarationRows(value.governance, ""),
    ...declarationRows(value.domain, "domain."),
  ];

  const additional = Object.entries(value)
    .filter(([key]) => !known.has(key))
    .flatMap(([key, entry]) => declarationRows(entry, `${key}.`));

  return {
    kind: "object",
    identity,
    capabilities,
    modules: modules(value.runtime),
    verification,
    governance,
    additional,
    raw: JSON.stringify(value, null, 2),
  };
}

/* ── Binding vocabulary ────────────────────────────────────────────────────── */

export type BindingTone = "unknown" | "bound" | "unavailable";

/**
 * The served `binding_state` values are machine codes. They are preserved as
 * codes (the chip keeps the raw token) and given a readable label here.
 *
 * `PROJECT_STORE_BOUND` means a store is bound. It does **not** mean the module
 * behind it has performed its operation — no probe is published on this
 * contract — so no code maps to "verified operational".
 */
const BINDING_READABLE: Record<string, string> = {
  UNKNOWN: "Unknown",
  UNAVAILABLE: "Unavailable",
  SUBJECT_WORKSPACE_BOUND: "Workspace bound",
  SUBJECT_WORKSPACE_BOUND_NOT_PROJECT_BOUND: "Workspace bound · not project-bound",
  PROJECT_SCOPED_MATCHES: "Project-scoped records",
  PROJECT_STORE_BOUND: "Project store bound",
  ENGINEERING_LAB_PROJECT_BOUND: "Lab bound to project",
  PROJECT_CONTEXT_CAPABLE: "Context-capable",
  PROJECT_BOUND: "Project bound",
};

/**
 * Short display labels for the declaration keys the canonical templates use.
 *
 * `Facts` caps its label track at 10rem, and these keys are 30-55 characters of
 * snake case — rendered verbatim they wrap to three lines and break the row
 * alignment of every neighbouring reading. The value already carries the full
 * meaning ("yes — template configuration is not live proof"), so the label is a
 * short handle. An unmodelled key falls back to its humanised form, and the raw
 * key remains in the diagnostics document.
 */
const CONTRACT_LABEL: Record<string, string> = {
  contract: "contract",
  endpoint: "endpoint",
  template_configuration_is_not_live_proof: "live proof",
  project_scope_required: "project scope",
  human_authorization_required_for_consequential_actions: "human authorization",
  "domain.module": "domain module",
  "domain.state": "domain state",
};

export function contractFieldLabel(key: string): string {
  return CONTRACT_LABEL[key] ?? humanise(key);
}

export function bindingLabel(code: string): string {
  return BINDING_READABLE[code] ?? humanise(code);
}

export function bindingTone(code: string): BindingTone {
  if (code === "UNKNOWN") return "unknown";
  if (code === "UNAVAILABLE") return "unavailable";
  return "bound";
}

/* ── Resource counts ──────────────────────────────────────────────────────── */

export type StoreState = "counted" | "absent";

export interface StoreSummary {
  /** `null` when the contract did not publish a list at all. */
  count: number | null;
  state: StoreState;
}

/**
 * A bounded list's length, or `absent` when the projection did not carry one.
 *
 * The distinction is the point: `0` means "the store answered and holds no
 * records", `absent` means "this read did not publish the list". Rendering both
 * as `0` would turn an unreadable source into a claim about the project.
 */
export function storeSummary(value: unknown): StoreSummary {
  return Array.isArray(value) ? { count: value.length, state: "counted" } : { count: null, state: "absent" };
}

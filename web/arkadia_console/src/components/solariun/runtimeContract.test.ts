/**
 * The runtime contract parse, and the binding vocabulary.
 *
 * These are the behaviours the Solariun canvas now depends on. Each case is a
 * claim the canvas makes to the reader, so each is pinned here:
 *
 *  - a contract is summarised, not dumped, and nothing in it is dropped;
 *  - a declaration that still needs a live check is reported as unverified —
 *    the contract cannot promote itself to "verified operational";
 *  - `0` records and an unpublished list are different states;
 *  - an absent contract is stated as absent, not as an empty one.
 *
 * Negative controls are included where a permissive implementation would pass:
 * `bindingTone("PROJECT_STORE_BOUND")` must NOT be a verified-operational tone,
 * and `storeSummary(undefined)` must NOT report a count.
 */
import { describe, expect, it } from "vitest";
import {
  bindingLabel,
  bindingTone,
  contractFieldLabel,
  humanise,
  readRuntimeContract,
  stateIsUnverified,
  storeSummary,
} from "./runtimeContract";

/** The canonical template contract, as served for `eden-food-systems`. */
const CANONICAL = {
  contract_version: "1",
  template_id: "eden-food-systems",
  template_version: "1.0.0",
  requested_capabilities: ["files", "knowledge", "conversations", "tasks", "daily_pulse"],
  runtime: {
    operational_engine: { name: "weaver", state: "requires_live_probe" },
    conversation_interface: { name: "arkana", state: "requires_live_probe" },
    sandbox: { required: true, state: "disposable_container_candidate_patch_v1" },
  },
  verification: {
    contract: "solspire.integration-health.v1",
    endpoint: "/solspire/projects/{project_id}/integration-health",
    template_configuration_is_not_live_proof: true,
  },
  governance: {
    project_scope_required: true,
    human_authorization_required_for_consequential_actions: true,
  },
  // Top level on the served payload, not nested inside `governance`.
  domain: { module: "living_larder", state: "requires_live_capability_verification" },
};

describe("readRuntimeContract", () => {
  it("structures the canonical contract instead of dumping it", () => {
    const view = readRuntimeContract(CANONICAL);

    expect(view.kind).toBe("object");
    expect(view.identity).toEqual([
      { label: "template_id", value: "eden-food-systems" },
      { label: "template_version", value: "1.0.0" },
      { label: "contract_version", value: "1" },
    ]);
    expect(view.capabilities).toHaveLength(5);
    expect(view.modules.map((m) => m.name)).toEqual([
      "operational_engine → weaver",
      "conversation_interface → arkana",
      "sandbox",
    ]);
    // The raw document is preserved verbatim for the diagnostics disclosure.
    expect(JSON.parse(view.raw)).toEqual(CANONICAL);
  });

  it("marks a module that still requires a live check as unverified", () => {
    const view = readRuntimeContract(CANONICAL);
    const weaver = view.modules.find((m) => m.name.includes("weaver"));
    const sandbox = view.modules.find((m) => m.name === "sandbox");

    expect(weaver?.unverified).toBe(true);
    expect(weaver?.state).toBe("requires_live_probe");
    // A sandbox candidate is not a live probe either, but it does not claim one.
    expect(sandbox?.unverified).toBe(false);
  });

  it("keeps the verification and governance declarations readable", () => {
    const view = readRuntimeContract(CANONICAL);
    const verification = Object.fromEntries(view.verification.map((f) => [f.label, f.value]));
    const governance = Object.fromEntries(view.governance.map((f) => [f.label, f.value]));

    expect(verification.template_configuration_is_not_live_proof).toBe("yes");
    expect(verification.contract).toBe("solspire.integration-health.v1");
    expect(governance.human_authorization_required_for_consequential_actions).toBe("yes");
    // The domain module is folded into governance, not left as an unmodelled
    // key and not stringified.
    expect(governance["domain.module"]).toBe("living_larder");
    expect(governance["domain.state"]).toBe("requires_live_capability_verification");
    expect(view.additional.map((f) => f.label)).not.toContain("domain");
  });

  it("does not drop a key it does not model, and does not stringify it", () => {
    const view = readRuntimeContract({ ...CANONICAL, future_field: { nested: 1, deep: { leaf: "x" } } });
    const labels = view.additional.map((f) => f.label);
    expect(labels).toContain("future_field.nested");
    expect(labels).toContain("future_field.deep.leaf");
    // A nested object is expanded into rows, never rendered as a JSON blob.
    expect(view.additional.every((f) => !f.value.startsWith("{"))).toBe(true);
  });

  it("reports an absent contract as absent, not as an empty object", () => {
    for (const absent of [null, undefined, ""]) {
      const view = readRuntimeContract(absent);
      expect(view.kind).toBe("absent");
      expect(view.identity).toEqual([]);
      expect(view.raw).toBe("");
    }
  });

  it("preserves a contract it cannot structure rather than guessing", () => {
    const view = readRuntimeContract("not-an-object");
    expect(view.kind).toBe("opaque");
    expect(view.raw).toBe("not-an-object");
    expect(view.capabilities).toEqual([]);
  });

  it("negative control: an opaque contract is never reported as structured", () => {
    expect(readRuntimeContract(["a", "b"]).kind).toBe("opaque");
    expect(readRuntimeContract(CANONICAL).kind).toBe("object");
  });
});

describe("binding vocabulary", () => {
  it("gives the served codes a readable label and keeps the code", () => {
    expect(bindingLabel("PROJECT_STORE_BOUND")).toBe("Project store bound");
    expect(bindingLabel("ENGINEERING_LAB_PROJECT_BOUND")).toBe("Lab bound to project");
    expect(bindingLabel("PROJECT_CONTEXT_CAPABLE")).toBe("Context-capable");
    expect(bindingLabel("SUBJECT_WORKSPACE_BOUND_NOT_PROJECT_BOUND")).toBe(
      "Workspace bound · not project-bound",
    );
  });

  it("never rewrites UNKNOWN or UNAVAILABLE", () => {
    expect(bindingLabel("UNKNOWN")).toBe("Unknown");
    expect(bindingLabel("UNAVAILABLE")).toBe("Unavailable");
    expect(bindingTone("UNKNOWN")).toBe("unknown");
    expect(bindingTone("UNAVAILABLE")).toBe("unavailable");
  });

  it("negative control: a store binding is not an operational verification", () => {
    // There is deliberately no "verified operational" tone: no code on this
    // contract carries a probe result, so none may claim one.
    const tones = ["PROJECT_STORE_BOUND", "ENGINEERING_LAB_PROJECT_BOUND", "PROJECT_CONTEXT_CAPABLE"].map(
      bindingTone,
    );
    expect(tones).toEqual(["bound", "bound", "bound"]);
    expect(tones).not.toContain("verified");
  });

  it("passes an unrecognised code through instead of inventing a label", () => {
    // An unknown code keeps its own casing: it is a machine token this module
    // does not know, and silently title-casing it would read as a label.
    expect(bindingLabel("SOME_FUTURE_BINDING")).toBe("SOME FUTURE BINDING");
  });
});

describe("contractFieldLabel", () => {
  it("gives a long declaration key a short handle that fits the label track", () => {
    expect(contractFieldLabel("template_configuration_is_not_live_proof")).toBe("live proof");
    expect(contractFieldLabel("human_authorization_required_for_consequential_actions")).toBe(
      "human authorization",
    );
    expect(contractFieldLabel("domain.module")).toBe("domain module");
    // Every short handle must fit the 10rem `Facts` label track without wrapping.
    for (const key of [
      "template_configuration_is_not_live_proof",
      "human_authorization_required_for_consequential_actions",
      "project_scope_required",
      "domain.state",
      "contract",
      "endpoint",
    ]) {
      expect(contractFieldLabel(key).length).toBeLessThanOrEqual(20);
    }
  });

  it("falls back to the humanised key for a field it does not model", () => {
    expect(contractFieldLabel("some_new_declaration")).toBe("Some new declaration");
  });
});

describe("storeSummary", () => {
  it("distinguishes an empty store from an unpublished list", () => {
    expect(storeSummary([])).toEqual({ count: 0, state: "counted" });
    expect(storeSummary([1, 2])).toEqual({ count: 2, state: "counted" });
    expect(storeSummary(undefined)).toEqual({ count: null, state: "absent" });
    expect(storeSummary(null)).toEqual({ count: null, state: "absent" });
    expect(storeSummary({ not: "a list" })).toEqual({ count: null, state: "absent" });
  });

  it("negative control: an absent list is never counted as zero", () => {
    expect(storeSummary(undefined).count).not.toBe(0);
  });
});

describe("humanise and stateIsUnverified", () => {
  it("reads machine states as prose", () => {
    expect(humanise("requires_live_probe")).toBe("Requires live probe");
    expect(humanise("disposable-container-candidate")).toBe("Disposable container candidate");
  });

  it("detects the states that declare a live check is still owed", () => {
    expect(stateIsUnverified("requires_live_probe")).toBe(true);
    expect(stateIsUnverified("requires_live_capability_verification")).toBe(true);
    expect(stateIsUnverified("requires_verification")).toBe(true);
    expect(stateIsUnverified("operational")).toBe(false);
    expect(stateIsUnverified("disposable_container_candidate_patch_v1")).toBe(false);
  });
});

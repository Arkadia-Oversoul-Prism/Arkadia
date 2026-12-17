import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { ArtifactsWorkspace, collectArtifacts } from "./ArtifactsWorkspace";
import type { WorkspaceTurn } from "../../lib/useWorkspace";

const REPLY_WITH_ARTIFACTS = [
  "Here is the decision record and the supporting table.",
  "",
  "```decision",
  '{"title":"Adopt the canonical workspace","decision":"Bind every mission to the canonical workspace","rationale":["One identity","One project model"],"status":"proposed"}',
  "```",
  "",
  "| Option | Cost |",
  "| --- | --- |",
  "| A | 3 |",
  "| B | 5 |",
].join("\n");

function turns(): WorkspaceTurn[] {
  return [
    { id: "u1", role: "user", content: "Draft a decision record" },
    { id: "a1", role: "assistant", content: REPLY_WITH_ARTIFACTS },
    { id: "a2", role: "assistant", content: "Plain prose only. No artifact here." },
  ];
}

describe("Solariun artifacts", () => {
  it("collects only artifacts an assistant turn actually carried, with provenance", () => {
    const collected = collectArtifacts(turns(), "Evidence review");
    expect(collected.length).toBeGreaterThanOrEqual(2);
    expect(collected.every((entry) => entry.conversationTitle === "Evidence review")).toBe(true);
    expect(collected.every((entry) => entry.turn === 2)).toBe(true);
    expect(collected.map((entry) => entry.artifact.kind)).toEqual(
      expect.arrayContaining(["decision", "table"]),
    );
    expect(collected.some((entry) => entry.turn === 3)).toBe(false);
  });

  it("renders the artifact list and opens a selected artifact with provenance", () => {
    const collected = collectArtifacts(turns(), "Evidence review");
    render(
      <ArtifactsWorkspace messages={turns()} conversationTitle="Evidence review" projectName="Aurora" />,
    );
    expect(screen.getByTestId("artifacts-workspace")).toBeTruthy();
    expect(screen.getByTestId("artifacts-list")).toBeTruthy();
    const first = collected[0].artifact;
    expect(screen.getByTestId(`artifact-row-${first.id}`)).toBeTruthy();
    expect(screen.getByTestId("artifact-provenance").textContent).toContain("Evidence review · turn 2");
  });

  it("opens another artifact when its row is selected", () => {
    const collected = collectArtifacts(turns(), "Evidence review");
    render(
      <ArtifactsWorkspace messages={turns()} conversationTitle="Evidence review" projectName="Aurora" />,
    );
    const second = collected[1].artifact;
    fireEvent.click(screen.getByTestId(`artifact-row-${second.id}`));
    expect(screen.getByTestId("artifact-canvas")).toBeTruthy();
  });

  it("states the limitation when the conversation carried no artifact", () => {
    render(
      <ArtifactsWorkspace
        messages={[{ id: "a1", role: "assistant", content: "Only prose." }]}
        conversationTitle="General"
        projectName={null}
      />,
    );
    expect(screen.getByTestId("artifacts-workspace").className).toContain("is-empty");
    expect(screen.getByText(/No artifacts in this conversation/)).toBeTruthy();
    expect(screen.queryByTestId("artifacts-list")).toBeNull();
  });
});

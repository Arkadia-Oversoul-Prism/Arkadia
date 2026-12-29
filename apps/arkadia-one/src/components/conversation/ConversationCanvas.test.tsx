import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ConversationCanvas } from "./ConversationCanvas";
import type { WorkspaceState, WorkspaceTurn } from "../../lib/useWorkspace";

afterEach(() => {
  vi.unstubAllGlobals();
});

function makeWorkspace(overrides: Partial<WorkspaceState> = {}): WorkspaceState {
  return {
    projectId: null,
    projectName: null,
    conversations: [],
    conversation: { id: "sess-1", title: "Test conversation", projectId: null, source: "knowledge", updatedAt: 1 },
    messages: [],
    state: "ready",
    error: null,
    sending: false,
    activity: "Ready",
    knowledgeNote: null,
    newConversation: vi.fn(async () => undefined),
    selectConversation: vi.fn(async () => undefined),
    send: vi.fn(async () => undefined),
    retry: vi.fn(async () => undefined),
    cancel: vi.fn(),
    refresh: vi.fn(async () => undefined),
    ...overrides,
  };
}

const chartTurn: WorkspaceTurn = {
  id: "turn-chart",
  role: "assistant",
  content: [
    "Here is the result.",
    "```chart",
    JSON.stringify({ chart: "bar", series: [{ label: "A", value: 3 }] }),
    "```",
  ].join("\n"),
};

describe("conversation canvas", () => {
  it("shows an empty, conversation-first landing with starters", () => {
    render(<ConversationCanvas workspace={makeWorkspace()} />);
    expect(screen.getByTestId("conversation-empty")).toBeTruthy();
    expect(screen.getByTestId("conversation-title").textContent).toContain("Test conversation");
    expect(screen.getByTestId("composer-scope").textContent).toContain("General");
  });

  it("shows the activity pill as calm when idle and active only while working", () => {
    const { rerender } = render(<ConversationCanvas workspace={makeWorkspace()} />);
    const idle = screen.getByTestId("conversation-activity");
    expect(idle.textContent).toContain("Ready");
    expect(idle.getAttribute("data-active")).toBe("false");
    rerender(<ConversationCanvas workspace={makeWorkspace({ activity: "Arkana" })} />);
    const active = screen.getByTestId("conversation-activity");
    expect(active.textContent).toContain("Arkana");
    expect(active.getAttribute("data-active")).toBe("true");
  });

  it("names the active project in the empty state and sends a starter when chosen", async () => {
    const workspace = makeWorkspace({ projectId: "PRJ-1", projectName: "Aurora Continuity" });
    render(<ConversationCanvas workspace={workspace} />);
    expect(screen.getByTestId("conversation-empty-title").textContent).toContain("Aurora Continuity");
    const starters = screen.getAllByTestId("starter-prompt");
    expect(starters.length).toBeGreaterThan(0);
    fireEvent.click(starters[0]);
    await waitFor(() => expect(workspace.send).toHaveBeenCalledWith(starters[0].textContent?.trim()));
  });

  it("renders prose as Markdown and a typed artifact for structured content", () => {
    render(<ConversationCanvas workspace={makeWorkspace({ messages: [chartTurn] })} />);
    expect(screen.getByText("Here is the result.")).toBeTruthy();
    expect(screen.getByTestId("artifact-chart")).toBeTruthy();
    expect(screen.getByTestId("artifact-chart").getAttribute("data-artifact-id")).toBe("turn-chart:chart:0");
    // The raw fenced block is not rendered as text.
    expect(screen.queryByText(/```chart/)).toBeNull();
  });

  it("renders a code artifact and never executes model markup", () => {
    const turn: WorkspaceTurn = {
      id: "turn-code",
      role: "assistant",
      content: '```svg\n<svg onload="alert(1)"></svg>\n```',
    };
    const { container } = render(<ConversationCanvas workspace={makeWorkspace({ messages: [turn] })} />);
    expect(screen.getByTestId("artifact-code")).toBeTruthy();
    expect(container.querySelector("svg[onload]")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
  });

  it("sends the composed message and clears the composer", async () => {
    const workspace = makeWorkspace();
    render(<ConversationCanvas workspace={workspace} />);
    const input = screen.getByTestId("composer-input") as HTMLTextAreaElement;
    fireEvent.change(input, { target: { value: "  hello arkana  " } });
    fireEvent.click(screen.getByTestId("composer-send"));
    await waitFor(() => expect(workspace.send).toHaveBeenCalledWith("hello arkana"));
    expect(input.value).toBe("");
  });

  it("shows a stop control while streaming and a retry control on failure", () => {
    const workspace = makeWorkspace({
      sending: true,
      error: "Arkana could not complete this request.",
      messages: [{ id: "a1", role: "assistant", content: "partial", status: "Thinking" }],
    });
    render(<ConversationCanvas workspace={workspace} />);
    expect(screen.getByTestId("conversation-streaming")).toBeTruthy();
    fireEvent.click(screen.getByTestId("composer-cancel"));
    expect(workspace.cancel).toHaveBeenCalled();
    fireEvent.click(screen.getByTestId("composer-retry"));
    expect(workspace.retry).toHaveBeenCalled();
  });

  it("labels a project-scoped conversation and shows the knowledge note", () => {
    render(
      <ConversationCanvas
        workspace={makeWorkspace({
          projectId: "PRJ-1",
          projectName: "Real project",
          knowledgeNote: "Turn recorded in the project thread and ingested into Knowledge OS.",
          messages: [{ id: "a2", role: "assistant", content: "Done.", knowledge: { status: "ingested" } }],
        })}
      />,
    );
    expect(screen.getByTestId("composer-scope").textContent).toContain("Project-scoped");
    expect(screen.getByText(/Knowledge OS ingestion: ingested/)).toBeTruthy();
  });

  it("surfaces a read error instead of an empty conversation", () => {
    render(
      <ConversationCanvas
        workspace={makeWorkspace({ state: "error", error: "Projects are unavailable.", messages: [] })}
      />,
    );
    expect(screen.getByTestId("conversation-error")).toBeTruthy();
    expect(screen.getByText("Projects are unavailable.")).toBeTruthy();
  });
});

describe("conversation lifecycle controls", () => {
  const userTurn: WorkspaceTurn = { id: "turn-user", role: "user", content: "What changed today?" };
  const answerTurn: WorkspaceTurn = { id: "turn-answer", role: "assistant", content: "Three things changed." };

  it("offers regenerate on the latest answer only, and re-runs it when chosen", () => {
    const regenerate = vi.fn(async () => undefined);
    render(<ConversationCanvas workspace={makeWorkspace({ messages: [userTurn, answerTurn], regenerate })} />);
    const buttons = screen.getAllByTestId("turn-regenerate");
    expect(buttons).toHaveLength(1);
    expect(buttons[0].getAttribute("aria-label")).toContain("Regenerate");
    fireEvent.click(buttons[0]);
    expect(regenerate).toHaveBeenCalledTimes(1);
  });

  it("hides regenerate while a turn is streaming", () => {
    render(
      <ConversationCanvas
        workspace={makeWorkspace({ messages: [userTurn, answerTurn], sending: true, regenerate: vi.fn(async () => undefined) })}
      />,
    );
    expect(screen.queryByTestId("turn-regenerate")).toBeNull();
  });

  it("deletes a general conversation only after confirmation", () => {
    const deleteCurrent = vi.fn(async () => undefined);
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    render(<ConversationCanvas workspace={makeWorkspace({ messages: [userTurn, answerTurn], deleteCurrent })} />);

    fireEvent.click(screen.getByLabelText("Conversation actions"));
    fireEvent.click(screen.getByTestId("conversation-delete"));
    expect(deleteCurrent).not.toHaveBeenCalled();

    fireEvent.click(screen.getByTestId("conversation-delete"));
    expect(deleteCurrent).toHaveBeenCalledTimes(1);
    confirm.mockRestore();
  });

  it("does not offer delete for a project conversation, whose record is archived instead", () => {
    render(
      <ConversationCanvas
        workspace={makeWorkspace({
          projectId: "42",
          projectName: "Aurora",
          conversation: { id: "conv-1", title: "Project conversation", projectId: "42", source: "project", updatedAt: 1 },
        })}
      />,
    );
    fireEvent.click(screen.getByLabelText("Conversation actions"));
    expect(screen.queryByTestId("conversation-delete")).toBeNull();
    expect(screen.getByText("Archive conversation")).toBeTruthy();
  });

  it("shares a transcript with real line breaks, not literal escape sequences", async () => {
    const share = vi.fn(async () => undefined);
    vi.stubGlobal("navigator", { ...navigator, share });
    render(<ConversationCanvas workspace={makeWorkspace({ messages: [userTurn, answerTurn] })} />);
    fireEvent.click(screen.getByTestId("conversation-share"));
    await waitFor(() => expect(share).toHaveBeenCalledTimes(1));
    const shared = (share.mock.calls[0] as unknown[])[0] as { text: string };
    expect(shared.text).toContain("You:\nWhat changed today?");
    expect(shared.text).toContain("Arkana:\nThree things changed.");
    expect(shared.text).not.toContain("\\n");
  });
});

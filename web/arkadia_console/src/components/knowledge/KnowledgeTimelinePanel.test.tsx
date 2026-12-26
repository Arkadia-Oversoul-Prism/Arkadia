import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";

vi.mock("../../contexts/AuthContext", () => ({
  useAuth: () => ({ isAuthenticated: true, identityState: "ready" }),
}));

vi.mock("../../lib/useHydration", () => ({
  useHydration: () => ({
    state: "ready",
    data: [{
      id: 1,
      event_type: "timeline_event_with_a_deliberately_long_unbroken_identifier_0123456789",
      payload: { summary: "A long timeline summary that must wrap instead of expanding the inspector." },
      note_id: null,
      project_id: null,
      provider: null,
      persona: null,
      user_id: "owner",
      created_at: "2026-12-26T12:00:00.000Z",
    }],
    error: null,
    reload: vi.fn(),
  }),
}));

import { KnowledgeTimelinePanel } from "./KnowledgeTimelinePanel";

describe("KnowledgeTimelinePanel responsive width contract", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it.each([320, 360, 375, 390])("keeps timeline content shrinkable at %ipx viewport widths", (width) => {
    Object.defineProperty(window, "innerWidth", { configurable: true, value: width });
    render(<KnowledgeTimelinePanel />);

    const panel = screen.getByTestId("knowledge-timeline-panel");
    const events = screen.getByTestId("knowledge-timeline-events");
    const event = screen.getByTestId("knowledge-timeline-event-1");

    expect(panel.className).toContain("min-w-0");
    expect(events.className).toContain("min-w-0");
    expect(events.className).toContain("w-full");
    expect(event.className).toContain("break-words");
    expect(event.querySelector("p")?.className).toContain("break-words");
    expect(panel.querySelector("ol")?.className).toContain("min-w-0");
  });
});

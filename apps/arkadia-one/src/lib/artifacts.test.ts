import { describe, expect, it } from "vitest";
import { artifactToMarkdown, parseArtifacts } from "./artifacts";

describe("artifact parsing", () => {
  it("keeps an ordinary prose answer as prose and fabricates nothing", () => {
    const parsed = parseArtifacts("turn-1", "Arkana answers in plain Markdown.\n\nNo visualization here.");
    expect(parsed.artifacts).toHaveLength(0);
    expect(parsed.prose).toContain("plain Markdown");
  });

  it("renders a chart only from validated series data", () => {
    const content = [
      "Here is the result.",
      "```chart",
      JSON.stringify({ chart: "bar", series: [{ label: "A", value: 3 }, { label: "B", value: "7" }], unit: "runs" }),
      "```",
    ].join("\n");
    const parsed = parseArtifacts("turn-2", content);
    expect(parsed.artifacts).toHaveLength(1);
    const chart = parsed.artifacts[0];
    expect(chart.kind).toBe("chart");
    if (chart.kind === "chart") {
      expect(chart.chart).toBe("bar");
      expect(chart.series).toEqual([
        { label: "A", value: 3 },
        { label: "B", value: 7 },
      ]);
      expect(chart.unit).toBe("runs");
    }
    expect(parsed.prose).not.toContain("```chart");
  });

  it("drops a chart block that carries no numeric series instead of inventing one", () => {
    const parsed = parseArtifacts("turn-3", "```chart\n" + JSON.stringify({ series: [{ label: "A" }] }) + "\n```");
    expect(parsed.artifacts).toHaveLength(1);
    expect(parsed.artifacts[0].kind).toBe("code");
  });

  it("never interprets model-authored SVG or HTML as markup", () => {
    const svg = '<svg onload="alert(1)"><script>alert(2)</script></svg>';
    const parsed = parseArtifacts("turn-4", "```svg\n" + svg + "\n```");
    expect(parsed.artifacts).toHaveLength(1);
    expect(parsed.artifacts[0].kind).toBe("code");
    if (parsed.artifacts[0].kind === "code") {
      expect(parsed.artifacts[0].language).toBe("svg");
      expect(parsed.artifacts[0].content).toContain("<script>");
    }
  });

  it("ignores hostile diagram fields and clamps coordinates", () => {
    const diagram = {
      nodes: [
        { id: "a", label: "Start", x: 9999, y: -50, onClick: "alert(1)", href: "javascript:alert(1)" },
        { id: "b", label: "End", x: 10, y: 10 },
      ],
      edges: [{ from: "a", to: "b" }, { from: "a", to: "missing" }],
      svg: "<script>alert(1)</script>",
      onClick: "alert(1)",
    };
    const parsed = parseArtifacts("turn-5", "```diagram\n" + JSON.stringify(diagram) + "\n```");
    const artifact = parsed.artifacts[0];
    expect(artifact.kind).toBe("diagram");
    if (artifact.kind === "diagram") {
      expect(artifact.nodes[0].x).toBeLessThanOrEqual(500);
      expect(artifact.nodes[0].y).toBeGreaterThanOrEqual(20);
      expect(artifact.edges).toHaveLength(1);
      expect(Object.keys(artifact.nodes[0])).toEqual(["id", "label", "x", "y", "tone"]);
    }
  });

  it("extracts a Markdown table as a typed table and removes it from prose", () => {
    const content = ["Summary:", "", "| Name | State |", "| --- | --- |", "| alpha | done |", "| beta | pending |"].join("\n");
    const parsed = parseArtifacts("turn-6", content);
    const table = parsed.artifacts.find((artifact) => artifact.kind === "table");
    expect(table).toBeTruthy();
    if (table && table.kind === "table") {
      expect(table.columns).toEqual(["Name", "State"]);
      expect(table.rows).toEqual([
        ["alpha", "done"],
        ["beta", "pending"],
      ]);
    }
    expect(parsed.prose).not.toContain("| Name |");
  });

  it("parses a diff into hunks", () => {
    const diff = ["--- a/src/x.ts", "+++ b/src/x.ts", "@@ -1,2 +1,2 @@", "-const a = 1;", "+const a = 2;", " const b = 3;"].join("\n");
    const parsed = parseArtifacts("turn-7", "```diff\n" + diff + "\n```");
    const artifact = parsed.artifacts[0];
    expect(artifact.kind).toBe("diff");
    if (artifact.kind === "diff") {
      expect(artifact.path).toBe("src/x.ts");
      expect(artifact.hunks[0].lines.map((line) => line.type)).toEqual(["del", "add", "ctx"]);
    }
  });

  it("parses decision records, briefs and timelines", () => {
    const content = [
      "```decision",
      JSON.stringify({ title: "Choose A", status: "accepted", context: "ctx", decision: "do A", consequences: ["ok"] }),
      "```",
      "```brief",
      JSON.stringify({ title: "Brief", summary: "sum", findings: [{ title: "F1" }], sources: ["S1"] }),
      "```",
      "```timeline",
      JSON.stringify({ steps: [{ label: "Start", state: "done" }, { label: "Next", state: "blocked" }] }),
      "```",
    ].join("\n");
    const parsed = parseArtifacts("turn-8", content);
    expect(parsed.artifacts.map((artifact) => artifact.kind)).toEqual(["decision", "brief", "timeline"]);
  });

  it("assigns stable, provenance-bearing ids across re-parses", () => {
    const content = "```chart\n" + JSON.stringify({ series: [{ label: "A", value: 1 }] }) + "\n```";
    const first = parseArtifacts("turn-9", content);
    const second = parseArtifacts("turn-9", content);
    expect(first.artifacts[0].id).toBe(second.artifacts[0].id);
    expect(first.artifacts[0].id).toBe("turn-9:chart:0");
    expect(first.artifacts[0].provenance).toEqual({ turnId: "turn-9", block: 0, source: "assistant" });
  });

  it("exports each artifact back to portable Markdown", () => {
    const parsed = parseArtifacts("turn-10", "```decision\n" + JSON.stringify({ title: "T", decision: "D" }) + "\n```");
    const markdown = artifactToMarkdown(parsed.artifacts[0]);
    expect(markdown).toContain("Decision record: T");
    expect(markdown).toContain("D");
  });
});

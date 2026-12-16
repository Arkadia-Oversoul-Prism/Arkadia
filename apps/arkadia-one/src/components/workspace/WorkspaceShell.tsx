/**
 * The unified workspace shell.
 *
 * Three regions, one product:
 *
 *   - a left rail (identity, new conversation, history, projects, capabilities);
 *   - a dominant central canvas (the conversation and its artifacts);
 *   - a collapsible contextual inspector.
 *
 * Each region is mounted exactly once. On narrow viewports CSS turns the rail
 * and the inspector into navigable sheets rather than compressing the desktop
 * columns; the same DOM is used, so a screen reader never hears the state
 * twice and no test id is duplicated.
 */
import { useEffect, useState, type ReactNode } from "react";

function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(() =>
    typeof window === "undefined" ? false : window.matchMedia(query).matches,
  );
  useEffect(() => {
    const list = window.matchMedia(query);
    const onChange = () => setMatches(list.matches);
    onChange();
    list.addEventListener?.("change", onChange);
    return () => list.removeEventListener?.("change", onChange);
  }, [query]);
  return matches;
}

export function WorkspaceShell({
  header,
  rail,
  canvas,
  inspector,
}: {
  header?: ReactNode;
  rail: ReactNode;
  canvas: ReactNode;
  inspector?: ReactNode;
}) {
  const inlineInspector = useMediaQuery("(min-width: 1280px)");
  const [navOpen, setNavOpen] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [inspectorCollapsed, setInspectorCollapsed] = useState(false);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setNavOpen(false);
      setInspectorOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const inspectorVisible = inlineInspector ? !inspectorCollapsed : inspectorOpen;

  return (
    <div
      className={[
        "workspace",
        navOpen ? "nav-open" : "",
        inspectorOpen ? "inspector-open" : "",
        inspectorCollapsed ? "inspector-collapsed" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      data-testid="workspace-shell"
    >
      {header ? <div className="workspace-header">{header}</div> : null}

      <div className="workspace-body">
        {navOpen ? (
          <button
            type="button"
            className="sheet-backdrop"
            aria-label="Close navigation"
            data-testid="workspace-close-nav-backdrop"
            onClick={() => setNavOpen(false)}
          />
        ) : null}
        {inspectorOpen && !inlineInspector ? (
          <button
            type="button"
            className="sheet-backdrop"
            aria-label="Close context"
            data-testid="workspace-close-inspector-backdrop"
            onClick={() => setInspectorOpen(false)}
          />
        ) : null}

        <nav className="workspace-rail" aria-label="Workspace navigation" data-testid="workspace-rail">
          <div className="sheet-head rail-sheet-head">
            <span className="eyebrow">Navigation</span>
            <button type="button" className="ghost" onClick={() => setNavOpen(false)} data-testid="workspace-close-nav">
              Close
            </button>
          </div>
          {rail}
        </nav>

        <div className="workspace-canvas-column">
          <div className="workspace-canvas-bar">
            <button
              type="button"
              className="workspace-nav-trigger"
              aria-expanded={navOpen}
              aria-controls="workspace-rail"
              data-testid="workspace-open-nav"
              onClick={() => setNavOpen(true)}
            >
              Menu
            </button>
            {inspector ? (
              <button
                type="button"
                className="workspace-inspector-trigger"
                aria-expanded={inspectorVisible}
                aria-controls="workspace-inspector"
                data-testid="workspace-toggle-inspector"
                onClick={() => (inlineInspector ? setInspectorCollapsed((value) => !value) : setInspectorOpen(true))}
              >
                {inlineInspector ? (inspectorCollapsed ? "Show context" : "Hide context") : "Context"}
              </button>
            ) : null}
          </div>
          <main className="workspace-canvas" id="workspace-canvas" data-testid="workspace-canvas">
            {canvas}
          </main>
        </div>

        {inspector ? (
          <aside
            className="workspace-inspector"
            aria-label="Context and live state"
            id="workspace-inspector"
            data-testid="workspace-inspector"
          >
            <div className="inspector-head">
              <span className="eyebrow">Context</span>
              <button
                type="button"
                className="ghost"
                onClick={() => (inlineInspector ? setInspectorCollapsed(true) : setInspectorOpen(false))}
                data-testid="workspace-collapse-inspector"
              >
                {inlineInspector ? "Collapse" : "Close"}
              </button>
            </div>
            <div className="inspector-body">{inspector}</div>
          </aside>
        ) : null}
      </div>
    </div>
  );
}

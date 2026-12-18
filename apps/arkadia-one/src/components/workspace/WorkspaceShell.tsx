/**
 * The unified workspace shell.
 *
 * Four regions, one product:
 *
 *   - a 56px icon rail (platform sections with a real backend);
 *   - a 280px secondary panel (conversations, projects, account), collapsible;
 *   - a dominant central canvas (the conversation and its artifacts);
 *   - a collapsible contextual inspector.
 *
 * Each region is mounted exactly once. On narrow viewports CSS turns the panel
 * and the inspector into independent sheets rather than compressing the desktop
 * columns; opening one closes the other so two overlays never compete. The same
 * DOM is used, so a screen reader never hears the state twice and no test id is
 * duplicated.
 *
 * When `settleKey` changes (a project is selected) the four regions settle in
 * sequence — a staggered 40ms cascade of 180ms fades — rather than popping in.
 */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Icon } from "../ui/Icon";

function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(() =>
    typeof window === "undefined" || typeof window.matchMedia !== "function"
      ? false
      : window.matchMedia(query).matches,
  );
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const list = window.matchMedia(query);
    const onChange = () => setMatches(list.matches);
    onChange();
    list.addEventListener?.("change", onChange);
    return () => list.removeEventListener?.("change", onChange);
  }, [query]);
  return matches;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

function trapFocus(container: HTMLElement | null, event: KeyboardEvent) {
  if (!container || event.key !== "Tab") return;
  const nodes = Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
    (node) => node.offsetParent !== null || node === document.activeElement,
  );
  if (nodes.length === 0) return;
  const first = nodes[0];
  const last = nodes[nodes.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

export interface ShellSheetHandlers {
  openNav: () => void;
  openInspector: () => void;
  navOpen: boolean;
  inspectorOpen: boolean;
}

export function WorkspaceShell({
  header,
  iconRail,
  rail,
  canvas,
  inspector,
  mobileNav,
  settleKey,
}: {
  header?: ReactNode;
  iconRail?: ReactNode;
  rail: ReactNode;
  canvas: ReactNode;
  inspector?: ReactNode;
  /** Rendered as the mobile bottom bar; the shell owns the sheet handlers. */
  mobileNav?: (handlers: ShellSheetHandlers) => ReactNode;
  /** Changing this key replays the staggered settle of the four regions. */
  settleKey?: string | null;
}) {
  const inlineInspector = useMediaQuery("(min-width: 1280px)");
  const [navOpen, setNavOpen] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [inspectorCollapsed, setInspectorCollapsed] = useState(false);
  const [panelCollapsed, setPanelCollapsed] = useState(false);
  const [settling, setSettling] = useState(false);
  const railRef = useRef<HTMLElement>(null);
  const inspectorRef = useRef<HTMLElement>(null);
  const firstSettle = useRef(true);

  useEffect(() => {
    if (firstSettle.current) {
      firstSettle.current = false;
      return;
    }
    if (!settleKey) return;
    setSettling(true);
    const timer = window.setTimeout(() => setSettling(false), 420);
    return () => window.clearTimeout(timer);
  }, [settleKey]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setNavOpen(false);
        setInspectorOpen(false);
        return;
      }
      if (navOpen) trapFocus(railRef.current, event);
      else if (inspectorOpen) trapFocus(inspectorRef.current, event);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navOpen, inspectorOpen]);

  // Move focus into a sheet when it opens so keyboard users land inside it.
  useEffect(() => {
    if (navOpen) {
      const target = railRef.current?.querySelector<HTMLElement>(FOCUSABLE);
      target?.focus();
    }
  }, [navOpen]);
  useEffect(() => {
    if (inspectorOpen && !inlineInspector) {
      const target = inspectorRef.current?.querySelector<HTMLElement>(FOCUSABLE);
      target?.focus();
    }
  }, [inspectorOpen, inlineInspector]);

  const inspectorVisible = inlineInspector ? !inspectorCollapsed : inspectorOpen;

  const openNav = () => {
    setInspectorOpen(false);
    setNavOpen(true);
  };
  const openInspector = () => {
    setNavOpen(false);
    setInspectorOpen(true);
  };

  return (
    <div
      className={[
        "workspace",
        navOpen ? "nav-open" : "",
        inspectorOpen ? "inspector-open" : "",
        inspectorCollapsed ? "inspector-collapsed" : "",
        panelCollapsed ? "rail-collapsed" : "",
        settling ? "is-settling" : "",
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

        {iconRail ? (
          <div className="workspace-icon-rail" data-region="rail">
            {iconRail}
          </div>
        ) : null}

        <nav
          ref={railRef}
          className="workspace-rail"
          aria-label="Workspace navigation"
          data-testid="workspace-rail"
          data-region="panel"
          aria-hidden={!inlineInspector && !navOpen ? true : undefined}
        >
          <div className="sheet-head rail-sheet-head">
            <span className="eyebrow">Navigation</span>
            <button type="button" className="ghost" onClick={() => setNavOpen(false)} data-testid="workspace-close-nav">
              <Icon name="close" size={14} />
              <span>Close</span>
            </button>
          </div>
          <button
            type="button"
            className="rail-collapse-trigger ghost"
            aria-label={panelCollapsed ? "Expand panel" : "Collapse panel"}
            aria-expanded={!panelCollapsed}
            onClick={() => setPanelCollapsed((value) => !value)}
            data-testid="workspace-collapse-rail"
          >
            <Icon name={panelCollapsed ? "chevron" : "menu"} size={15} />
          </button>
          {rail}
        </nav>

        <div className="workspace-canvas-column" data-region="canvas">
          <div className="workspace-canvas-bar">
            <button
              type="button"
              className="workspace-nav-trigger ghost"
              aria-expanded={navOpen}
              aria-controls="workspace-rail"
              data-testid="workspace-open-nav"
              onClick={openNav}
            >
              <Icon name="menu" size={15} />
              <span>Menu</span>
            </button>
            {inspector ? (
              <button
                type="button"
                className="workspace-inspector-trigger ghost"
                aria-expanded={inspectorVisible}
                aria-controls="workspace-inspector"
                data-testid="workspace-toggle-inspector"
                onClick={() => (inlineInspector ? setInspectorCollapsed((value) => !value) : openInspector())}
              >
                <Icon name="context" size={15} />
                <span>{inlineInspector ? (inspectorCollapsed ? "Show context" : "Hide context") : "Context"}</span>
              </button>
            ) : null}
          </div>
          <main className="workspace-canvas" id="workspace-canvas" data-testid="workspace-canvas">
            {canvas}
          </main>
        </div>

        {inspector ? (
          <aside
            ref={inspectorRef}
            className="workspace-inspector"
            aria-label="Context and live state"
            id="workspace-inspector"
            data-testid="workspace-inspector"
            data-region="inspector"
            aria-hidden={!inspectorVisible ? true : undefined}
          >
            <div className="inspector-head">
              <span className="eyebrow">Context</span>
              <button
                type="button"
                className="ghost"
                onClick={() => (inlineInspector ? setInspectorCollapsed(true) : setInspectorOpen(false))}
                data-testid="workspace-collapse-inspector"
              >
                <Icon name="close" size={14} />
                <span>{inlineInspector ? "Collapse" : "Close"}</span>
              </button>
            </div>
            <div className="inspector-body">{inspector}</div>
          </aside>
        ) : null}
      </div>

      {mobileNav ? (
        <div className="workspace-mobile-nav" data-testid="workspace-mobile-nav">
          {mobileNav({ openNav, openInspector, navOpen, inspectorOpen })}
        </div>
      ) : null}
    </div>
  );
}

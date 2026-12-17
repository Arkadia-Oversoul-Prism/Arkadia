/**
 * The mobile bottom bar.
 *
 * Mobile is its own experience: four primary destinations, a conversation-first
 * default, project switching and context as sheets. Nothing here compresses the
 * desktop columns — it is a separate control surface with 44px targets.
 */
import type { WorkspaceView } from "../../lib/workspaceView";

export interface MobileDestination {
  id: WorkspaceView;
  label: string;
  detail?: string;
}

export function MobileTabBar({
  view,
  onView,
  destinations,
  openNav,
  openInspector,
  navOpen,
  inspectorOpen,
  projectAvailable,
}: {
  view: WorkspaceView;
  onView: (view: WorkspaceView) => void;
  destinations: MobileDestination[];
  openNav: () => void;
  openInspector: () => void;
  navOpen: boolean;
  inspectorOpen: boolean;
  projectAvailable: boolean;
}) {
  return (
    <nav className="tabbar" aria-label="Primary mobile navigation" data-testid="mobile-tabbar">
      {destinations.map((destination) => {
        const disabled = destination.id === "project" && !projectAvailable;
        return (
          <button
            key={destination.id}
            type="button"
            className={`tabbar-item${view === destination.id ? " is-active" : ""}`}
            aria-current={view === destination.id ? "page" : undefined}
            disabled={disabled}
            onClick={() => onView(destination.id)}
            data-testid={`mobile-tab-${destination.id}`}
          >
            <span className="tabbar-label">{destination.label}</span>
            {destination.detail ? <span className="tabbar-detail">{destination.detail}</span> : null}
          </button>
        );
      })}
      <button
        type="button"
        className={`tabbar-item${inspectorOpen ? " is-active" : ""}`}
        aria-expanded={inspectorOpen}
        aria-controls="workspace-inspector"
        onClick={openInspector}
        data-testid="mobile-tab-context"
      >
        <span className="tabbar-label">Context</span>
      </button>
      <button
        type="button"
        className={`tabbar-item${navOpen ? " is-active" : ""}`}
        aria-expanded={navOpen}
        aria-controls="workspace-rail"
        onClick={openNav}
        data-testid="mobile-tab-menu"
      >
        <span className="tabbar-label">Menu</span>
      </button>
    </nav>
  );
}

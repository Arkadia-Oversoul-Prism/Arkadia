/**
 * The 56px icon rail.
 *
 * It carries only the platform sections that have a real backend today:
 * Arkana (conversations), Projects (SolSpire), Knowledge OS, Engineering Lab
 * (Weaver / missions), Integrations (the gateway catalog) and Settings /
 * Identity. Sections without a backend are not shown.
 */
import { BrandGlyph } from "../ui/BrandMark";
import { Icon, type IconName } from "../ui/Icon";

export type RailSection =
  | "arkana"
  | "projects"
  | "knowledge"
  | "engineering"
  | "integrations"
  | "settings";

export interface RailSectionDefinition {
  id: RailSection;
  label: string;
  icon: IconName;
}

export const RAIL_SECTIONS: RailSectionDefinition[] = [
  { id: "arkana", label: "Arkana", icon: "conversation" },
  { id: "projects", label: "Projects", icon: "layers" },
  { id: "knowledge", label: "Knowledge OS", icon: "graph" },
  { id: "engineering", label: "Engineering Lab", icon: "shield" },
  { id: "integrations", label: "Integrations", icon: "activity" },
];

export function IconRail({
  section,
  onSection,
  onOpenPalette,
  onOpenSettings,
  settingsActive,
  hasActiveProject,
}: {
  section: RailSection;
  onSection: (section: RailSection) => void;
  onOpenPalette: () => void;
  onOpenSettings: () => void;
  settingsActive: boolean;
  hasActiveProject: boolean;
}) {
  return (
    <div className="icon-rail" data-testid="icon-rail">
      <div className="icon-rail-brand" title="Arkadia One">
        <BrandGlyph size={22} />
      </div>

      <button
        type="button"
        className="icon-rail-button icon-rail-palette"
        aria-label="Open command palette"
        title="Command palette (\u2318K)"
        onClick={onOpenPalette}
        data-testid="icon-rail-palette"
      >
        <Icon name="search" size={17} />
      </button>

      <nav className="icon-rail-nav" aria-label="Platform sections">
        {RAIL_SECTIONS.map((entry) => {
          const active = section === entry.id && !settingsActive;
          return (
            <button
              key={entry.id}
              type="button"
              className={`icon-rail-button${active ? " is-active" : ""}`}
              aria-label={entry.label}
              aria-current={active ? "page" : undefined}
              title={entry.label}
              onClick={() => onSection(entry.id)}
              data-testid={`icon-rail-${entry.id}`}
            >
              <Icon name={entry.icon} size={17} />
              {entry.id === "projects" && hasActiveProject ? (
                <span className="icon-rail-dot" aria-hidden />
              ) : null}
            </button>
          );
        })}
      </nav>

      <div className="icon-rail-foot">
        <button
          type="button"
          className={`icon-rail-button${settingsActive ? " is-active" : ""}`}
          aria-label="Settings and identity"
          aria-current={settingsActive ? "page" : undefined}
          title="Settings \u00b7 Identity"
          onClick={onOpenSettings}
          data-testid="icon-rail-settings"
        >
          <Icon name="context" size={17} />
        </button>
      </div>
    </div>
  );
}

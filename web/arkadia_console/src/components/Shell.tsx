/**
 * The unified application shell: persistent navigation, workspace identity, and
 * the shared aurora field. Mounted once by `App`.
 *
 * Flagship shell: a 56px icon rail, a contextual 280px secondary panel, a
 * quiet surface header, and a central workspace that scrolls independently.
 * The shell owns *where you are*; it never owns what a surface does.
 *
 * Contract invariants this file must keep (pinned by
 * tests/test_console_shell_nav_contract.py and
 * tests/test_console_lens_landmark_contract.py):
 *   - the navigation model is derived from the surface table, once;
 *   - the skip link targets a focusable `#main-content` landmark;
 *   - a route change moves focus to that landmark;
 *   - the document title is derived from the surface table;
 *   - the mobile bottom tabs are a real `<nav>` with an accessible name.
 */
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { SURFACES, SURFACE_BY_ID, SURFACE_GROUPS, type SurfaceId, type SurfaceGroupId } from "../lib/surfaces";
import { useAuth } from "../contexts/AuthContext";
import { usePublishedChrome } from "../lib/surfaceChrome";
import { useOptionalProjectContext } from "../lib/projectContext";
import { TEST_IDENTITY_ENABLED } from "../lib/testIdentity";
import { SURFACE_ICONS, IconMenu, IconClose, IconShield, IconArkana, IconHome, IconSearch } from "./Icons";
import { ArkanaOverlay } from "./arkana/ArkanaOverlay";

const NAV_SURFACES = SURFACES.filter((s) => s.nav !== false);
const MOBILE_TAB_IDS: SurfaceId[] = (["home", "arkana", "projects", "solariun"] as SurfaceId[]).filter((id) => NAV_SURFACES.some((surface) => surface.id === id));

/** The primary destinations, in product order. The surface table is the source
 *  of truth for *what exists*; this is only the reading order of the icon rail,
 *  and any surface not named here still renders after the named ones. */
const NAV_ORDER: SurfaceId[] = [
  "workspace",
  "home",
  "arkana",
  "projects",
  "engineering-lab",
  "weaver",
  "solariun",
  "knowledge",
  "novanet",
  "solspire",
  "settings",
  "operator",
  "about",
];

const ORDERED_NAV = [...NAV_SURFACES].sort((a, b) => {
  const ai = NAV_ORDER.indexOf(a.id);
  const bi = NAV_ORDER.indexOf(b.id);
  return (ai === -1 ? 999 : ai) - (bi === -1 ? 999 : bi);
});

// Command search also exposes registered lenses that intentionally stay out of
// global navigation (Engineering Lab, Weaver and N-ATLaS). Identity entry points
// remain in the dedicated account controls rather than destination search.
const COMMAND_SURFACES = [...ORDERED_NAV, ...SURFACES.filter((item) =>
  item.nav === false && item.id !== "login" && item.id !== "signup",
)];


/**
 * The navigation, grouped for reading.
 *
 * Still derived from the one surface table: `NAV_SURFACES` is the item list and
 * `SurfaceDef.group` is the only grouping input. A surface that declares no
 * group is collected into a trailing group rather than dropped, so adding a
 * surface to `surfaces.ts` can never make it unreachable from the shell.
 *
 * Groups with no members are omitted, so the sidebar never renders an empty
 * heading. The order of the groups is `SURFACE_GROUPS`'s order, and the order
 * within a group is `NAV_ORDER`'s — one declaration each, no third list.
 */
const UNGROUPED: SurfaceGroupId = "system";

const NAV_GROUPS: Array<{ id: SurfaceGroupId; label: string; items: typeof NAV_SURFACES }> =
  SURFACE_GROUPS.map((group) => ({
    id: group.id,
    label: group.label,
    items: ORDERED_NAV.filter((s) => (s.group ?? UNGROUPED) === group.id),
  })).filter((group) => group.items.length > 0);

function NavLink({
  active,
  label,
  id,
  onClick,
}: {
  active: boolean;
  label: string;
  id: SurfaceId;
  onClick: () => void;
}) {
  const Icon = SURFACE_ICONS[id];
  return (
    <button
      onClick={onClick}
      type="button"
      aria-current={active ? "page" : undefined}
      data-testid={`nav-${label.toLowerCase().replace(/\s+/g, "-")}`}
      className="cg-nav-item"
    >
      <span className="cg-nav-icon">
        <Icon />
      </span>
      <span className="truncate">{label}</span>
    </button>
  );
}

/** The identity block: who is signed in, and the one control that changes it. */
function IdentityBlock({ onNavigate }: { onNavigate: (id: SurfaceId) => void }) {
  const { profile, isAuthenticated, identityState, signOutNow } = useAuth();
  const initials = (profile?.display_name ?? "")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");

  return (
    <div className="mt-auto px-1 pt-5">
      <div className="cg-rule mb-4" />
      {isAuthenticated && profile ? (
        <div className="flex items-center gap-3 px-2">
          <span
            className="grid h-9 w-9 flex-none place-items-center rounded-full border border-gold/30 bg-gold/10 font-mono text-[11px] tracking-wider text-champagne"
            aria-hidden="true"
          >
            {initials || "·"}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[13px] text-white/85">{profile.display_name}</p>
            <p className="truncate font-mono text-[10px] uppercase tracking-widest text-white/35">
              {profile.role}
            </p>
          </div>
        </div>
      ) : (
        <div className="px-2">
          <p className="text-[13px] text-white/60">Not signed in</p>
          <p className="mt-0.5 font-mono text-[10px] uppercase tracking-widest text-white/30">
            public surfaces only
          </p>
        </div>
      )}

      <div className="mt-3 flex items-center gap-2 px-2">
        {isAuthenticated ? (
          <button
            onClick={() => void signOutNow()}
            data-testid="nav-sign-out"
            className="font-mono text-[10px] uppercase tracking-widest text-white/40 transition hover:text-white/80"
          >
            Sign out
          </button>
        ) : (
          <>
          <button
            onClick={() => onNavigate("login")}
            data-testid="nav-sign-in"
            className="font-mono text-[10px] uppercase tracking-widest text-champagne/80 transition hover:text-champagne"
          >
            Sign in
          </button>
          {/* A new user must be able to enter the product, so creation is
              reachable from the one identity block rather than only from the
              sign-in page a visitor has no reason to open. */}
          <button
            onClick={() => onNavigate("signup")}
            data-testid="nav-sign-up"
            className="font-mono text-[10px] uppercase tracking-widest text-gold/70 transition hover:text-gold"
          >
            Create account
          </button>
          </>
        )}
        <span className="ml-auto flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-widest text-white/25">
          <span
            className={`cg-dot ${
              identityState === "ready" ? "cg-dot-live" : identityState === "loading" ? "cg-dot-warn" : "cg-dot-off"
            }`}
          />
          {identityState}
        </span>
      </div>

      <p className="mt-4 flex items-start gap-2 px-2 text-[10px] leading-relaxed text-white/45">
        <span className="mt-0.5 flex-none text-gold/50">
          <IconShield />
        </span>
        Human authority remains the decision boundary.
      </p>
    </div>
  );
}

export function Shell({
  current,
  onNavigate,
  children,
}: {
  current: SurfaceId;
  onNavigate: (id: SurfaceId, section?: string) => void;
  children: ReactNode;
}) {
  const mainRef = useRef<HTMLElement>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [panelCollapsed, setPanelCollapsed] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [commandQuery, setCommandQuery] = useState("");
  const [activeCommandIndex, setActiveCommandIndex] = useState(0);
  const [recentSurfaces, setRecentSurfaces] = useState<SurfaceId[]>([]);
  const commandInputRef = useRef<HTMLInputElement>(null);
  const commandReturnFocusRef = useRef<HTMLElement | null>(null);
  const expandPanelRef = useRef<HTMLButtonElement>(null);
  // The global Arkana overlay: one shell-level conversational surface, reachable
  // from every lens. It is mounted exactly once, here, and never by a page — a
  // page that mounted its own would be a second conversation surface. The
  // Arkana surface itself is the full-page conversation, so the overlay is
  // suppressed there to avoid two live conversations on one screen.
  const [arkanaOpen, setArkanaOpen] = useState(false);
  const surface = SURFACE_BY_ID[current];
  const activeGroup = NAV_GROUPS.find((group) => group.items.some((item) => item.id === current)) ?? NAV_GROUPS[0];
  // The one shell renders the chrome a surface publishes. A surface never
  // renders its own rail or header — it contributes them here, so there is
  // one global icon rail, one contextual panel frame and one header in the product.
  const chrome = usePublishedChrome();
  const projectContext = useOptionalProjectContext();
  const projectRows = projectContext?.projectRows ?? [];
  // A disposable test identity (dev/test builds only) is labelled in the DOM so
  // a screenshot can never be mistaken for a real signed-in session. The gate is
  // the *compile-time* constant, not only the runtime context value: in a
  // production build `TEST_IDENTITY_ENABLED` is the literal `false`, so this
  // whole branch is dead-code-eliminated and the banner cannot exist in the
  // shipped bundle. `testIdentity` (the live session flag) is ANDed in so the
  // banner is also correct if the seam is ever disabled at runtime.
  const { testIdentity, profile, isAuthenticated } = useAuth();
  const showTestIdentityBanner = TEST_IDENTITY_ENABLED && testIdentity;

  const openCommandPalette = useCallback(() => {
    commandReturnFocusRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setActiveCommandIndex(0);
    setCommandOpen(true);
  }, []);

  const navigateTo = useCallback((id: SurfaceId, section?: string) => {
    setRecentSurfaces((prior) => [id, ...prior.filter((item) => item !== id)].slice(0, 5));
    commandReturnFocusRef.current = null;
    setCommandOpen(false);
    setCommandQuery("");
    setDrawerOpen(false);
    if (section === undefined) onNavigate(id);
    else onNavigate(id, section);
  }, [onNavigate]);

  useEffect(() => {
    setRecentSurfaces((prior) => [current, ...prior.filter((item) => item !== current)].slice(0, 5));
  }, [current]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k" && !drawerOpen && !arkanaOpen && !commandOpen) {
        event.preventDefault();
        openCommandPalette();
      } else if (event.key === "Escape") setCommandOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [drawerOpen, arkanaOpen, commandOpen, openCommandPalette]);

  useEffect(() => {
    if (commandOpen) commandInputRef.current?.focus();
    else commandReturnFocusRef.current?.focus();
  }, [commandOpen]);

  useEffect(() => {
    if (!commandOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = previousOverflow; };
  }, [commandOpen]);

  useEffect(() => {
    if (panelCollapsed) expandPanelRef.current?.focus();
  }, [panelCollapsed]);

  const fuzzyMatch = (query: string, value: string) => {
    const needle = query.trim().toLowerCase();
    if (!needle) return true;
    let cursor = 0;
    for (const character of value.toLowerCase()) {
      if (character === needle[cursor]) cursor += 1;
      if (cursor === needle.length) return true;
    }
    return false;
  };
  const recentItems = recentSurfaces.map((id) => SURFACE_BY_ID[id]).filter((item) => item.nav !== false);
  // The palette can reach registered lenses that are intentionally omitted
  // from the persistent rail (Engineering Lab and Weaver). Auth entry and the
  // standalone tester remain outside the everyday command surface.
  const matchingDestinations = COMMAND_SURFACES.filter((item) => {
    const aliases: Partial<Record<SurfaceId, string>> = {
      workspace: "conversation conversations threads chat artifacts",
      projects: "project files tasks activity",
      "engineering-lab": "englab engineering lab lab",
      weaver: "execution orchestration",
      solariun: "personal workspace",
      solspire: "enterprise",
      knowledge: "knowledge graph memory",
      settings: "integrations identity preferences security",
    };
    return fuzzyMatch(commandQuery, item.name + " " + (aliases[item.id] ?? ""));
  });
  const remainingDestinations = commandQuery.trim()
    ? matchingDestinations
    : matchingDestinations.filter((item) => !recentSurfaces.includes(item.id));
  const matchingProjects = projectRows
    .filter((project) => fuzzyMatch(commandQuery, project.name + " " + (project.description ?? "") + " " + project.id))
    .slice(0, commandQuery.trim() ? 8 : 5);
  const paletteItems = [
    ...(!commandQuery.trim() ? recentItems.map((item) => ({ key: "surface:" + item.id, kind: "surface" as const, id: item.id, label: item.name, detail: item.boundary })) : []),
    ...remainingDestinations.map((item) => ({ key: "surface:" + item.id, kind: "surface" as const, id: item.id, label: item.name, detail: item.boundary })),
    ...matchingProjects.map((project) => ({ key: "project:" + project.id, kind: "project" as const, id: project.id, label: project.name, detail: "Project" })),
  ];
  const selectPaletteItem = (item: { kind: "surface" | "project"; id: string }) => {
    if (item.kind === "project") {
      projectContext?.selectProject(item.id);
      navigateTo("projects", item.id);
      return;
    }
    navigateTo(item.id as SurfaceId);
  };

  // A route change moves to a new surface, but the browser keeps the keyboard
  // focus (and scroll position) where the previous surface left it. Focus the
  // content landmark so keyboard and screen-reader users resume at the top of
  // the new surface instead of in the navigation that is now behind them.
  useEffect(() => {
    mainRef.current?.focus();
  }, [current]);

  // A route change also closes the mobile drawer: leaving it open over the new
  // surface would hide the thing the user just asked for.
  useEffect(() => {
    setDrawerOpen(false);
  }, [current]);

  // Navigating to the Arkana surface closes the overlay: the full-page
  // conversation is now the thing on screen, and leaving the overlay open would
  // put two live Arkana conversations in front of the user at once.
  useEffect(() => {
    if (current === "arkana") setArkanaOpen(false);
  }, [current]);

  // Escape closes the drawer, and the body does not scroll behind it.
  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawerOpen]);

  // The document title is how a screen reader announces a navigation (WCAG
  // 2.4.2). One static <title> for every route leaves that announcement
  // unchanged, so the shell — the single owner of "which surface is current" —
  // derives the title from the surface table rather than a second list.
  useEffect(() => {
    document.title = `${SURFACE_BY_ID[current].name} · ARKADIA`;
  }, [current]);

  return (
    <div className="relative flex min-h-screen flex-col bg-ink text-white">
      <div className="aurora-bg" />

      {showTestIdentityBanner ? (
        <div
          data-testid="test-identity-banner"
          role="status"
          className="w-full shrink-0 bg-amber-500/90 px-3 py-1 text-center font-mono text-[10px] uppercase tracking-widest text-black"
        >
          Disposable test identity — dev-mode only. Not real Firebase authentication.
        </div>
      ) : null}

      <a
        href="#main-content"
        data-testid="skip-to-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:border focus:border-gold/40 focus:bg-panel focus:px-3 focus:py-2 focus:font-mono focus:text-[11px] focus:uppercase focus:tracking-widest focus:text-gold"
      >
        Skip to content
      </a>

      <div className="flex min-h-0 flex-1">
      {/* ── Desktop icon rail + secondary navigation ───────────────────── */}
      <div className="arkadia-icon-rail">
        <button type="button" onClick={() => navigateTo("home")} aria-label="Arkadia home" title="Arkadia home" className="arkadia-rail-brand"><IconHome /></button>
        <div className="arkadia-rail-rule" />
        <nav aria-label="Primary navigation (desktop)" className="arkadia-rail-links">
          {ORDERED_NAV.filter((surfaceItem) => surfaceItem.id !== "home").map((surfaceItem) => { const id = surfaceItem.id; const Icon = SURFACE_ICONS[id]; return (
            <button key={id} type="button" onClick={() => navigateTo(id)} aria-label={SURFACE_BY_ID[id].name}
              aria-current={current === id ? "page" : undefined} title={SURFACE_BY_ID[id].name} className="arkadia-rail-link"><Icon /></button>
          ); })}
        </nav>
        <button type="button" onClick={openCommandPalette} aria-label="Search Arkadia" title="Search" className="arkadia-rail-search"><IconSearch /></button>
        <button type="button" onClick={() => navigateTo(isAuthenticated ? "settings" : "login")} aria-label={isAuthenticated ? "Identity and account settings" : "Sign in"} title="Identity & settings" className="arkadia-rail-identity">
          {isAuthenticated && profile?.display_name ? profile.display_name.trim().charAt(0).toUpperCase() : <IconShield />}
        </button>
      </div>
      {/* ── Contextual secondary panel ─────────────────────────────────── */}
      <aside
        className={`arkadia-secondary-panel sticky top-0 z-20 hidden max-h-[100dvh] shrink-0 flex-col self-start overflow-y-auto border-r border-white/[0.07] md:flex ${panelCollapsed ? "w-0 overflow-hidden border-0 p-0 opacity-0 invisible" : "w-[280px] p-4 opacity-100"}`}
        id="arkadia-secondary-panel"
        aria-label={chrome.railLabel ?? `${activeGroup?.label ?? surface.name} navigation`}
        aria-hidden={panelCollapsed ? true : undefined}
        data-testid="shell-secondary-panel"
        style={{ background: "rgba(7,9,15,.96)", backdropFilter: "blur(18px)" }}
      >
        <div className="arkadia-secondary-header">
          <div className="flex min-w-0 items-center gap-3">
            <div className="min-w-0">
              <span className="arkadia-wordmark block">ARKADIA</span>
              <span className="arkadia-secondary-kicker">{chrome.rail ? chrome.railLabel : activeGroup?.label ?? surface.name}</span>
            </div>
          </div>
          <button type="button" onClick={() => setPanelCollapsed(true)} aria-label="Collapse navigation panel" title="Collapse panel" className="arkadia-panel-collapse">‹</button>
        </div>
        <div className="arkadia-secondary-content">
          {chrome.rail ? (
            <div data-testid="shell-surface-rail">{chrome.rail}</div>
          ) : (
            <nav aria-label={`${activeGroup?.label ?? surface.name} navigation`} className="flex flex-col gap-1">
              {(activeGroup?.items ?? []).map((item) => (
                <NavLink key={item.id} id={item.id} active={current === item.id} label={item.name} onClick={() => navigateTo(item.id)} />
              ))}
            </nav>
          )}
        </div>
        <IdentityBlock onNavigate={navigateTo} />
      </aside>

      {/* ── Main column ─────────────────────────────────────────────────── */}
      <div className="arkadia-main-column relative z-10 flex min-w-0 flex-1 flex-col">
        {/* Header: the current surface, its boundary, and the mobile menu. */}
        <header
          className="sticky top-0 z-30 flex min-h-[60px] items-center gap-3 border-b border-white/[0.07] px-4 md:px-8"
          style={{
            background: "rgba(8,10,17,0.72)",
            backdropFilter: "blur(20px) saturate(1.2)",
            WebkitBackdropFilter: "blur(20px) saturate(1.2)",
          }}
        >
          {panelCollapsed ? <button ref={expandPanelRef} type="button" onClick={() => setPanelCollapsed(false)} aria-label="Expand navigation panel" aria-controls="arkadia-secondary-panel" className="arkadia-panel-expand hidden md:inline-flex">Explore <span>›</span></button> : null}
          <button type="button" onClick={openCommandPalette} aria-label="Search Arkadia" aria-haspopup="dialog" aria-expanded={commandOpen} className="arkadia-search-trigger"><IconSearch /><span className="hidden sm:inline">Search</span><kbd>Ctrl / ⌘ K</kbd></button>
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            aria-label="Open navigation"
            aria-expanded={drawerOpen}
            data-testid="mobile-menu-open"
            className="grid h-11 w-11 place-items-center rounded-lg border border-white/10 text-white/70 md:hidden"
          >
            <IconMenu />
          </button>

          <div className="min-w-0 flex-1">
            <p className="truncate font-mono text-[9px] uppercase tracking-[0.22em] text-white/30">
              {surface.boundary}
            </p>
            <h2 className="truncate text-[15px] font-medium tracking-tight text-white/90">
              {surface.name}
            </h2>
          </div>

          {/* The global Arkana trigger. One control, in the one header, on every
              surface except Arkana itself (where the full-page conversation is
              already the surface). It opens the shell-level overlay, so a
              question about the view in front of you never means leaving it. */}
          {current !== "arkana" ? (
            <button
              type="button"
              onClick={() => setArkanaOpen(true)}
              aria-haspopup="dialog"
              aria-expanded={arkanaOpen}
              data-testid="arkana-overlay-open"
              className="flex flex-none items-center gap-2 rounded-full border border-emerald/25 bg-emerald/5 px-3 py-1.5 font-mono text-[9px] uppercase tracking-[0.18em] text-emerald/80 transition hover:border-emerald/50 hover:text-emerald"
            >
              <IconArkana />
              <span className="hidden sm:inline">Ask Arkana</span>
            </button>
          ) : null}

          {/* The surface's live status, published to the one header. A surface
              that publishes none renders nothing here — no placeholder. */}
          {chrome.status ? (
            <span
              data-testid="shell-surface-status"
              className="hidden max-w-[40%] truncate font-mono text-[9px] uppercase tracking-[0.18em] text-emerald/70 sm:block"
            >
              {chrome.status}
            </span>
          ) : null}

        </header>

          <main
          id="main-content"
          ref={mainRef}
          tabIndex={-1}
          aria-label={`${SURFACE_BY_ID[current].name} content`}
          className="flex min-w-0 flex-1 flex-col focus:outline-none"
        >
          {children}
        </main>
      </div>

      <nav aria-label="Primary navigation (mobile)" className="arkadia-mobile-tabs md:hidden">
        {MOBILE_TAB_IDS.map((id) => (
          <NavLink key={id} id={id} active={current === id} label={SURFACE_BY_ID[id].name} onClick={() => navigateTo(id)} />
        ))}
        <button type="button" onClick={() => setDrawerOpen(true)} aria-label="More destinations" aria-current={MOBILE_TAB_IDS.includes(current) ? undefined : "page"} className="arkadia-mobile-more"><IconMenu /><span>More</span></button>
      </nav>

      </div>

      {/* ── Mobile drawer ───────────────────────────────────────────────── */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 md:hidden">
          <button
            type="button"
            aria-label="Close navigation"
            onClick={() => setDrawerOpen(false)}
            className="absolute inset-0 bg-black/60 backdrop-blur-sm"
          />
          <aside
            className="arkadia-mobile-drawer absolute inset-y-0 left-0 flex w-[280px] max-w-[86vw] flex-col border-r border-white/10 p-4"
            style={{
              background: "linear-gradient(180deg, rgba(10,12,22,0.98) 0%, rgba(5,6,11,0.99) 100%)",
            }}
          >
            <div className="mb-6 flex items-center justify-between px-2">
              <div className="flex items-center gap-3">
                <span className="arkadia-brand-mark" aria-hidden="true"><IconHome /></span>
                <span className="arkadia-wordmark text-[18px]">ARKADIA</span>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close navigation"
                className="grid h-11 w-11 place-items-center rounded-lg border border-white/10 text-white/60"
              >
                <IconClose />
              </button>
            </div>
            <nav aria-label="Primary navigation (drawer)" className="flex flex-col gap-0.5 overflow-y-auto">
              {NAV_GROUPS.map((group) => (
                <div key={group.id} className="cg-nav-group">
                  <p className="cg-nav-group-label">{group.label}</p>
                  {group.items.map((s) => (
                    <NavLink
                      key={s.id}
                      id={s.id}
                      active={current === s.id}
                      label={s.name}
                      onClick={() => navigateTo(s.id)}
                    />
                  ))}
                </div>
              ))}
            </nav>
            <IdentityBlock onNavigate={navigateTo} />
          </aside>
        </div>
      )}

      {/* The global Arkana overlay. Mounted once, by the shell, so there is
          exactly one conversational surface in the product. It is a real
          dialog: Escape and a backdrop click close it, focus moves into the
          composer on open and returns to the trigger on close. */}
      {commandOpen ? (
        <div className="arkadia-command-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setCommandOpen(false); }}>
          <section
            className="arkadia-command"
            role="dialog"
            aria-modal="true"
            aria-labelledby="arkadia-command-title"
            onKeyDown={(event) => {
              if (event.key !== "Tab") return;
              const focusable = Array.from(
                event.currentTarget.querySelectorAll<HTMLElement>(
                  'button:not([disabled]), input:not([disabled]), [href], [tabindex]:not([tabindex="-1"])',
                ),
              ).filter((element) => element.getAttribute("aria-hidden") !== "true");
              const first = focusable[0];
              const last = focusable[focusable.length - 1];
              if (!first || !last) {
                event.preventDefault();
                commandInputRef.current?.focus();
              } else if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
              } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
              }
            }}
          >
            <div className="arkadia-command-heading"><div><p id="arkadia-command-title">Command palette</p><span>Jump to a surface or project</span></div><kbd>ESC</kbd></div>
            <div className="arkadia-command-input"><IconSearch /><input ref={commandInputRef} value={commandQuery} onChange={(event) => { setCommandQuery(event.target.value); setActiveCommandIndex(0); }} placeholder="Search Arkadia…" aria-label="Search destinations and projects" role="combobox" aria-autocomplete="list" aria-expanded="true" aria-controls="arkadia-command-results" aria-activedescendant={paletteItems[activeCommandIndex] ? "arkadia-command-option-" + activeCommandIndex : undefined} onKeyDown={(event) => { if (event.key === "ArrowDown" && paletteItems.length) { event.preventDefault(); setActiveCommandIndex((index) => (index + 1) % paletteItems.length); } else if (event.key === "ArrowUp" && paletteItems.length) { event.preventDefault(); setActiveCommandIndex((index) => (index - 1 + paletteItems.length) % paletteItems.length); } else if (event.key === "Enter" && paletteItems[activeCommandIndex]) { event.preventDefault(); selectPaletteItem(paletteItems[activeCommandIndex]); } }} /></div>
            <div id="arkadia-command-results" role="listbox" aria-label="Search results">
            {!commandQuery.trim() && recentItems.length > 0 ? <div className="arkadia-command-group"><p>Recent</p>{recentItems.map((item) => { const index = paletteItems.findIndex((match) => match.kind === "surface" && match.id === item.id); const Icon = SURFACE_ICONS[item.id]; return <button id={"arkadia-command-option-" + index} key={item.id} type="button" role="option" aria-label={item.name} aria-selected={index === activeCommandIndex} className={index === activeCommandIndex ? "is-active" : ""} aria-current={index === activeCommandIndex ? "true" : undefined} onClick={() => navigateTo(item.id)}><Icon /><span>{item.name}</span><small>{item.boundary}</small></button>; })}</div> : null}
              {remainingDestinations.length > 0 ? <div className="arkadia-command-group"><p>{commandQuery.trim() ? "Destinations" : "All destinations"}</p>{remainingDestinations.map((item) => { const index = paletteItems.findIndex((match) => match.kind === "surface" && match.id === item.id); const Icon = SURFACE_ICONS[item.id]; return <button id={"arkadia-command-option-" + index} key={item.id} type="button" role="option" aria-selected={index === activeCommandIndex} className={index === activeCommandIndex ? "is-active" : ""} aria-current={index === activeCommandIndex ? "true" : undefined} onClick={() => navigateTo(item.id)}><Icon /><span>{item.name}</span><small>{item.boundary}</small></button>; })}</div> : null}
              {matchingProjects.length > 0 ? <div className="arkadia-command-group"><p>Projects</p>{matchingProjects.map((project) => { const index = paletteItems.findIndex((match) => match.kind === "project" && match.id === project.id); const Icon = SURFACE_ICONS.projects; return <button id={"arkadia-command-option-" + index} key={project.id} type="button" role="option" aria-label={project.name} aria-selected={index === activeCommandIndex} className={index === activeCommandIndex ? "is-active" : ""} aria-current={index === activeCommandIndex ? "true" : undefined} onClick={() => selectPaletteItem(paletteItems[index])}><Icon /><span>{project.name}</span><small>Project · {project.status}</small></button>; })}</div> : null}
              {paletteItems.length === 0 ? <div className="arkadia-command-empty">No matching destination or project. Try another term.</div> : null}
            </div>
            <footer><span>Keyboard-first navigation</span><span><kbd>↵</kbd> Open <kbd>ESC</kbd> Close</span></footer>
          </section>
        </div>
      ) : null}

      <ArkanaOverlay open={arkanaOpen} onClose={() => setArkanaOpen(false)} surface={current} />
    </div>
  );
}

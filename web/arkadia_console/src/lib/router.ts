/**
 * Minimal history-based router.
 *
 * One `View` union, one `resolvePath`, one `routeForView` — the same shape the
 * shell uses for navigation. Every surface path is declared in `surfaces.ts`;
 * this module only maps pathname -> surface id.
 */
import { useCallback, useEffect, useState } from "react";
import { SURFACES, SURFACE_BY_ID, type SurfaceId } from "./surfaces";

export interface Route {
  surface: SurfaceId;
  path: string;
  /** Optional sub-section within a surface (for example a Solariun lens). */
  section?: string;
  /**
   * Optional second-level segment for a surface that declares one
   * (`SurfaceDef.param`) — for example the operator surface's boundary instance
   * id in `/operator/boundary/approval-not-execution`.
   */
  param?: string;
}

const SECTION_PATTERN = /^\/([^/]+)\/([^/]+)$/;

/**
 * A three-segment path: `<surface>/<section>/<param>`.
 *
 * Nested addressing is opt-in per surface. Without that gate, adding this pattern
 * would silently widen what every surface accepts — a path such as
 * `/solariun/a/b` would begin resolving to a section-plus-param view the surface
 * never declared, which is how an address bar starts claiming a view that is not
 * rendered.
 */
const PARAM_PATTERN = /^\/([^/]+)\/([^/]+)\/([^/]+)$/;

/**
 * Legacy inbound-link aliases, reconciled to a canonical surface (directive §5.2).
 *
 * `/nexus` was the archived Prism hub's route for the NovaNet view
 * (`routeForView: novanet -> '/nexus'`) and is referenced by archived deep
 * links. It is an *alias*, not a second surface: it resolves to `novanet` and
 * never gets its own entry in `surfaces.ts`.
 *
 * `/oracle` and `/commune` are the same case for the Oracle view. The archived
 * Prism declared `commune: '/oracle'` and accepted both `/oracle` and `/commune`
 * as direct routes, and its home surface sent the Oracle portal to `commune`.
 * The console names that surface `arkana`, so both inbound paths reconcile to it
 * — without an alias they fell through `resolvePath` to `home`, silently
 * discarding the link. Neither path collides with a declared surface path or a
 * backend route (verified against `app.openapi()`), so no surface may claim them.
 *
 * `/gate` and `/living-gate` are the same case for authentication. The archived
 * Prism declared a `gate` view (`direct: '/living-gate' -> gate, '/gate' -> gate`)
 * that mounted `NodeEntry` — the sign-in / "create your node" surface — and every
 * home portal sent an unauthenticated visitor to it. The inventory's disposition
 * for that legacy route is "Adapt → sign-in" (`docs/control-plane/overnight/
 * PRISM-UI-INVENTORY.md` §2), and the console names that declared capability
 * `login` (its own name is "Sign in", path `/login`). Both inbound paths reconcile
 * to it rather than being silently discarded to `home`; neither collides with the
 * canonical `/login` path or a backend route.
 *
 * `/home` and `/knowledge-os` were both entry points in the archived Prism's
 * `direct`/`compatibility` maps and both name a surface the console **declares**.
 * `/home` was an alternate spelling of the home route (`/`), and `/knowledge-os`
 * names the console's own `knowledge` surface literally ("Knowledge OS"). The
 * console rejects `/knowledge-os` as a section of anything (`SECTION_PATTERN`
 * needs two segments) and finds no surface at that path, so without the alias it
 * fell through `resolvePath` to `home` — a real archived deep link silently
 * landed on Home instead of the Knowledge OS. Neither path collides with a
 * declared surface path or a backend route (verified against `app.openapi()`).
 *
 * Deliberately **not** aliased (product decisions, not routing ones — §3/§4
 * forbid inventing a destination for an absent surface):
 *   - `/codex` — the archive routed it to `solariun`'s `knowledge` *lens*, but
 *     the console now has both a `solariun` `knowledge` lens **and** a distinct
 *     `knowledge` surface, so choosing between them is a capability decision this
 *     alias table cannot make.
 *   - `/dashboard`/`/loops`/`/personal-echofeild`/`/echofeild-matrix` — each
 *     addressed a Solariun lens (`overview`/`tasks`/`observatory`) the console
 *     does not declare.
 *
 * `/settings` and `/account` were the same case and are now **reconciled**: the
 * console declares a canonical `settings` surface at `/settings` (identity,
 * preferences, integrations, security, workspace configuration), so `/settings`
 * is that surface's own path and `/account` reconciles to it as an alias.
 */
export const PATH_ALIASES: Record<string, SurfaceId> = {
  "/nexus": "novanet",
  "/oracle": "arkana",
  "/commune": "arkana",
  "/home": "home",
  "/knowledge-os": "knowledge",
  "/gate": "login",
  "/living-gate": "login",
  // The archived Living Gate's creation copy ("Create free Arkadia profile")
  // addressed `NodeEntry`, whose inventory disposition is "Adapt → sign-in".
  // Sign-in alone left new users outside the product, so creation is its own
  // declared surface (`signup`) and both archived entry paths reconcile to it
  // rather than falling through to `home`. Neither collides with a declared
  // path or a backend route.
  "/create-node": "signup",
  "/join": "signup",
  // The retired operator bundle answered `/n-atlas-tester` directly. The view it
  // rendered is now a surface of this application at `/n-atlas-lab`, so the
  // inbound path reconciles to that surface instead of falling through to `home`.
  // It is an alias, never a second surface: the canonical path is the one
  // declared in `surfaces.ts`, and the resolver returns that path so the
  // address bar is normalised on load.
  "/n-atlas-tester": "n-atlas",
  // `/account` addressed the archived Solariun `settings` lens. The console now
  // declares a canonical `settings` surface at `/settings`, so `/account`
  // reconciles to it as an alias — the same "one canonical surface, legacy
  // inbound path kept working" rule as `/nexus`. It does not collide with a
  // declared surface path or a backend route (verified against `app.openapi()`).
  "/account": "settings",
};

/**
 * Legacy inbound paths that addressed a **lens within** a surface, not a surface.
 *
 * `PATH_ALIASES` maps a legacy path to a `SurfaceId`, which is the right shape for
 * `/nexus` → `novanet` but cannot express `/encyclopedia`: the archived Prism
 * routed that path to `NexusSpiralCodex`, which the console now expresses as the
 * NovaNet **`codex`** lens. The destination is *surface + section*, so putting it
 * in `PATH_ALIASES` would resolve it to NovaNet *without* selecting the lens — the
 * right surface showing the wrong view. Lens addressing therefore gets its own
 * table rather than being forced into the surface-shaped one.
 *
 * Both paths read `GET /api/codex`, the shared public corpus
 * (`NovaNetPage.tsx` renders it as the "Encyclopedia Galactica" lens), and both
 * resolve to `novanet` + `codex`. Neither collides with a declared surface path
 * or a backend route. The archived Prism declared these as exact routes with no
 * sub-paths, so only the exact path matches: a deeper path (`/encyclopedia/x`)
 * has no canonical form here and falls through to `home` rather than emitting a
 * path the router cannot read back.
 */
export const LENS_ALIASES: Record<string, { surface: SurfaceId; section: string }> = {
  "/encyclopedia": { surface: "novanet", section: "codex" },
  "/spiral-codex": { surface: "novanet", section: "codex" },
};

export function resolvePath(pathname: string): Route {
  const path = pathname.replace(/\/+$/, "") || "/";

  // A lens alias carries a section, so it is resolved before the segment branch:
  // `/encyclopedia` must land on NovaNet's `codex` lens, not on NovaNet's default
  // view. `routeForSurface` is used rather than string concatenation so the
  // emitted path is exactly the one the resolver reads back.
  const lens = LENS_ALIASES[path];
  if (lens) {
    return {
      surface: lens.surface,
      section: lens.section,
      path: routeForSurface(lens.surface, lens.section),
    };
  }

  // An alias reconciles the legacy inbound *namespace*, not only its root. The
  // archived hub declared `/nexus/ims`, `/nexus/grove`, `/nexus/larder` and
  // `/nexus/distribution` (`archive/frontend/arkadia-prism/web/public_prism/
  // src/App.tsx:71-72`), and every one of them resolved to `home` while the
  // alias table matched the exact string `/nexus` only. The remainder of the
  // path becomes the section — exactly as for a declared surface such as
  // `/solariun/knowledge` — so `/nexus/ims` reaches NovaNet and renders its own
  // honest `NotYetWired` state for an undelivered lens, instead of silently
  // discarding the shared link. This restores *resolution*; it claims nothing
  // about whether a legacy sub-view's backend contract is serviceable.
  const segments = path.split("/").filter(Boolean);
  const alias = PATH_ALIASES[`/${segments[0] ?? ""}`];
  if (alias) {
    // Only a *single* remainder segment is a section. A declared surface accepts
    // a section only when the whole path is `<surface>/<one segment>`
    // (`SECTION_PATTERN`), so a two-segment remainder (`/nexus/a/b`) has no
    // canonical path: the aliased surface resolves it, but its address-bar form
    // falls through to `home`, and the normalisation on load would then rewrite a
    // shared `/nexus/a/b` link to `/`, discarding it again. Carrying only the
    // supported depth keeps every returned path one the resolver reads back
    // unchanged — `/nexus/ims` still reaches NovaNet, and the alias branch cannot
    // emit a path the router itself does not understand.
    //
    // The root surface is the same rule in a second shape. `home` is declared at
    // `/`, so joining a section to it emits `//<segment>`: a protocol-relative
    // URL, which a browser reads as a *host*, not a path. Both the join and the
    // section are therefore delegated to `routeForSurface`, so the alias branch
    // cannot disagree with the navigation wrapper about which paths are
    // addressable.
    const base = SURFACE_BY_ID[alias].path;
    const section = segments.length === 2 && base !== "/" ? segments[1] : undefined;
    return { surface: alias, section, path: routeForSurface(alias, section) };
  }

  // A nested path resolves only when the surface declares a `param`. The
  // declaration is the gate: a deeper path for an undeclared surface falls
  // through to `home` exactly as before this route shape existed.
  const nested = path.match(PARAM_PATTERN);
  if (nested) {
    const surface = SURFACES.find((s) => s.path === `/${nested[1]}` && s.param);
    if (surface) return { surface: surface.id, section: nested[2], param: nested[3], path };
  }

  const match = path.match(SECTION_PATTERN);
  if (match) {
    const surface = SURFACES.find((s) => s.path === `/${match[1]}`);
    if (surface) return { surface: surface.id, section: match[2], path };
  }
  const surface = SURFACES.find((s) => s.path === path);
  if (surface) return { surface: surface.id, path: surface.path };
  return { surface: "home", path: "/" };
}

export function routeForSurface(id: SurfaceId, section?: string, param?: string): string {
  const base = SURFACE_BY_ID[id].path;
  if (!section || base === "/") return base;
  return param ? `${base}/${section}/${param}` : `${base}/${section}`;
}

export function useRouter() {
  const [route, setRoute] = useState<Route>(() => resolvePath(window.location.pathname));

  // An inbound legacy alias (`/nexus`), a trailing slash, or an unrouted path
  // renders the correct surface but leaves the address bar disagreeing with it,
  // so a copied or shared link keeps propagating a path the console does not
  // declare. The archived Prism normalised once on load
  // (`App.tsx:102 history.replaceState`); the console owns that here, in the one
  // module that resolves a pathname. `replaceState` rather than `pushState`: the
  // inbound path is not a navigation the user can go back to.
  useEffect(() => {
    const canonical = resolvePath(window.location.pathname).path;
    if (window.location.pathname !== canonical) {
      window.history.replaceState({}, "", canonical);
    }
  }, []);

  useEffect(() => {
    const onPop = () => setRoute(resolvePath(window.location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const navigate = useCallback((id: SurfaceId, section?: string, param?: string) => {
    const next = routeForSurface(id, section, param);
    if (window.location.pathname !== next) window.history.pushState({}, "", next);
    setRoute({ surface: id, section, param, path: next });
  }, []);

  return { route, navigate };
}

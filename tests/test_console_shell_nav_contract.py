"""Console shell / navigation / design-system contract (Slice A).

Directive §5 and §9 require that a route/suffix or shell decision be *explicit
and regression-protected*, and that one global navigation model and one router
survive reconciliation. These are source-level contracts over
``web/arkadia_console`` — this repository's frontend-test convention — and each
detector carries a negative control so it cannot be disarmed by editing the
console source alone.

Domain: the Arkadia Console (``web/arkadia_console``), the primary application.
The retired Prism UI is archived under ``archive/frontend/arkadia-prism`` and is
not built or served.

The assertions here are deliberately disjoint from the existing guards:
``test_canonical_frontend_routing.py`` (reserved prefixes + backend-route
shadowing), ``test_aeas05_canonical_frontend_acceptance.py`` (auth threshold +
CP10 gate testids) and ``test_frontend_arkadia_console_rebuild_01.py`` (archive
preservation). This file covers what none of them do: one navigation model, one
router/surface declaration, no hardcoded deployment origin, no page-local colour
literals, and surface -> composition-root wiring.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONSOLE = ROOT / "web" / "arkadia_console"
SRC = CONSOLE / "src"
SURFACES_PATH = SRC / "lib" / "surfaces.ts"
ROUTER_PATH = SRC / "lib" / "router.ts"
SHELL_PATH = SRC / "components" / "Shell.tsx"
APP_PATH = SRC / "App.tsx"
APPCONFIG_PATH = SRC / "lib" / "apiConfig.ts"
INDEX_CSS_PATH = SRC / "index.css"
TAILWIND_PATH = CONSOLE / "tailwind.config.js"

SURFACES = SURFACES_PATH.read_text(encoding="utf-8")
ROUTER = ROUTER_PATH.read_text(encoding="utf-8")
SHELL = SHELL_PATH.read_text(encoding="utf-8")
APP = APP_PATH.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Detectors (module-level so the negative controls exercise the same code the
# live assertions use — a detector that is only proven on synthetic input, or
# only on the live tree, proves nothing about the other).
# ---------------------------------------------------------------------------


def _declared_surface_ids(text: str) -> list[str]:
    """The ids in the ``SurfaceId`` union of surfaces.ts."""
    union = re.search(r"export type SurfaceId\s*=\s*(.*?);", text, re.DOTALL)
    assert union, "surfaces.ts declares no SurfaceId union"
    return re.findall(r'"([^"]+)"', union.group(1))


def _declared_paths(text: str) -> list[str]:
    return re.findall(r'path: "([^"]+)"', text)


_SURFACE_SWITCH = re.compile(
    r"switch\s*\(\s*route\.surface\s*\)\s*\{(.*?)\n\s*\}", re.DOTALL
)
_COMPOSITION_CASE = re.compile(r'case "([^"]+)":')


def _composition_root_surface_ids(text: str) -> set[str]:
    """The surface ids the composition root actually dispatches on.

    The composition root dispatches on ``switch (route.surface)``. A declared
    surface with no case silently renders the default — a blank surface with no
    type error and no test failure. This is the detector for that class.

    Two ways a *non-dispatch* could be read as a dispatch, both of which make a
    missing surface look composed:

      * a commented-out case — ``// case "workspace":`` contains the pattern, so
        the detector must read code, not text (the defect measured below);
      * a case in some *other* switch — only ``route.surface`` dispatches to a
        surface, so the domain is the surface switch block, not the whole file.
    """
    match = _SURFACE_SWITCH.search(_without_ts_comments(text))
    if match is None:
        return set()
    return set(_COMPOSITION_CASE.findall(match.group(1)))


def _hardcoded_origins(sources: dict[str, str]) -> list[tuple[str, str]]:
    """Absolute deployment origins in frontend source.

    ``http://``/``https://`` URL *literals* are deployment origins. Relative
    imports and type references contain no scheme, so they are unaffected. The
    canonical API base is resolved at runtime (``apiConfig.ts``); a hardcoded
    origin is the second-API-base defect directive §5.5 forbids.
    """
    pattern = re.compile(r"""["'`]https?://""")
    return [(name, src) for name, src in sources.items() if pattern.search(src)]


def _without_ts_comments(source: str) -> str:
    """Remove block and full-line TS/JS comments while preserving line boundaries."""
    source = re.sub(
        r"/\*.*?\*/",
        lambda match: "\n" * match.group(0).count("\n"),
        source,
        flags=re.DOTALL,
    )
    return re.sub(r"(?m)^\s*//.*$", "", source)

def _not_a_colour(source: str) -> str:
    """Blank out ``#<digits>`` sequences that cannot be colour declarations.

    Two shapes are *structurally identical* to a three-digit hex colour, so no
    pattern for "is this a colour" can separate them and they are removed by
    context instead:

      * an HTML numeric character reference — ``&#123;`` is the entity for ``{``,
        used in JSX text so a brace does not open an expression container;
      * a pull-request citation — ``PR #294``.

    Removing them keeps the detector precise about *colours* rather than
    loosening the hex pattern, which would also stop catching a real one.
    """
    return re.sub(r"&#\d+;|(?<=\bPR )#\d+\b", "", source)


def _hex_colour_literals(sources: dict[str, str]) -> list[tuple[str, str]]:
    """Hex colour literals in TS/TSX source, excluding non-colour `#` uses.

    Design tokens live in ``tailwind.config.js`` (one shared palette) and
    ``index.css``; a page-local hex is styling drift, the defect Slice A exists
    to remove. Comments may mention pull-request numbers such as `#493`, and body
    copy may carry HTML entities such as `&#123;`; those are not colour
    declarations and must not trip the detector (see :func:`_not_a_colour`).
    """
    pattern = re.compile(r"#[0-9A-Fa-f]{3,8}\b")
    return [
        (name, src)
        for name, src in sources.items()
        if pattern.search(_not_a_colour(_without_ts_comments(src)))
    ]


def _ts_sources() -> dict[str, str]:
    return {
        str(p.relative_to(ROOT)): p.read_text(encoding="utf-8")
        for p in sorted(SRC.rglob("*.ts*"))
    }


def _opening_tag_at(src: str, start: int) -> tuple[str, str] | None:
    """``(tag_name, tag_text)`` for the JSX opening tag beginning at ``start``.

    Scans to the matching ``>`` while tracking brace depth and string quotes, so
    a ``=>`` inside a JSX expression container does not terminate the tag (a
    naive ``<[^>]*>`` match would cut the attribute list in half and hide the
    handler it is looking for).
    """
    m = re.match(r"<([A-Za-z][A-Za-z0-9.]*)", src[start:])
    if not m:
        return None
    i, depth, quote = start + 1, 0, None
    while i < len(src):
        c = src[i]
        if quote:
            if c == quote:
                quote = None
        elif c in "\"'`":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == ">" and depth == 0:
            return m.group(1), src[start : i + 1]
        i += 1
    return None


def _elements_carrying_testid(src: str) -> list[tuple[str, str]]:
    """Every JSX element whose opening tag carries a ``data-testid``."""
    found = []
    for m in re.finditer(r"data-testid=", src):
        start = src.rfind("<", 0, m.start())
        if start == -1:
            continue
        tag = _opening_tag_at(src, start)
        if tag is not None and "data-testid=" in tag[1]:
            found.append(tag)
    return found


LENS_CONTROL_TESTID = re.compile(r"-lens-")


def _decorative_lens_controls(sources: dict[str, str]) -> list[str]:
    """Lens controls that cannot navigate — the decorative control §4 forbids.

    A per-lens testid marks something the user is meant to operate. If it is not
    a ``<button>`` carrying an ``onClick`` it does nothing. The strip *container*
    (``...-lenses``) carries no per-lens testid and is not a control, so it is
    deliberately out of scope.
    """
    defects = []
    for name, src in sources.items():
        for tag_name, tag_text in _elements_carrying_testid(src):
            if not LENS_CONTROL_TESTID.search(tag_text):
                continue
            if tag_name != "button" or "onClick" not in tag_text:
                defects.append(f"{name}: <{tag_name}> {tag_text[:70]!r}")
    return defects


def _lens_testid_owners(sources: dict[str, str]) -> list[str]:
    """Files that declare a per-lens testid — the lens strip's owner(s)."""
    return [
        name
        for name, src in sources.items()
        if any(LENS_CONTROL_TESTID.search(t) for _, t in _elements_carrying_testid(src))
    ]


SKIP_TARGET = 'id="main-content"'


def _skip_link_tag(shell_text: str) -> str | None:
    """The opening tag of the skip-to-content link, or None."""
    i = shell_text.find('data-testid="skip-to-content"')
    if i == -1:
        return None
    start = shell_text.rfind("<", 0, i)
    if start == -1:
        return None
    tag = _opening_tag_at(shell_text, start)
    return tag[1] if tag else None


def _main_landmark_tag(shell_text: str) -> str | None:
    """The ``<main>`` tag carrying the skip-link target id, or None."""
    for m in re.finditer(r"<main\b", shell_text):
        tag = _opening_tag_at(shell_text, m.start())
        if tag is not None and SKIP_TARGET in tag[1]:
            return tag[1]
    return None


def _keyboard_landmark_defects(shell_text: str) -> list[str]:
    """Reasons the shell is not keyboard-reachable. Empty == reachable.

    Keyboard reachability has three parts that fail independently: the skip link
    must exist, it must target a landmark that actually exists, and that
    landmark must be programmatically focusable (``tabIndex=-1``) or the browser
    clears the hash without moving focus.
    """
    defects = []
    tag = _skip_link_tag(shell_text)
    if tag is None:
        defects.append("no skip-to-content link")
    elif 'href="#main-content"' not in tag:
        defects.append("skip link does not target #main-content")
    landmark = _main_landmark_tag(shell_text)
    if landmark is None:
        defects.append("no content landmark with id=main-content")
    elif "tabIndex" not in landmark:
        defects.append("content landmark is not focusable")
    return defects


FOCUS_ON_ROUTE = re.compile(
    r"useEffect\(\s*\(\)\s*=>\s*\{.*?\.focus\(\)\s*;?\s*\}\s*,\s*\[current\]\s*\)",
    re.DOTALL,
)


def _focus_bound_to_route(shell_text: str) -> bool:
    """True when focus is moved to the content landmark on a route change."""
    return bool(FOCUS_ON_ROUTE.search(shell_text))


# ---------------------------------------------------------------------------
# One navigation model, one router/surface declaration
# ---------------------------------------------------------------------------


def _navigation_owners(sources: dict[str, str]) -> list[str]:
    """Modules that own a navigation list — the second-owner detector.

    Module level, so the negative control exercises the *same* code the live
    assertion does. The control below used to restate this comprehension, which
    made it vacuous: renaming the marker in the live test left the control
    passing, so the detector could be disarmed with no red test.
    """
    return sorted(name for name, src in sources.items() if "NAV_SURFACES" in src)


def test_navigation_model_is_declared_exactly_once():
    """One global navigation model: the shell renders the surface table, and no
    other component owns a navigation list (directive §5.1, §4 Slice A)."""
    nav_modules = _navigation_owners(_ts_sources())
    assert nav_modules == [str(SHELL_PATH.relative_to(ROOT))], (
        f"the navigation model must live only in Shell.tsx; found {nav_modules}"
    )
    assert "NAV_SURFACES = SURFACES.filter" in SHELL, (
        "the shell must derive navigation from the surface table, not a second list"
    )


def test_shell_is_mounted_exactly_once():
    """A second shell mount would be a second navigation path. The composition
    root is the only place that mounts it.

    The test-only layout harness and the behavioural test are the one sanctioned
    exception: they mount the real `Shell` to *measure* it, are not reachable
    from `index.html`, and are not in the production entry graph. They are named
    explicitly here rather than excluded by a wildcard, so a new mount anywhere
    else still reddens this guard.
    """
    sanctioned = {
        str(APP_PATH.relative_to(ROOT)),
        "web/arkadia_console/src/layout-harness.tsx",
        "web/arkadia_console/src/lib/surfaceChrome.test.tsx",
        # The global Arkana overlay's behavioural test mounts the real `Shell` to
        # measure that the overlay is mounted exactly once and that its trigger is
        # suppressed on the Arkana surface. It is test-only, is not reachable from
        # `index.html`, and is not in the production entry graph — the same
        # sanctioned exception as the two entries above.
        "web/arkadia_console/src/components/arkana/ArkanaOverlay.test.tsx",
        # The shell's own layout test mounts the real `Shell` to measure the
        # banner's layering and the navigation column's pinning. Same sanctioned
        # exception: test-only, not reachable from `index.html`, not in the
        # production entry graph.
        "web/arkadia_console/src/components/Shell.test.tsx",
    }
    importers = [name for name, src in _ts_sources().items() if "<Shell" in src]
    assert set(importers) == sanctioned, f"<Shell> is mounted in {importers}"
    # The production composition root must still be exactly one of them.
    assert str(APP_PATH.relative_to(ROOT)) in importers


def _pathname_parsers(sources: dict[str, str]) -> list[str]:
    """Modules that read ``window.location.pathname`` — the second-router detector.

    Module level, so the negative control exercises the *same* code the live
    assertion does. Held inline, the comprehension could be neutered to
    ``users = []`` with all 53 nodes still green (measured 2026-11-20 at `main`
    `b842892b`): the live assertion was satisfied by a detector that reports
    nothing, and no control called it.
    """
    return sorted(
        name
        for name, src in sources.items()
        if "window.location.pathname" in src and name != str(ROUTER_PATH.relative_to(ROOT))
    )


def test_router_module_owns_the_only_pathname_resolution():
    """One router: pathname -> surface resolution must live in router.ts only."""
    users = _pathname_parsers(_ts_sources())
    assert users == [], f"pathname is parsed outside the shared router in {users}"


def test_detector_flags_a_second_pathname_parser():
    """Negative control: a module outside router.ts reading the pathname.

    Both polarities: the injected reader must be reported, and the live tree must
    not be — so a detector that reports unconditionally cannot pass either.
    """
    sources = dict(_ts_sources())
    sources["web/arkadia_console/src/components/SecondRouter.tsx"] = (
        'const here = window.location.pathname;\n'
    )
    assert _pathname_parsers(sources) == [
        "web/arkadia_console/src/components/SecondRouter.tsx"
    ], "the second-router detector missed a pathname read outside router.ts"
    assert _pathname_parsers(_ts_sources()) == [], "the live tree must not be reported"


# ---------------------------------------------------------------------------
# The address bar agrees with the rendered surface (directive §5.2)
# ---------------------------------------------------------------------------


def _js_route_resolver(router_text: str) -> dict:
    """Evaluate ``resolvePath``/``routeForSurface``/``SURFACES`` in Node.

    The routing functions are pure and dependency-free, so they can be executed
    rather than pattern-matched. That matters here: the property under test is
    *what path a given inbound pathname resolves to*, which a source-text pin
    cannot observe — it can only restate the implementation.
    """
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    assert node, "node is required to evaluate the console router"

    def strip_types(source: str) -> str:
        source = re.sub(r"^import[^;]+;\s*$", "", source, flags=re.MULTILINE)
        source = re.sub(r"^export\s+", "", source, flags=re.MULTILINE)
        source = re.sub(r":\s*(?:SurfaceId|SurfaceDef\[\]|Route|string|boolean|Record<[^>]*>)\b", "", source)
        return source

    surfaces = strip_types(SURFACES_PATH.read_text(encoding="utf-8"))
    # The registry object is `as const`; strip the assertion for plain JS.
    router = strip_types(router_text).replace("as const", "")
    probes = [
        "/nexus",
        "/novanet",
        "/nexus/",
        "/",
        "/about",
        "/invented",
        "/login/",
        "/solariun/knowledge",
        "/oracle",
        "/commune",
        "/home",
        "/knowledge-os",
        "/gate",
        "/living-gate",
        # Legacy hub sub-paths: an alias reconciles the *namespace*, not only its
        # root (see `test_alias_sub_paths_resolve_into_the_target_surface`).
        "/nexus/ims",
        "/nexus/grove",
        "/nexus/larder",
        "/nexus/distribution",
        # A deeper sub-path and a declared surface's own section, to prove the
        # alias branch swallows neither.
        "/nexus/a/b",
        "/novanet/ims",
        # Lens aliases: a legacy path that addressed a lens within a surface.
        "/encyclopedia",
        "/spiral-codex",
        "/encyclopedia/",
        "/encyclopedia/x",
        "/spiral-codex/a/b",
    ]
    script = (
        surfaces
        + "\n"
        + router
        + "\n"
        + f"const probes = {json.dumps(probes)};\n"
        + "console.log(JSON.stringify(probes.map((p) => resolvePath(p).path)));\n"
    )
    result = subprocess.run(
        [node, "-e", script],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"router evaluation failed: {result.stderr.strip()}"
    return dict(zip(probes, json.loads(result.stdout)))


def _strip_types(source: str) -> str:
    source = re.sub(r"^import[^;]+;\s*$", "", source, flags=re.MULTILINE)
    source = re.sub(r"^export\s+", "", source, flags=re.MULTILINE)
    source = re.sub(
        r":\s*(?:SurfaceId|SurfaceDef\[\]|Route|string|boolean|Record<[^>]*>)\b", "", source
    )
    return source


def _reread_canonical_paths(router_text: str) -> list[tuple[str, str, str]]:
    """Inbound paths whose canonical path the router does not read back unchanged.

    `useRouter` resolves the inbound pathname and `replaceState`s the canonical
    path on load, so a canonical path that resolves to something *else* is a
    shared link the normalisation silently rewrites -- the class this guard exists
    to prevent. Returns `(inbound, canonical, reread)` for every offender.
    """
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    surfaces = _strip_types(SURFACES_PATH.read_text(encoding="utf-8"))
    router = _strip_types(router_text).replace("as const", "")
    # The alias probes are *derived* from `PATH_ALIASES`, not hand-listed. A
    # hand-maintained list is how this guard missed `/home/x`: the alias branch
    # emitted the protocol-relative `//x` (a browser reads that as a *host*, not a
    # path) while every probed alias read back unchanged, so the detector stayed
    # green on a live defect. Deriving the probes means a newly declared alias is
    # judged by the same rule instead of silently escaping it.
    alias_probes: list[str] = []
    for alias in sorted(_path_aliases(router_text)):
        alias_probes += [alias, f"{alias}/x", f"{alias}/x/y"]
    probes = [
        # Declared-surface and fallback probes, which exercise the section branch
        # and the `home` fallback rather than the alias branch.
        "/novanet",
        "/novanet/ims",
        "/novanet/a/b",
        "/solariun/knowledge",
        "/solariun/a/b",
        "/encyclopedia",
        "/spiral-codex",
        "/encyclopedia/x",
        "/",
        "/login/",
        "/invented",
        # Deeper than any section, to prove the alias branch bounds the depth.
        "/nexus/a/b",
        "/nexus/a/b/c",
    ] + alias_probes
    script = (
        surfaces
        + "\n"
        + router
        + "\n"
        + f"const probes = {json.dumps(probes)};\n"
        + "console.log(JSON.stringify(probes.map((p) => {\n"
        + "  const a = resolvePath(p).path;\n"
        + "  return [p, a, resolvePath(a).path];\n"
        + "})));\n"
    )
    result = subprocess.run(
        [node, "-e", script],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"router evaluation failed: {result.stderr.strip()}"
    return [tuple(row) for row in json.loads(result.stdout) if row[1] != row[2]]


def _normalises_on_load(router_text: str) -> bool:
    """True when the router writes a resolved canonical path back to the address bar.

    Comments are stripped first: the pre-repair control below is proven by
    *removing the call*, and a detector that also matched the call's name in a
    comment would report the repaired file as unrepaired (and the control as
    passing) — the mention-vs-execution confusion this guard exists to avoid.
    """
    code = re.sub(r"//[^\n]*", "", router_text)
    return bool(re.search(r"history\.replaceState\([^)]*canonical", code))


def test_the_router_normalises_the_address_bar_to_a_declared_surface_path():
    """Every inbound pathname must resolve to a *declared* surface path, or to a
    section of one, and the router must write that canonical path back.

    The archived Prism did this once on load (`App.tsx:102 history.replaceState`);
    the console rendered the right surface but left the address bar holding the
    inbound alias, so a copied link kept propagating a path no surface declares.
    A section path (`/solariun/knowledge`) is canonical for its own surface — it
    is `<declared surface path>/<section>`, not a second surface.
    """
    resolved = _js_route_resolver(ROUTER)
    declared = set(_declared_paths(SURFACES))

    def is_canonical(path: str) -> bool:
        if path in declared:
            return True
        return any(path.startswith(f"{base}/") for base in declared if base != "/")

    undeclared = sorted({p for p in resolved.values() if not is_canonical(p)})
    assert undeclared == [], (
        f"inbound pathname(s) resolve to a path no surface declares: {undeclared}"
    )
    assert resolved["/nexus"] == "/novanet", resolved
    assert resolved["/oracle"] == "/arkana", resolved
    assert resolved["/commune"] == "/arkana", resolved
    assert resolved["/invented"] == "/", resolved
    # A section path is already canonical: normalising it must not flatten it.
    assert resolved["/solariun/knowledge"] == "/solariun/knowledge", resolved

    assert _normalises_on_load(ROUTER), (
        "the router must write the canonical path back to the address bar on load"
    )
    assert re.search(r"window\.location\.pathname !== canonical", ROUTER), (
        "the normalisation must be conditional, so a canonical path is not rewritten"
    )


def test_detector_flags_a_router_that_leaves_the_inbound_path_in_the_address_bar():
    """Negative control: the pre-repair shape — a router that resolves a surface
    but never rewrites the address bar — must be reported."""
    stale = ROUTER.replace(
        'window.history.replaceState({}, "", canonical);', "void canonical;"
    )
    assert stale != ROUTER, "control did not mutate router.ts -- detector unproven"
    assert not _normalises_on_load(stale), (
        "the detector must report a router that never rewrites the address bar"
    )
    assert _normalises_on_load(ROUTER), "the repaired router must not be reported"


# ---------------------------------------------------------------------------
# Surfaces: declared -> routed -> composed
# ---------------------------------------------------------------------------


def test_every_surface_id_has_a_path_and_the_union_matches_the_table():
    ids = _declared_surface_ids(SURFACES)
    paths = _declared_paths(SURFACES)
    assert ids, "no surface ids declared -- the guard would be vacuous"
    assert len(paths) == len(ids), (
        f"surfaces.ts declares {len(ids)} ids but {len(paths)} paths; a surface "
        f"without a path cannot be routed"
    )
    assert len(set(paths)) == len(paths), f"duplicate surface path in surfaces.ts: {paths}"


def test_every_declared_surface_is_composed_in_the_app_root():
    """Every declared surface must be reachable in the composition root. A
    declared-but-unhandled surface renders the default page with no error."""
    declared = set(_declared_surface_ids(SURFACES))
    composed = _composition_root_surface_ids(APP)
    assert composed, "App.tsx has no surface switch -- the guard would be vacuous"
    missing = sorted(declared - composed)
    assert missing == [], (
        f"declared surface(s) {missing} have no case in App.tsx and would render the "
        f"default page instead of their own surface"
    )


# ---------------------------------------------------------------------------
# Legacy route aliases (directive §5.2/§5.6)
# ---------------------------------------------------------------------------


def _path_aliases(text: str) -> dict[str, str]:
    """The ``PATH_ALIASES`` map: legacy inbound path -> canonical SurfaceId."""
    block = re.search(r"PATH_ALIASES[^=]*=\s*\{(.*?)\}", text, re.DOTALL)
    assert block, "router.ts declares no PATH_ALIASES map"
    return dict(re.findall(r'"([^"]+)"\s*:\s*"([^"]+)"', block.group(1)))


def _alias_defects(router_text: str, surfaces_text: str) -> list[str]:
    """Reasons a declared alias would be wrong. Empty == every alias is sound."""
    aliases = _path_aliases(router_text)
    ids = set(_declared_surface_ids(surfaces_text))
    paths = set(_declared_paths(surfaces_text))
    defects = []
    for alias, target in sorted(aliases.items()):
        if target not in ids:
            defects.append(f"alias {alias!r} targets undeclared surface {target!r}")
        if alias in paths:
            defects.append(
                f"alias {alias!r} collides with the canonical path of a declared "
                f"surface -- an alias must not duplicate a real route"
            )
    return defects


def test_legacy_route_aliases_resolve_to_declared_surfaces_only():
    """A legacy path is an *alias*, never a second surface: it must resolve to a
    surface that is actually declared, and must not shadow a canonical path."""
    assert _path_aliases(ROUTER), (
        "no legacy alias declared -- if /nexus support was removed, delete this "
        "guard deliberately rather than letting it pass vacuously"
    )
    assert _alias_defects(ROUTER, SURFACES) == []


def test_nexus_is_an_alias_of_novanet_not_a_second_surface():
    """The archived Prism hub routed `novanet` to `/nexus`. Reconciliation keeps
    the inbound path working while owning exactly one canonical surface."""
    assert _path_aliases(ROUTER).get("/nexus") == "novanet"
    assert "/nexus" not in _declared_paths(SURFACES)


def test_oracle_and_commune_reconcile_to_the_arkana_surface():
    """The archived Prism routed the Oracle view to `/oracle` (`commune: '/oracle'`)
    and also accepted `/commune` directly, and its home surface sent the Oracle
    portal to `commune`. The console names that surface `arkana`, so both inbound
    paths must reconcile to it.

    Without the aliases, `resolvePath` fell through to `home` -- a real archived
    deep link silently landed on Home instead of the Oracle. The paths are
    asserted *distinct from* the declared surface paths here because the
    soundness detector above already rejects a collision.
    """
    aliases = _path_aliases(ROUTER)
    assert aliases.get("/oracle") == "arkana", aliases
    assert aliases.get("/commune") == "arkana", aliases
    for legacy in ("/oracle", "/commune"):
        assert legacy not in _declared_paths(SURFACES), (
            f"{legacy} is an alias, not a second surface"
        )
    assert _alias_defects(ROUTER, SURFACES) == []


def test_home_and_knowledge_os_reconcile_to_declared_surfaces():
    """Two more archived inbound paths name a surface the console declares."""
    aliases = _path_aliases(ROUTER)
    assert aliases.get("/home") == "home", aliases
    assert aliases.get("/knowledge-os") == "knowledge", aliases
    for legacy in ("/home", "/knowledge-os"):
        assert legacy not in _declared_paths(SURFACES), f"{legacy} is an alias, not a second surface"
    resolved = _js_route_resolver(ROUTER)
    assert resolved["/home"] == "/", resolved
    assert resolved["/knowledge-os"] == "/knowledge", resolved
    assert _alias_defects(ROUTER, SURFACES) == []


def test_detector_flags_an_unaliased_knowledge_os_that_falls_through_to_home():
    """Negative control: removing the alias must reproduce the measured fall-through."""
    repaired = _js_route_resolver(ROUTER)
    assert repaired["/knowledge-os"] == "/knowledge", repaired
    stripped = re.sub(r'\n\s*"/knowledge-os": "knowledge",', "", ROUTER)
    assert stripped != ROUTER, "control did not mutate router.ts -- detector unproven"
    assert _js_route_resolver(stripped)["/knowledge-os"] == "/", (
        "the control must reproduce the pre-repair fall-through to home"
    )


def test_gate_and_living_gate_reconcile_to_the_login_surface():
    """Archived gate paths mount the sign-in capability, not Home."""
    aliases = _path_aliases(ROUTER)
    assert aliases.get("/gate") == "login", aliases
    assert aliases.get("/living-gate") == "login", aliases
    for legacy in ("/gate", "/living-gate"):
        assert legacy not in _declared_paths(SURFACES), f"{legacy} is an alias, not a second surface"
    resolved = _js_route_resolver(ROUTER)
    assert resolved["/gate"] == "/login", resolved
    assert resolved["/living-gate"] == "/login", resolved
    assert _alias_defects(ROUTER, SURFACES) == []


def test_detector_flags_an_unaliased_gate_that_falls_through_to_home():
    """Negative control: removing both aliases must reproduce the pre-repair fall-through."""
    repaired = _js_route_resolver(ROUTER)
    assert repaired["/gate"] == "/login", repaired
    stripped = re.sub(r'\n\s*"/gate": "login",\n\s*"/living-gate": "login",', "", ROUTER)
    assert stripped != ROUTER, "control did not mutate router.ts -- detector unproven"
    assert _js_route_resolver(stripped)["/gate"] == "/", (
        "the control must reproduce the pre-repair fall-through to home"
    )
    assert _js_route_resolver(stripped)["/living-gate"] == "/"


def test_detector_flags_an_oracle_alias_that_falls_through_to_home():
    """Negative control: the pre-repair shape -- `/oracle` and `/commune` absent
    from the alias table -- must be reported, not silently accepted."""
    repaired = _js_route_resolver(ROUTER)
    assert repaired["/oracle"] == "/arkana", repaired

    stripped = re.sub(
        r'\n\s*"/oracle": "arkana",\n\s*"/commune": "arkana",', "", ROUTER
    )
    assert stripped != ROUTER, "control did not mutate router.ts -- detector unproven"
    assert _js_route_resolver(stripped)["/oracle"] == "/", (
        "the control must reproduce the pre-repair fall-through to home"
    )
    assert _js_route_resolver(stripped)["/commune"] == "/"


# ---------------------------------------------------------------------------
# Legacy alias namespace: a sub-path resolves into the aliased surface
# ---------------------------------------------------------------------------


def test_alias_sub_paths_resolve_into_the_target_surface():
    """A legacy hub sub-path must land on the aliased surface, carrying the
    sub-path as its section -- not fall through to `home`.

    The archived hub declared `/nexus/ims`, `/nexus/grove`, `/nexus/larder` and
    `/nexus/distribution` (`…/public_prism/src/App.tsx:71-72`). While the alias
    table matched the exact string `/nexus` only, every one of them resolved to
    `home` and the shared link was silently discarded. The section is carried, not
    flattened: the target surface renders its own honest state for a lens it does
    not implement (NovaNet renders `NotYetWired`), which is what "restore the
    link" means -- it makes no claim the legacy sub-view's backend is serviceable.
    """
    resolved = _js_route_resolver(ROUTER)
    for legacy in ("/nexus/ims", "/nexus/grove", "/nexus/larder", "/nexus/distribution"):
        assert resolved[legacy] == f"/novanet{legacy.removeprefix('/nexus')}", (
            f"{legacy} must resolve into the novanet surface, got {resolved[legacy]!r}"
        )
    # A remainder deeper than one segment has no canonical address-bar form: a
    # declared surface accepts a section only at `<surface>/<one segment>`
    # (`SECTION_PATTERN`), so the alias resolves to the surface with no section
    # rather than emitting a path the router cannot read back (see
    # `test_the_alias_branch_emits_only_paths_the_router_reads_back`).
    assert resolved["/nexus/a/b"] == "/novanet", resolved
    # The alias branch must not swallow a declared surface's own section.
    assert resolved["/novanet/ims"] == "/novanet/ims", resolved
    # And the exact alias roots are unchanged.
    assert resolved["/nexus"] == "/novanet", resolved
    assert resolved["/oracle"] == "/arkana", resolved


def test_detector_flags_a_router_that_matches_only_the_alias_root():
    """Negative control: the pre-repair shape -- the alias table consulted with
    the full path instead of its first segment -- must reproduce the measured
    fall-through to `home`, so the guard above is not trivially true."""
    stale = ROUTER.replace(
        'const alias = PATH_ALIASES[`/${segments[0] ?? ""}`];',
        "const alias = PATH_ALIASES[path];",
    )
    assert stale != ROUTER, "control did not mutate router.ts -- detector unproven"
    resolved = _js_route_resolver(stale)
    assert resolved["/nexus/ims"] == "/", (
        "the control must reproduce the measured pre-repair fall-through to home"
    )
    assert resolved["/nexus/grove"] == "/", resolved
    assert resolved["/nexus"] == "/novanet", resolved


def test_the_alias_branch_emits_only_paths_the_router_reads_back():
    """Every path the alias branch returns must be one `resolvePath` reads back
    unchanged, or the normalisation-on-load rewrites the shared link.

    A two-segment remainder (`/nexus/a/b`) is the case: the aliased surface
    resolved it but its canonical path `/novanet/a/b` is not a `<surface>/<one
    segment>` section, so re-reading it fell through to `home` and the
    address-bar normalisation rewrote the link to `/` -- the silent discard this
    slice exists to prevent, restored through a second door.
    """
    assert _reread_canonical_paths(ROUTER) == [], (
        "the router emits a canonical path it does not read back unchanged"
    )


def test_detector_flags_a_canonical_path_the_router_does_not_read_back():
    """Negative control: the pre-repair shape -- the remainder joined at any depth
    -- must reproduce a non-idempotent canonical path, so the guard above is not
    trivially true."""
    stale = ROUTER.replace(
        'const section = segments.length === 2 && base !== "/" ? segments[1] : undefined;',
        'const section = segments.length > 1 ? segments.slice(1).join("/") : undefined;',
    )
    assert stale != ROUTER, "control did not mutate router.ts -- detector unproven"
    offenders = _reread_canonical_paths(stale)
    assert ("/nexus/a/b", "/novanet/a/b", "/") in offenders, offenders


def test_detector_flags_a_protocol_relative_path_from_the_alias_branch():
    """Negative control: the pre-repair shape that emits `//<segment>` for a
    section on the *root* surface must be reported.

    `home` is declared at `/`, so the old `${base}/${section}` join emitted
    ``//x`` for `/home/x`. That is not a path: a browser reads a leading `//` as
    the start of an authority, so `//x` resolves to host ``x``. The read-back
    guard missed it because every alias it probed belonged to a non-root surface;
    the probe list is now derived from `PATH_ALIASES` so this shape cannot escape
    again. This control feeds the detector the exact pre-repair join and asserts
    the offender is reported.
    """
    stale = ROUTER.replace(
        "return { surface: alias, section, path: routeForSurface(alias, section) };",
        "return { surface: alias, section, path: section ? `${base}/${section}` : base };",
    ).replace(
        "const section = segments.length === 2 && base !== \"/\" ? segments[1] : undefined;",
        "const section = segments.length === 2 ? segments[1] : undefined;",
    )
    assert stale != ROUTER, "control did not mutate router.ts -- detector unproven"
    offenders = _reread_canonical_paths(stale)
    assert ("/home/x", "//x", "/") in offenders, offenders


def test_detector_flags_an_alias_to_an_undeclared_surface():
    """Negative control: an alias pointing at a surface nobody declared is dead
    routing and must be reported."""
    broken = ROUTER.replace('"/nexus": "novanet"', '"/nexus": "retired-hub"')
    assert broken != ROUTER, "control did not mutate router.ts -- the detector is unproven"
    defects = _alias_defects(broken, SURFACES)
    assert any("undeclared surface" in d for d in defects), defects


def test_detector_flags_an_alias_that_shadows_a_canonical_path():
    """Negative control: an alias whose key is also a declared surface path would
    create the duplicate route §5.1 forbids."""
    shadowing = SURFACES.replace('path: "/arkana"', 'path: "/nexus"', 1)
    assert shadowing != SURFACES, "control did not mutate surfaces.ts -- the detector is unproven"
    defects = _alias_defects(ROUTER, shadowing)
    assert any("collides with the canonical path" in d for d in defects), defects


def _lens_aliases(text: str) -> dict[str, tuple[str, str]]:
    """The ``LENS_ALIASES`` map: legacy inbound path -> (SurfaceId, section).

    A lens alias cannot live in ``PATH_ALIASES`` (that maps a path to a *surface*),
    so it gets its own table and its own parser. The value is an object literal, so
    a plain `"k": "v"` scan would read the nested keys as aliases; the parser
    matches the whole object instead.
    """
    block = re.search(r"LENS_ALIASES[^=]*=\s*\{(.*?)\n\};", text, re.DOTALL)
    assert block, "router.ts declares no LENS_ALIASES map"
    return {
        path: (surface, section)
        for path, surface, section in re.findall(
            r'"([^"]+)"\s*:\s*\{\s*surface:\s*"([^"]+)"\s*,\s*section:\s*"([^"]+)"\s*\}',
            block.group(1),
        )
    }


def _surface_page_modules(app_text: str) -> dict[str, str]:
    """``surface id -> page module`` from the composition root's switch.

    Derived from ``App.tsx`` rather than restated, so a surface added to the switch
    is judged by the lens check without a second hand-maintained mapping.
    """
    return dict(
        re.findall(r'case\s+"([^"]+)":\s*return\s+<(\w+)', app_text)
    )


def _declared_lenses(surface: str, app_text: str) -> set[str]:
    """The lens ids the page module composed for ``surface`` declares.

    A surface with no page module, or whose page declares no ``LENSES`` array,
    renders no lens at all: it has no ``LENS_IDS`` branch, so *any* section is
    silently ignored.
    """
    module = _surface_page_modules(app_text).get(surface)
    if not module:
        return set()
    page = SRC / "pages" / f"{module}.tsx"
    if not page.exists():
        return set()
    block = re.search(r"const LENSES = \[(.*?)\];", page.read_text(encoding="utf-8"), re.DOTALL)
    return set(re.findall(r'id: "([^"]+)"', block.group(1))) if block else set()


def _section_routing_defects(app_text: str) -> list[str]:
    """Surfaces that declare lenses but are composed without the route's section.

    A surface whose page renders a ``LENSES`` strip is addressed by a second
    path segment, and the resolver hands that segment to the page through the
    ``section`` prop. A surface composed without it is the same silent-loss
    class the lens-alias check catches from the other direction: the alias
    resolves correctly, and the page then discards the section and renders its
    default lens -- so ``/solariun/weaver`` shows ``projects``.

    TypeScript cannot see this. ``section`` is optional on every page, so
    dropping ``section={route.section}`` compiles; only a source-level binding
    catches it.
    """
    defects: list[str] = []
    for surface, module in sorted(_surface_page_modules(app_text).items()):
        if not _declared_lenses(surface, app_text):
            continue
        composition = re.search(
            rf'case\s+"{re.escape(surface)}":\s*return\s+<{module}\b([^>]*)>',
            app_text,
        )
        if composition and "section={route.section}" not in composition.group(1):
            defects.append(
                f"surface {surface!r} declares lenses but is composed without "
                f"`section={{route.section}}`, so every section of it is discarded"
            )
    return defects


def _lens_alias_defects(router_text: str, surfaces_text: str, app_text: str) -> list[str]:
    """Reasons a declared lens alias would be wrong. Empty == every one is sound.

    A lens alias has the same two preconditions as a surface alias (the target
    surface must be declared, the path must not shadow a canonical route), plus a
    third that is unique to it: the section must name a lens the target surface
    actually renders, or the resolver sends the link to the surface's "not a lens"
    state -- the same silent-loss class in a new shape.

    The third precondition is decided against the target surface's **declared**
    lens set, not against the surface-id list. Testing membership in ``SurfaceId``
    only rejects a section that is some *other surface's* id; a section that is
    neither a surface nor a lens (``codex`` misspelled, or a lens renamed in the
    page) is a wrong destination too, and the surface-id check cannot see it.
    """
    aliases = _lens_aliases(router_text)
    ids = set(_declared_surface_ids(surfaces_text))
    paths = set(_declared_paths(surfaces_text))
    defects = []
    for path, (surface, section) in sorted(aliases.items()):
        if surface not in ids:
            defects.append(f"lens alias {path!r} targets undeclared surface {surface!r}")
        if path in paths:
            defects.append(
                f"lens alias {path!r} collides with the canonical path of a declared "
                f"surface -- an alias must not duplicate a real route"
            )
        if section in ids:
            defects.append(
                f"lens alias {path!r} names {section!r} as a section, but that is a "
                f"surface id, not a lens"
            )
        elif section and section not in _declared_lenses(surface, app_text):
            defects.append(
                f"lens alias {path!r} names {section!r} as a section of {surface!r}, "
                f"but that surface renders no such lens"
            )
    return defects


def test_legacy_lens_routes_resolve_to_the_lens_they_addressed():
    """`/encyclopedia` and `/spiral-codex` must reach NovaNet's `codex` lens.

    The archived Prism routed both to `NexusSpiralCodex`, which the console
    expresses as the NovaNet `codex` lens; before this they fell through
    `resolvePath` to `home`, so a real deep link was silently discarded. The
    assertion is on the *whole* route -- surface **and** section -- because
    resolving to `novanet` without the lens is the right surface showing the wrong
    view, which is what a `PATH_ALIASES` entry would have produced.
    """
    assert _lens_aliases(ROUTER), (
        "no lens alias declared -- if /encyclopedia support was removed, delete this "
        "guard deliberately rather than letting it pass vacuously"
    )
    assert _lens_alias_defects(ROUTER, SURFACES, APP) == []
    for legacy in ("/encyclopedia", "/spiral-codex"):
        assert legacy not in _path_aliases(ROUTER), (
            f"{legacy} addresses a lens, not a surface -- it must not be a PATH_ALIASES entry"
        )
        assert legacy not in _declared_paths(SURFACES), (
            f"{legacy} is an alias, not a second surface"
        )
    assert _lens_aliases(ROUTER) == {
        "/encyclopedia": ("novanet", "codex"),
        "/spiral-codex": ("novanet", "codex"),
    }


def test_lens_alias_round_trips_through_the_surface_route_helper():
    """The path a lens alias emits must be the one `routeForSurface` produces.

    `useRouter` writes the canonical path to the address bar on load, so a lens
    alias that built its path by concatenation could emit a form the resolver does
    not read back -- reintroducing the silent rewrite this slice prevents. Executed
    in Node against the real module rather than pinned as text.
    """
    assert _reread_canonical_paths(ROUTER) == [], (
        "the router emits a canonical path it does not read back unchanged"
    )
    resolved = _js_route_resolver(ROUTER)
    for legacy in ("/encyclopedia", "/spiral-codex"):
        assert resolved[legacy] == "/novanet/codex", resolved
    # A trailing slash normalises the same way every other alias does.
    assert resolved["/encyclopedia/"] == "/novanet/codex", resolved


def test_detector_flags_a_lens_alias_that_loses_the_lens():
    """Negative control: the shape a naive `PATH_ALIASES` entry would produce --
    the right surface, no lens -- must be reported by the round-trip assertion.

    This is the defect FU-1 explicitly forbids ("that would resolve /encyclopedia
    to NovaNet *without* selecting the codex lens, i.e. to the wrong view of the
    right surface"). The control mutates the real table to that shape.
    """
    assert _js_route_resolver(ROUTER)["/encyclopedia"] == "/novanet/codex"
    stale = ROUTER.replace(
        '"/encyclopedia": { surface: "novanet", section: "codex" },',
        '"/encyclopedia": { surface: "novanet", section: "" },',
    )
    assert stale != ROUTER, "control did not mutate router.ts -- detector unproven"
    assert _js_route_resolver(stale)["/encyclopedia"] == "/novanet", (
        "the control must reproduce the lens-losing shape"
    )


def test_detector_flags_a_lens_alias_naming_a_surface_as_a_section():
    """Negative control: a section that is actually a surface id is a wrong
    destination and must be reported, so the soundness detector is not vacuous."""
    broken = ROUTER.replace('section: "codex" }', 'section: "solariun" }', 1)
    assert broken != ROUTER, "control did not mutate router.ts -- detector unproven"
    defects = _lens_alias_defects(broken, SURFACES, APP)
    assert any("not a lens" in d for d in defects), defects


def test_an_unknown_legacy_path_still_falls_through_to_home():
    """Control: the lens-alias branch must not become a catch-all.

    `/encyclopedia/x` is not a route the archive declared (its table holds exact
    paths, no sub-paths), and `/invented` was never a path at all. Both must still
    land on `home` rather than being absorbed by the new branch.
    """
    resolved = _js_route_resolver(ROUTER)
    assert resolved["/invented"] == "/", resolved
    assert resolved["/encyclopedia/x"] == "/", resolved
    assert resolved["/spiral-codex/a/b"] == "/", resolved


def test_detector_flags_a_lens_alias_to_an_undeclared_surface():
    """Negative control: a lens alias pointing at a surface nobody declared is dead
    routing and must be reported."""
    broken = ROUTER.replace(
        '{ surface: "novanet", section: "codex" }',
        '{ surface: "retired-hub", section: "codex" }',
        1,
    )
    assert broken != ROUTER, "control did not mutate router.ts -- detector unproven"
    defects = _lens_alias_defects(broken, SURFACES, APP)
    assert any("undeclared surface" in d for d in defects), defects


def test_the_lens_check_is_decided_against_declared_lenses_not_surface_ids():
    """The section precondition must be decided against the target surface's
    *declared lens set*.

    Both checks reject `solariun` as a section of `novanet`, so a detector that only
    tested membership in `SurfaceId` looks correct on that input. The difference is
    a section that is neither a surface nor a lens: it reaches the page's
    "not a lens" branch and silently discards the deep link, yet it is invisible to
    a surface-id check.
    """
    assert _lens_alias_defects(ROUTER, SURFACES, APP) == []
    # The declared set is derived from the composed page module, not restated.
    assert _declared_lenses("novanet", APP) == {"field", "echoes", "codex", "hub"}
    # ARK-UI-UNIFICATION-002 reconciled the archived Solariun vocabulary into the
    # surface: `overview` (the Home cockpit), `engineering-lab` and `field` (the
    # archived `opportunity-radar` lens) join the four the console already declared.
    assert _declared_lenses("solariun", APP) == {
        "overview",
        "projects",
        "knowledge",
        "memory",
        "weaver",
        "engineering-lab",
        "field",
    }
    # A surface with no lens strip declares none: any section is discarded.
    assert _declared_lenses("home", APP) == set()


def test_detector_flags_a_lens_alias_naming_a_section_the_surface_does_not_render():
    """Negative control: the pre-fix shape. A section that is neither a surface id
    nor a declared lens is a wrong destination, and the surface-id check alone is
    silent on it -- so the control proves the declared-lens check is load-bearing."""
    broken = ROUTER.replace('section: "codex" }', 'section: "encyclopedia" }', 1)
    assert broken != ROUTER, "control did not mutate router.ts -- detector unproven"
    # The section is not a surface id, so the weaker check cannot see it.
    assert "encyclopedia" not in set(_declared_surface_ids(SURFACES))
    defects = _lens_alias_defects(broken, SURFACES, APP)
    assert any("renders no such lens" in d for d in defects), defects
    # And the defect is real, not merely reported: the link lands on the
    # surface's "not a lens" state instead of the codex lens.
    assert _js_route_resolver(broken)["/encyclopedia"] == "/novanet/encyclopedia"


def test_every_surface_that_declares_lenses_receives_the_route_section():
    """A declared lens set is only reachable if the page is handed the section.

    The lens-alias check proves a section *resolves*; this proves the resolved
    section *arrives*. Both are needed: an alias can resolve to
    `/solariun/weaver` while the composition drops the segment, and the user then
    sees the surface's default lens. Measured on `main` @ `327187d2` by dropping
    the prop from `App.tsx`: the whole shell suite stayed green (47 passed) and so
    did the derived console-contract domain -- TypeScript accepts it because
    ``section`` is optional.
    """
    assert _section_routing_defects(APP) == [], _section_routing_defects(APP)
    # The surfaces with a lens strip are the domain, derived from their own pages.
    assert {s for s in _surface_page_modules(APP) if _declared_lenses(s, APP)} == {
        "novanet",
        "solariun",
        "solspire",
    }


def test_detector_flags_a_lens_surface_composed_without_the_section():
    """Negative control: the exact pre-repair shape must be reported.

    The mutation is the one TypeScript cannot reject -- the ``section`` prop is
    removed while ``onNavigate`` stays, so the composition still compiles.
    """
    dropped = APP.replace(
        "<SolariunPage section={route.section} onNavigate={navigate} />",
        "<SolariunPage onNavigate={navigate} />",
        1,
    )
    assert dropped != APP, "control did not mutate App.tsx -- detector unproven"
    defects = _section_routing_defects(dropped)
    assert any("solariun" in d and "section={route.section}" in d for d in defects), defects
    # The live input is not reported: the detector is not unconditionally true.
    assert _section_routing_defects(APP) == []


def test_the_section_routing_check_is_not_a_restated_surface_list():
    """The domain is derived, so a surface nobody enumerated is still judged.

    A detector carrying a hand-written list of three surface ids looks identical
    on the live tree. Appending a *new* surface that composes a lens-declaring
    page without the section must be reported without editing the detector -- and
    a surface whose page declares no lens strip must stay outside the domain.
    """
    synthetic = APP + '\n        case "solariun-twin":\n          return <SolariunPage onNavigate={navigate} />;\n'
    assert "solariun-twin" not in APP, "control premise: the surface is new"
    defects = _section_routing_defects(synthetic)
    assert any("solariun-twin" in d for d in defects), defects
    # A page with no lens strip is not in the domain: any section is discarded by
    # the resolver itself, so the composition has nothing to forward.
    assert _declared_lenses("home", APP) == set()
    assert not any("home" in d for d in _section_routing_defects(APP))


# ---------------------------------------------------------------------------
# No hardcoded deployment origin (directive §5.5)
# ---------------------------------------------------------------------------


def test_no_absolute_deployment_origin_in_console_source():
    """``apiConfig.ts`` resolves the API base at runtime; an absolute origin in
    source is a hardcoded fallback hostname / second API base."""
    offenders = _hardcoded_origins(_ts_sources())
    assert offenders == [], f"hardcoded deployment origin(s) in {[n for n, _ in offenders]}"
    assert "resolveBase" in APPCONFIG_PATH.read_text(encoding="utf-8"), (
        "apiConfig.ts must resolve the API base rather than embed it"
    )


# ---------------------------------------------------------------------------
# No page-local colour literals (directive §4 Slice A)
# ---------------------------------------------------------------------------


def test_design_tokens_are_not_bypassed_by_page_local_hex_literals():
    offenders = _hex_colour_literals(_ts_sources())
    assert offenders == [], f"hex colour literal(s) in {[n for n, _ in offenders]}"
    tailwind = TAILWIND_PATH.read_text(encoding="utf-8")
    for token in ("ink", "panel", "line", "gold", "emerald", "azure", "violet"):
        assert re.search(rf"\b{token}:", tailwind), f"tailwind token '{token}' is missing"
    index_css = INDEX_CSS_PATH.read_text(encoding="utf-8")
    # The shared field keeps its palette in index.css: the ink background and the
    # single aurora layer every surface sits on.
    assert "#080a11" in index_css.lower(), "index.css must carry the ink background token"
    assert ".aurora-bg" in index_css, "the single shared aurora field is defined in index.css"


# ---------------------------------------------------------------------------
# Negative controls — each detector must flag the defect it claims to detect.
# ---------------------------------------------------------------------------


def test_detector_flags_a_second_navigation_owner():
    """A second component with its own NAV list is exactly the defect. Feed the
    detector the real shell plus a synthetic second owner.

    The control calls the same :func:`_navigation_owners` the live assertion uses,
    so it can actually fail: the previous version restated the comprehension and
    passed even when the live detector's marker was renamed (measured — the live
    test reddened, this one stayed green). A control that cannot fail is not a
    control.
    """
    sources = {
        str(SHELL_PATH.relative_to(ROOT)): SHELL_PATH.read_text(encoding="utf-8"),
        "src/components/GhostNav.tsx": "const NAV_SURFACES = [];",
    }
    owners = _navigation_owners(sources)
    assert owners == [
        "src/components/GhostNav.tsx",
        str(SHELL_PATH.relative_to(ROOT)),
    ], owners
    # The live tree has exactly one owner, so the detector is not trivially true.
    assert _navigation_owners(_ts_sources()) == [str(SHELL_PATH.relative_to(ROOT))]


def test_detector_flags_a_hardcoded_origin():
    """The pre-repair form of a hardcoded API base must be reported."""
    stale = {'src/lib/apiConfig.ts': 'const FALLBACK = "https://arkadia-ten.vercel.app";'}
    assert [n for n, _ in _hardcoded_origins(stale)] == ["src/lib/apiConfig.ts"]
    # A relative import carries no scheme and must NOT be flagged.
    clean = {'src/lib/x.ts': 'import { API_BASE } from "./apiConfig";'}
    assert _hardcoded_origins(clean) == []


def test_detector_flags_a_page_local_hex_literal():
    """A page-local hex is the styling drift Slice A removes."""
    stale = {'src/pages/X.tsx': '<span style={{ color: "#00D4AA" }} />'}
    assert [n for n, _ in _hex_colour_literals(stale)] == ["src/pages/X.tsx"]
    clean = {'src/pages/X.tsx': '<span className="text-emerald" />'}
    assert _hex_colour_literals(clean) == []
    # Issue references in comments are not CSS colours; keep the detector precise.
    comments_only = {'src/pages/X.tsx': '// Related PR #493\\nconst label = "Solariun";'}
    assert _hex_colour_literals(comments_only) == []
    # The same references in *body copy* are not colours either. Both are
    # `#<digits>` and indistinguishable from a 3-digit hex by pattern alone, so
    # they are excluded by context — `PR #294` is an issue citation and `&#123;`
    # is the HTML entity for `{` in JSX text.
    literal_refs = {
        'src/pages/X.tsx': 'const note = "repaired by PR #294";'
        ' const brace = "approvals/&#123;id&#125;/approve";'
    }
    assert _hex_colour_literals(literal_refs) == []
    # ...and a real colour standing beside them is still caught, so the exclusion
    # above cannot be used to smuggle a page-local literal through.
    mixed = {
        'src/pages/X.tsx': 'const note = "repaired by PR #294";'
        ' const style = { color: "#0A0B12" };'
    }
    assert [n for n, _ in _hex_colour_literals(mixed)] == ["src/pages/X.tsx"]


def test_detector_flags_a_declared_surface_with_no_composition_case():
    """A declared surface missing from the switch renders the default page. The
    detector must see the gap, and stay silent when the case is present."""
    surfaces = 'export type SurfaceId =\n  | "home"\n  | "ghost";\n'
    app_missing = 'switch (route.surface) {\n  case "home":\n    return <HomePage />;\n}'
    app_present = 'switch (route.surface) {\n  case "home":\n    return <HomePage />;\n  case "ghost":\n    return <GhostPage />;\n}'
    declared = set(_declared_surface_ids(surfaces))
    assert declared == {"home", "ghost"}
    assert declared - _composition_root_surface_ids(app_missing) == {"ghost"}
    assert declared - _composition_root_surface_ids(app_present) == set()


def test_detector_does_not_count_a_commented_out_case_as_composed():
    """A commented-out ``case`` is not a dispatch. The detector reads code, so a
    surface whose only "case" is a comment is reported missing, and the same
    line uncommented clears it."""
    surfaces = 'export type SurfaceId =\n  | "home"\n  | "workspace";\n'
    commented = (
        "switch (route.surface) {\n"
        '  case "home":\n'
        "    return <HomePage />;\n"
        '  // case "workspace":\n'
        "    return <WorkspacePage />;\n"
        "}"
    )
    uncommented = commented.replace('  // case "workspace":', '  case "workspace":')
    declared = set(_declared_surface_ids(surfaces))
    assert declared == {"home", "workspace"}
    # Pre-repair the commented form reads as composed; the guard is blind to it.
    assert declared - _composition_root_surface_ids(commented) == {"workspace"}
    assert declared - _composition_root_surface_ids(uncommented) == set()


def test_detector_reads_only_the_route_surface_switch():
    """A case in a *different* switch is not a surface dispatch. Only the
    ``route.surface`` switch composes surfaces, so a case parked in another
    switch must not mask a real gap."""
    surfaces = 'export type SurfaceId =\n  | "home"\n  | "ghost";\n'
    decoy = (
        "function other() {\n"
        '  switch (kind) {\n    case "ghost":\n      return 1;\n  }\n'
        "}\n"
        "switch (route.surface) {\n"
        '  case "home":\n    return <HomePage />;\n'
        "}"
    )
    declared = set(_declared_surface_ids(surfaces))
    assert declared - _composition_root_surface_ids(decoy) == {"ghost"}


def test_composition_root_detector_agrees_with_the_live_app():
    """Bind the detector to the real composition root: every declared surface is
    composed there, and the detector sees a non-empty domain (so a detector that
    matched nothing could not pass this assertion by accident)."""
    declared = set(_declared_surface_ids(SURFACES))
    composed = _composition_root_surface_ids(APP)
    assert composed, "the live detector found no composed surface -- vacuous"
    assert declared == composed, (
        f"declared={sorted(declared)} composed={sorted(composed)}; the composition "
        f"root and the surface registry disagree"
    )


# ---------------------------------------------------------------------------
# No decorative controls (directive §4 Slice A)
# ---------------------------------------------------------------------------


def test_no_lens_control_is_decorative():
    """A lens the user can see must be operable. On `75bbd859` the NovaNet lens
    strip rendered ``<span data-testid="novanet-lens-…">`` pills with no
    ``onClick`` — the decorative control §4 forbids, which reads as navigation
    and does nothing."""
    defects = _decorative_lens_controls(_ts_sources())
    assert defects == [], f"decorative lens control(s): {defects}"


def test_the_lens_strip_is_declared_once():
    """One control per surface. A second lens strip in a page would be a second
    sub-view model — the same class as a second navigation owner."""
    owners = _lens_testid_owners(_ts_sources())
    assert owners == ["web/arkadia_console/src/components/SurfaceLenses.tsx"], (
        f"the lens strip must be declared only in SurfaceLenses.tsx; found {owners}"
    )


def test_detector_flags_a_second_lens_strip_owner():
    """Control: ``test_the_lens_strip_is_declared_once`` asserts a one-element list,
    so a detector that returns that element without reading its input satisfies it.
    Hold ``_lens_testid_owners`` to both polarities instead: a second file declaring
    a per-lens testid must be reported, the strip *container* must not be (its
    ``${surface}-lenses`` testid is not per-lens), and an empty tree must yield no
    owner."""
    second_strip = {
        "src/components/SurfaceLenses.tsx": (
            '<button\n  type="button"\n  onClick={() => onNavigate(surface, l.id)}\n'
            '  data-testid={`surface-lens-${l.id}`}\n>\n  {l.label}\n</button>'
        ),
        "src/pages/X.tsx": (
            '<button\n  type="button"\n  onClick={() => onNavigate(surface, l.id)}\n'
            '  data-testid={`novanet-lens-${l.id}`}\n>\n  {l.label}\n</button>'
        ),
    }
    assert _lens_testid_owners(second_strip) == [
        "src/components/SurfaceLenses.tsx",
        "src/pages/X.tsx",
    ], "a second lens strip must be reported as a second owner"

    container_only = {
        "src/components/SurfaceLenses.tsx": (
            '<div\n  className="flex gap-2"\n  data-testid={`${surface}-lenses`}\n>\n'
            "  {lenses}\n</div>"
        )
    }
    assert _lens_testid_owners(container_only) == [], (
        "the lens strip container is not a per-lens control and must not own the strip"
    )
    assert _lens_testid_owners({}) == [], "an empty tree declares no lens strip"


def test_every_lens_control_navigates_through_the_shared_router():
    """A lens is real navigation, not local state: it must call ``onNavigate``,
    which the composition root binds to the shared router's ``navigate``."""
    lenses = (SRC / "components" / "SurfaceLenses.tsx").read_text(encoding="utf-8")
    assert "onNavigate(surface, l.id)" in lenses, (
        "a lens must navigate to its own section through the shared router"
    )
    assert re.search(r"case \"novanet\":\s*\n\s*return <NovaNetPage[^>]*onNavigate=\{navigate\}", APP), (
        "App.tsx must bind the NovaNet surface's onNavigate to the router's navigate"
    )


def test_detector_flags_a_decorative_lens_control():
    """Negative control: the exact pre-repair shape (a span with a per-lens
    testid) must be reported, and the repaired button must not be."""
    stale = {
        "src/pages/X.tsx": (
            '<span\n  key={l.id}\n  data-testid={`novanet-lens-${l.id}`}\n'
            '  className="rounded px-3 py-1"\n>\n  {l.label}\n</span>'
        )
    }
    defects = _decorative_lens_controls(stale)
    assert len(defects) == 1 and "span" in defects[0], defects
    repaired = {
        "src/components/SurfaceLenses.tsx": (
            '<button\n  type="button"\n  onClick={() => onNavigate(surface, l.id)}\n'
            '  data-testid={`surface-lens-${l.id}`}\n>\n  {l.label}\n</button>'
        )
    }
    assert _decorative_lens_controls(repaired) == [], "a navigable lens must not be flagged"


def test_detector_reads_the_whole_tag_when_a_handler_contains_an_arrow():
    """The pre-repair shape with an inline ``=>`` handler is the harder case: a
    naive ``<[^>]*>`` match stops at the ``=>`` and cannot see the ``onClick``.
    The scanner must read the whole opening tag."""
    live = {
        "src/components/SurfaceLenses.tsx": (
            '<button\n  key={l.id}\n  type="button"\n'
            '  onClick={() => onNavigate(surface, l.id)}\n'
            '  data-testid={`surface-lens-${l.id}`}\n'
            '  className={section === l.id ? "bg-white/5 text-azure" : "text-white/40"}\n>\n'
            "  {l.label}\n</button>"
        )
    }
    tags = _elements_carrying_testid(live["src/components/SurfaceLenses.tsx"])
    assert len(tags) == 1, tags
    tag_name, tag_text = tags[0]
    assert tag_name == "button" and "onClick" in tag_text
    assert _decorative_lens_controls(live) == []


# ---------------------------------------------------------------------------
# Keyboard reachability of the shared shell (directive §4 Slice A, §9)
# ---------------------------------------------------------------------------


def test_shell_is_keyboard_reachable_through_a_skip_link():
    """A persistent navigation block precedes every surface, so a keyboard user
    must be able to jump past it. The skip link must target a real, focusable
    content landmark — a link to a missing or unfocusable target is decorative.
    """
    assert _keyboard_landmark_defects(SHELL) == [], _keyboard_landmark_defects(SHELL)
    # The skip link must be hidden until focused, not permanently visible or
    # permanently hidden (either would make it unusable or noisy).
    tag = _skip_link_tag(SHELL)
    assert "sr-only" in tag and "focus:not-sr-only" in tag, tag


def test_route_change_moves_focus_to_the_content_landmark():
    """A navigation moves the app to a new surface; focus must follow it, or a
    screen-reader/keyboard user stays parked in the nav of the surface they left.
    """
    assert _focus_bound_to_route(SHELL), (
        "Shell.tsx must focus the content landmark in a useEffect keyed on the "
        "current surface (the route change), not leave focus on the old surface"
    )


def test_detector_flags_a_skip_link_with_no_target_landmark():
    """Negative control: the exact pre-repair shape — a skip link whose target
    id does not exist in the shell — must be reported."""
    stale = SHELL.replace('id="main-content"', 'id="somewhere-else"')
    assert stale != SHELL, "control did not mutate Shell.tsx -- detector unproven"
    assert any("no content landmark" in d for d in _keyboard_landmark_defects(stale)), (
        _keyboard_landmark_defects(stale)
    )


def test_detector_flags_a_skip_link_pointing_at_the_wrong_target():
    """Negative control: a skip link that exists but points somewhere other than
    the focusable landmark is not a skip link."""
    stale = SHELL.replace('href="#main-content"', 'href="#content"')
    assert stale != SHELL, "control did not mutate Shell.tsx -- detector unproven"
    assert any("does not target" in d for d in _keyboard_landmark_defects(stale)), (
        _keyboard_landmark_defects(stale)
    )


def test_detector_flags_an_unfocusable_content_landmark():
    """Negative control: dropping ``tabIndex`` leaves the landmark unfocusable;
    the hash change would not move keyboard focus, so this must be reported."""
    stale = re.sub(r"\n\s*tabIndex=\{-1\}\n", "\n", SHELL, count=1)
    assert stale != SHELL, "control did not mutate Shell.tsx -- detector unproven"
    assert any("not focusable" in d for d in _keyboard_landmark_defects(stale)), (
        _keyboard_landmark_defects(stale)
    )


def test_detector_flags_focus_that_is_not_bound_to_the_route():
    """Negative control: a ``focus()`` call that does not re-run per surface is
    the defect — it focuses once and never follows later navigation."""
    stale = SHELL.replace("}, [current]);", "}, []);")
    assert stale != SHELL, "control did not mutate Shell.tsx -- detector unproven"
    assert not _focus_bound_to_route(stale)



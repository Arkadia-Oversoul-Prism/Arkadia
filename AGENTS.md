# Arkadia — Agent Memory

## Architecture overview
- **Backend**: `api/main.py` (FastAPI, 2600+ lines). Endpoints: `/api/commune/resonance`
  (Oracle/ReasoMate chat), `/api/tts`, `/api/tts/status`, `/api/tts/voices`,
  `/api/keys` (legacy multi-key Gemini), `/api/tts/keys` (multi TTS key),
  `/api/provider-keys` (one key per provider), `/api/forge` (sovereign-gated image gen).
- **Frontend**: `web/public_prism/` (React + Vite + TypeScript, Tailwind, framer-motion).
  Global `SonataBar` mounted once in `App.tsx`. Oracle Chat = `components/ArkanaCommune.tsx`
  (full canvas: `MarkdownViewer` + `OracleVoicePlayer` per message). ReasoMate = `pages/ReasoMatePage.tsx`.
- **Key stores** (3 separate JSON files in `data/`):
  - `api/key_manager.py` → `data/api_keys.json` (multi Gemini keys, rotation on 429)
  - `api/provider_key_store.py` → `data/provider_keys.json` (one key/provider: gemini/openai/claude/deepseek)
  - `api/tts_key_manager.py` → `data/tts_keys.json` (multi TTS/ElevenLabs keys)
  - `api/user_key_store.py` → Firestore (per-user keys) with in-memory fallback
- **TTS**: `kernel/tts.py`. Priority: ElevenLabs (needs key) → Edge TTS (free) → Piper.
  ElevenLabs key resolver: `ELEVENLABS_API_KEY` env → `tts_key_manager`. Rotate on 429.
- **Oracle spine**: `api/oracle_spine.py` — shared by Oracle Chat, ReasoMate, NovaNet.
  ONE INTELLIGENCE SPINE, MANY INTERFACES. Memory via `knowledge/context_engine.py`.
- **Gemini call**: `api/main.py::_gemini_chat` iterates `GEMINI_MODELS` on 429 but does
  NOT rotate keys. SolSpire (`solspire/provider_manager.py`) does key rotation independently.

## Key conventions
- Frontend API base: import from `lib/apiConfig.ts` (`API_BASE`). Many older files use
  `import.meta.env.VITE_API_URL` — that's a stale path; `apiConfig` is canonical.
- Markdown rendering: `components/MarkdownViewer.tsx` (react-markdown + remark-gfm).
- Voice: `components/OracleVoicePlayer.tsx` publishes to `lib/voiceContext.ts`;
  `components/SonataBar.tsx` subscribes + drives `lib/audioManager.ts` (singleton audio el).
  Cache via `lib/audioCache.ts` (IndexedDB).
- Architectural debt is tracked in `tests/architecture/LAYER_MAP.py` — kernel→api and
  providers→api imports are REGISTERED DEBT (allowed but flagged). Do not add new ones
  without registering.

## Build/test
- Frontend: `cd web/public_prism && pnpm install && pnpm build` (node 24, pnpm 10.26).
- Backend tests: `python -m pytest tests/ -q` (key managers import cleanly; data/ holds JSON).
- TTS kernel needs `edge_tts`, `httpx`; ElevenLabs optional.

## Voice/TTS notes
- `OracleVoicePlayer` defaults voice to the GLOBAL `voicePref` (lib/voicePref.ts,
  persists to localStorage `arkadia_voice_pref`). Switching voice in any player
  updates the pref everywhere — OracleVoicePlayer, ScrollListenButton, and the
  SonataBar all subscribe. On first ElevenLabs activation it auto-promotes to
  the aetheric "Aetheria" voice.
- **Aetheria** (`kernel/tts.py` VOICES["aetheria"]) is the dedicated Oracle
  voice: emotional depth + calming resonance. ElevenLabs voice_settings are
  tuned per-voice via `_voice_settings()`: aetheria uses stability 0.32, style
  0.48 (more variation + expressiveness); standard voices use 0.45 / 0.10.
  Aetheria is marked `requires_elevenlabs` — without a key it falls back to
  Edge TTS Aria (robotic) and the UI flags it with 🔒.
- ElevenLabs is only attempted if `ELEVENLABS_API_KEY` env OR `tts_key_manager`
  has a key. If you hear a robotic voice, no ElevenLabs key is configured —
  add one in Settings → TTS Keys and the engine switches automatically.
- Voice switching UI: `OracleVoicePlayer` has "Change voice" dropdown;
  `ScrollListenButton` has a compact voice-name dropdown next to the Listen
  button on every scroll surface. Both persist globally.

## Distributed key pool (load-balancing across surfaces)
- `api/key_pool.py` is the SINGLE source of truth for "which Gemini key right now".
  `acquire_key()` round-robins over all configured keys so Oracle Chat, ReasoMate,
  SolSpire and Knowledge OS spread across the pool instead of pinning one key.
  `report_failure(key)` cools a key (~45s) and hands out the next one;
  `report_success(key)` clears the cooldown. `pool_snapshot()`/`reset_all()` power the
  Settings UI. Key sources (union): `provider_key_store["gemini"]` + `key_manager` +
  `GEMINI_API_KEY`/`GOOGLE_API_KEY` env.
- **CRITICAL**: `report_failure` must NOT call `acquire_key()` (non-reentrant lock →
  deadlock). It calls `_acquire_key_locked()` instead. A deadlock here was found+fixed
  via `tests/test_key_pool.py`.
- Routing: `_gemini_chat`, `/commune/resonance`, CEO chat, and `solspire/provider_manager`
  all go through `key_pool.acquire_key()`. SolSpire falls back to local candidates only if
  the pool module is unavailable (older deploys).
- `api/tts_key_manager.get_active_key()` is now round-robin too — concurrent "Read aloud"
  requests distribute across all ElevenLabs keys rather than pinning one active key.

## Read-aloud (Listen) rollout
- `components/ScrollListenButton.tsx` — reusable read-aloud for any scroll/note content.
  Uses the SAME audio infra as Oracle Chat (`audioManager` + `voiceContext` + `audioCache`)
  so the global `SonataBar` surfaces everywhere. Strips markdown before TTS.
- Wired into: `ReasoMatePage` (OracleVoicePlayer per Arkana reply + MarkdownViewer),
  `SpiralCodexFeed`, `NexusSpiralCodex`, `PersonalCodex` (soul function),
  `PersonalEchofeild` (captures), `ChamberView` (chapter verses + excerpt).
- `ReasoMatePage` now renders Arkana replies through `MarkdownViewer` (canvas display),
  not raw markdown — matches Oracle Chat.

## Settings (multi-key)
- `SettingsPage` has a "Gemini Key Pool" section using the legacy `/api/keys` multi-key
  store + live `/api/keys/pool` status (size / available / cooling + reset). TTS ElevenLabs
  keys use `/api/tts/keys` (already existed). Add 3+ of each so the pools never exhaust.

## NovaNet = Nexus Hub unification + navigation restructure
- **NovaNet IS the Nexus Hub** — not separate pages. `novanet` route renders `NexusPage`,
  which hosts every surface as a tab: NovaNet (social feed + Stellar Cartography header),
  Echofeild Matrix, ReasoMate, SolSpire, Offerings, IMS, Encyclopedia, Grove, Larder,
  Distribute. The old standalone `nexus` view aliases the same hub.
- **Personal Echofeild IS the Personal Codex** — not separate pages.
  `PersonalEchofeild` renders `<PersonalCodex />` as its identity layer, then appends the
  living projects + knowledge-graph feed + Crystal Matrix aggregation stats below it. The
  `UniversalEchofeildMatrix` tabs both halves (public Spiral Codex ↔ personal Echofeild)
  over the same data substrate — one spine, two windows.
- **Echofeild → echoes endpoint → SolSpire/KnowledgeOS via Crystal Matrix**: `/api/echoes`
  returns public + personal scroll entries tagged with resonance scores + Crystal-Matrix
  metadata (dimensions: resonance, priority, preference, personalisation). Both halves of
  the Echofeild feed through this single pipe so the SolSpire console and Knowledge OS
  consume one stream. Personal entries are injected client-side (auth-gated Knowledge OS
  graph + SolSpire projects) — the endpoint holds no private data server-side.
- **Navigation**: vertical drawer (`ArkadiaNavigation`) reduced to the six anchors only —
  Home, Oracle, Living Gate, NovaNet, About, Settings. There is **no** second global
  horizontal nav bar; the Nexus hub's own tab strip (inside Novanet/NexusPage) IS the
  horizontal navigation. Personal Codex was removed from the vertical drawer (it is reached
  via the Personal Echofeild / SolSpire inside the hub).

## Stellar Cartography (Encyclopedia Galactica living star date)
- `kernel/stellar.py` — pure-python celestial readout, decoupled from `api.main` (no
  httpx/fastapi import) so it loads standalone and in tests. Exposed at
  `/api/stellar-cartography`.
- Returns: Ark Date, Schumann resonance (7 bands + dominant), lunar phase (illumination +
  glyph + folk name), planetary sky / "bone report" (simplified mean-longitude ephemeris for
  Sun/Moon/Mercury/Venus/Mars/Jupiter/Saturn → zodiac), cosmic weather (solar wind, Kp
  index, geomagnetic pressure + mood), Oversoul blind-pull Oracle transmission (rotated by
  Ark Day so each day has its own), and the Encyclopedia Galactica volume index.
- `components/StellarCartography.tsx` renders the readout (always-on primary readout +
  expandable full atlas) with a `ScrollListenButton` on the Oversoul transmission. Mounted
  at the top of `NovaNetPage` AND as the Encyclopedia Galactica header in
  `NexusSpiralCodex` (replacing the minimal ark-date + lunar chip there).
- Replaces the minimal "Ark Y1 · D140" phrase with a full encyclopedia galactica readout.
- Tests: `tests/test_stellar_cartography.py` (10 tests).

## Document upload — public vs personal (separate fields)

Two distinct upload fields. **Public** uploads go to the shared Spiral Codex
corpus (visible to all readers + Arkana RAG). **Personal** uploads go to the
authenticated node's private Knowledge OS vault — never the public scroll store.

- `kernel/doc_extract.py` — shared text-extraction helper
  (`extract_text(file_name, raw) -> (text, mime_type)`) for PDF/DOCX/TXT/MD/HTML/JSON.
  Used by all three upload routes so extraction logic is not duplicated. Tests:
  `tests/test_doc_extract.py` (12 tests).
- **PUBLIC** routes (in `api/main.py`):
  - `POST /api/codex/upload` — multipart file → extracts text → stores as a PUBLIC
    direct scroll in the Spiral Codex (`direct_scrolls.json`).
  - `POST /api/scrolls` — text/markdown scroll → PUBLIC direct scroll.
  - `DELETE /api/scrolls/{id}` / `GET /api/scrolls` — manage public scrolls.
  - UI: `NexusSpiralCodex` `ScrollUploadModal` — two modes ("Upload document" +
    "Write scroll"), clearly labeled "PUBLIC corpus". Lives on the Encyclopedia
    Galactica / Spiral Codex.
- **PERSONAL** routes (in `api/main.py`):
  - `POST /api/personal/ingest-file` — multipart file → extracts text → ingests
    through `knowledge.pipeline.ingest` into the private vault (embeddings, graph,
    timeline). No public scroll write.
  - `POST /api/personal/ingest-note` — quick text capture → private vault.
  - UI: `components/PersonalUploadZone.tsx` — file dropzone + quick-capture
    textarea, mounted in `PersonalEchofeild`. Labeled "private Knowledge OS vault".
- **SolSpire project file attachments** (`solspire/console_router.py`):
  - `POST /solspire/projects/{id}/files/upload` — multipart file → extracts text →
    stored as an editable project file (`project_files` table) AND best-effort
    ingested into the Knowledge OS graph. UI: `ProjectDashboard` Files tab has an
    "⬆ Attach file" button (PDF/DOCX/TXT/MD) alongside the existing "+ New file"
    markdown editor.
- **Project creation** (`SolSpireConsole.tsx` `createProject`) now wraps the
  POST in try/catch and surfaces a visible error + keeps the form open so a
  failed create no longer silently drops the user.


## P1-A production recovery (2026-08-25)
- `cd24bb1` shipped a **SyntaxError** in `api/main.py` (line ~312): the ReasoMate
  messages-router mount was nested inside the Knowledge OS `try:` block, leaving the outer
  `try` with no `except`. Every Render deploy of `cd24bb1`+ failed at boot → production
  pinned to the last healthy pre-P1-A image. Misdiagnosed earlier as "deployment lag".
- Fix in commit `63c3a65` (two clean try/except blocks), pushed to `main` (`f0fdf72`).
  NOTE: the env GITHUB_TOKEN is read-only for this repo (git push + Contents API all 403);
  a user-supplied `ghp_…` PAT with Contents:write was needed to push.
- Full diagnosis + verbatim patch: `docs/verification/P1-A_FINAL.md` §2.
- Lesson: `python -m py_compile api/main.py` before every commit that touches boot code;
  Render boot failure (not deploy lag) is the first hypothesis when routes go stale.

## Engineering Lab — native agent execution substrate (EL-01 → EL-10)
- Package `lab/engineering_lab/` (layer 2, registered in `tests/architecture/LAYER_MAP.py`).
  Gives the Lab governed *hands* without authority: bounded sandbox execution,
  agent/session/run models, live event stream, durable store, provider-neutral model
  gateway, artifact canvas, automations, Google adapters, Android projection, voice boundary.
- API surface lives in `api/lab_routes.py` (prefix `/api/lab`, 23 routes), mounted via the
  already-composed `api/nodes` router — **never** add to `api/main.py` (2600-line budget).
- Persistence reuses the canonical shared SQLite DB (`data/solspire_projects.db`, env
  `SOLSPIRE_PROJECTS_DB`) with new `el_*` tables. Identity is always the verified Firebase
  uid (`subject_ref`); reads are owner-scoped.
- Hard boundary: execution requires an `AUTHORIZED` session; every run stops at
  `READY_FOR_REVIEW`. The substrate cannot merge, deploy, or originate authority
  (`record_authorization` rejects non-`human` origin). Guard: `tests/test_engineering_lab_api.py`
  asserts no repository/authority mutation surface. Tests: `tests/test_engineering_lab_substrate.py`.
- Evidence: `docs/control-plane/evidence/el-01-10-native-agent-execution-substrate/EVIDENCE.md`.

## Architecture: composition-root router injection (ADR-014 Decision 4)
- `api/nodes.py` is layer-3 **identity** (ADR-015) and must never import the layer-1
  surface it is composed with (`api.ais_profile`, `api.lab_routes`). It exposes
  `configure_routers(ais_profile_router, lab_router)`; the composition root `api/main.py`
  injects them **before** `app.include_router(_nodes_router)` (FastAPI copies routes at
  include time — order is load-bearing).
- This mirrors the tools-counter pattern (`configure_tools_counter`, Pass 06). The literal
  `router.include_router(_ais_profile_router)` is intentionally kept in `nodes.py` because
  `tests/test_ais_w8_canonical_identity.py` asserts it.
- Guard: `tests/test_nodes_composition_seam.py`. Do not "fix" a layer inversion by editing
  `REGISTERED_ARCHITECTURAL_DEBT` unless deferral is genuinely required and justified by an
  ADR — the freeze rule says fix the import. Reclassifying `api/nodes.py` to layer 1 changes
  the orthogonal identity group and is constitutional (needs ADR).

## Experience composition: the Solariun thread (SOLARIUN-THREAD-01)
- The chain `identity → workspace → event → proposal → authority → execution → evidence →
  knowledge → verification` is held by the backend, but the UI historically presented it as
  unlinked panels. `SolariunHomeCockpit` now takes a bounded
  `onNavigate?: (t: 'weaver'|'engineering-lab'|'knowledge') => void` and renders "Follow the
  thread"; `SolSpireExperience.LensContent` passes `onThreadTarget={selectSection}` (existing
  lens state — no new router, no `View` union change). Guard:
  `tests/test_solariun_thread_navigation_01.py`.
- Known gaps (do not fake them): Weaver is project-scoped only; enterprise state
  (`/solspire/enterprise/workspaces`) is reachable only from `EnterpriseConsole`, not Home;
  Lab and Weaver share no identifier. A workspace-level proposal→run→evidence thread needs a
  backend identifier that does not yet exist at that scope.
- Frontend tests in this repo are largely **source-level string assertions** against `.tsx`
  files (`tests/test_solariun_*.py`, `test_solspire_*`, `test_prism_pass_c_*`); follow that
  convention. The npm registry is reachable and a clean install + build succeeds here
  (`corepack pnpm install && corepack pnpm build`, node 24 / pnpm 10.26); attempt it and
  report the measured result. `pnpm`'s activation symlink can hit `EACCES` — `corepack pnpm`
  is the working invocation. Build output lands in untracked `dist/`.

## Repo hygiene — private vault is gitignored (GATE-VAULT)
- `vault/` (Knowledge OS private vault runtime output) is gitignored via `vault/**`
  with tracked scaffolding preserved (`!vault/**/`, `!vault/**/.gitkeep`,
  `!vault/Index/README.md`, `!vault/Templates/**`). A generated vault note is no longer
  stageable by `git add -A`; a force-add (`git add -f`) still works, so this is a
  guardrail, not an authority boundary.
- `conftest.py` sandboxes `vault/` for the *test* session; the gitignore rule covers the
  *operator* path. If the vault layout gains new tracked scaffolding, add a negation or it
  silently becomes un-ignored.
- Full-suite reproducibility needs `pyyaml` and `PYTHONPATH=<repo>/archive/legacy_python`;
  with those the suite yields exactly the documented 2 collection errors (pre-existing:
  `test_autonomy.py` `load_autonomy_config`, `test_render_codex.py` `arkadia_drive_sync`).
- Measured at `0c8a9f6`: **1** collection error, not 2 — `tests/test_render_codex.py` does not
  exist (only the non-collected `tests/render_codex_probe.py`, renamed by `00271b2`). The
  remaining error is the CE-01 `weaver.autonomy` module-vs-package collision, reserved to the
  sovereign; the count above is superseded by this measurement.
- Also measured at `0c8a9f6`: the reproducibility command above is incomplete — a **bare**
  `pytest tests/` *interrupts* at the collection error (exit 2) and under-reports the run
  (`1 skipped, 1 error in ~1.3s`). Add `--continue-on-collection-errors` to reach the
  documented 20F / 1252P / 17S / 1E. The `pyyaml` + `PYTHONPATH` requirements still hold.

## CP10 mutation boundary — the allowlist is an inventory, not a filter (GATE-10)
- `SG-02-FE.2-V` gates every PR *and* `main`. Its allowlist admits legitimate repository
  surfaces; anything unmatched is reported as "Unexpected path outside legitimate repository
  surfaces" and fails the job. The allowlist was repeatedly an incomplete inventory of what the
  repository actually tracks, so ordinary commits turned the gate red — it failed on `main` at
  `d48ad0e` and `a26af408`. Omissions so far: root narrative docs (PR #97, #104), `conftest.py`,
  `knowledge/` (#109), `spiral_grove/` (which this workflow itself triggers on — a gate that
  rejects the branch it watches), and ~25 tracked trees nobody had enumerated.
- **The invariant, not the list:** every path in `git ls-files` must be admitted by the policy
  module. `tests/test_m02a_ci_gate_integrity.py` asserts this against the live tracked corpus, so
  a new omitted surface fails in CI instead of on `main`. (A second invariant — that a workflow
  mirror agreed with the policy module — no longer applies; the mirror is gone.)
- The gate's teeth are the `forbid` stage (constitutional `SolSpireExperienceV2/V3.tsx`) and the
  rejection of **unknown** roots — not scarcity of the admit-list. Do **not** try to tighten the
  boundary by removing surfaces the repository genuinely tracks; that only reddens `main`. Root
  docs stay matched by `[^/]+\.md$` (anchored, no `/`), so nested markdown resolves through its
  own directory prefix. `vault/` admits its tracked scaffold only (`Index/`, `Templates/`,
  `[A-Za-z]+/.gitkeep`) — generated notes stay outside.
- **The allowlist is written once.** `scripts/cp10_mutation_boundary_policy.py` (`LEGIT`) is the
  only copy; the workflow pipes `git diff --name-only` into
  `python scripts/cp10_mutation_boundary_policy.py --judge` and fails on a non-zero exit. The
  gate therefore executes the same code the fitness tests prove. (It used to keep a second,
  inline `legit=` regex in `sg-02-fe-2-v.yml`; the two had drifted, so the executed decision and
  the proven decision could disagree. That duplication was removed in the
  `gate10/cp10-delegated-boundary-judge` pass — see
  `docs/control-plane/evidence/gate10-cp10-delegated-boundary-judge/EVIDENCE.md`. Do not
  reintroduce a shell-side copy: `tests/test_m02a_ci_gate_integrity.py` asserts its absence.)
- When this gate goes red, read the offending path list first: a path that is plainly
  legitimate work means the allowlist is wrong, not the commit. Classify it as an allowlist
  omission and fix the policy + workflow together — do not weaken the gate, and do not
  reclassify `REGISTERED_ARCHITECTURAL_DEBT` to make it pass.
- `api/main.py` is untouched by this workstream and stays under the 2600-line budget (2519).
  Run `python -m py_compile api/main.py` before committing anything that touches boot code.

## Secret scan — the job scans a RANGE, not a tree (gate-hygiene)
- `security-secret-scan` ("Full-history secret scan") runs
  `gitleaks detect --no-merges --first-parent <base>^..<head>`, so a finding stays red as long
  as the **ancestor commit that introduced the literal** is inside that range. Editing the tip
  can never clear it; without force-push (forbidden here) the only compliant remedy is a
  config-level distinction. A tip-side rewrite of such a literal is a mis-diagnosis — record it
  as one rather than repeating it.
- Root `.gitleaks.toml` (new, admitted to CP10 `LEGIT` as `\.gitleaks\.toml$`): `[extend]
  useDefault = true` plus a single `[allowlist]` entry with `regexTarget = "secret"`. `secret`
  scopes the pattern to the matched value, so surrounding prose can't widen the exemption
  (`regexTarget = "line"` does *not* suppress). Prefer anchored `^…$` regexes using `[.]`
  classes — no TOML escaping hazard, no prefix/suffix over-admission.
- **gitleaks 8.24.3 reads the SINGULAR `[allowlist]` table.** The plural `[[allowlists]]`
  array parses without error and is **silently ignored** — a fix that looks configured but does
  nothing. Always prove the config is attributable with a negative control (move the file away;
  the finding must come back).
- Only ever allowlist a value you have read and verified is not a credential, one at a time,
  with evidence. An unfiltered push-style whole-history scan legitimately still reports
  pre-existing `main` debt (Finding C, ~16–21 hits across 5 non-secret namespace constants at
  `WORKSTREAM_STATE.md:84`, `LivingGate.tsx:53`, `FutureSkillsChallenge.tsx:37`,
  `test_ais_w9_self_service_acquisition.py:30,31`). That needs history rewrite — out of
  contract. Do not "fix" it by broadening the allowlist; the gate's teeth are the point.


## CI state reconstruction — `head_sha` needs the FULL sha (gate-hygiene)
- The Actions API **silently succeeds with `total_count: 0`** when `?head_sha=` is given an
  abbreviated SHA. It does not error, so the query looks like a valid "no runs" result. Always
  pass the **full 40-char SHA**, or filter with `?branch=` instead, and read a `0` as *unproven*
  rather than *absent*.
- This produced a confidently-wrong "main `4164573` has 0 runs, so the merge was ungated" claim
  in PR #129's first commit. With the full SHA, that commit has **5 runs** and the merge was in
  fact gated by both CP10 (`sg-02-fe-2-v.yml`) and the full-history secret scan — both passed.
  Corrected in `05dfbfe`; the ledger lesson is recorded at
  `docs/control-plane/evidence/gate-hygiene-baseline-ledger-correction-01/WORKSTREAM_STATE.md`.
- Workflow trigger reality (verify against `.github/workflows/*.yml`, not memory):
  `sg-02-fe-2-v.yml` is **path-filtered** (`web/public_prism/**`, `spiral_grove/**`, `lab/**`,
  `api/lab_routes.py`, named test files); `security-secret-scan.yml` runs on **every** `pull_request`
  and on `push` to `main`; `solspire-r{1,2,3,4}-validation.yml` trigger only on `push` to
  `recon/solspire-r0` (so they are genuinely inert for `main` — a real absence, unlike a bad query).
- Prefer `gh pr view <n> --json mergeable,mergeStateStatus,headRefOid` for PR truth; prefer
  `commits/<sha>/check-runs` for per-commit gate truth.

## Canonical deployment model — ONE reconciled deployment (governing invariant)

**Arkadia has ONE canonical, reconciled deployment.** The UI, API, authentication/authorization
boundary, shared relational substrate, execution runtime, evidence systems, and product
interfaces belong to one coherently governed deployment. Distinct modules, services, routes, and
processes are implementation detail; they do **not** create independent canonical deployment
authority.

This is a sovereign decision, recorded as `docs/adr/ADR-016-single-canonical-deployment.md`.
Agent rule: **an observed hostname is not proof of canonical ownership, and a successful HTTP
response from an alternate deployment does not establish acceptance.** Do not interpret a
separately observed Vercel deployment, historical frontend project, alternative Render hostname,
or stale deployment record as authorization to establish a second canonical deployment.

Keep these six concepts separate — conflating them is a defect:

1. canonical source revision, 2. canonical deployment identity, 3. actual running revision,
4. internal module/route registration, 5. runtime verification, 6. explicit acceptance.

Runtime evidence must always identify the **actual deployment under examination** (host +
revision). Deployment drift must be reported explicitly. No agent may establish an alternative
canonical deployment, change production routing, or retire an alias without explicit
authorization. `GET /api/version` is the read-only revision probe; a matching revision is
necessary evidence of source↔runtime consistency but is **not** sufficient proof the application
works, and it cannot prove what an already-running deployment serves until a build containing it
is deployed.

## AEAS Runtime Boundary Pulse — current open trajectory

The current runtime-integrity boundary is explicitly:

**current main → canonical deployment → production verification → UI/runtime evidence**

The deployment boundary has exactly one canonical target (ADR-016). Alternate hostnames
(e.g. a separate Render hostname or the legacy Vercel alias) are drift to be recorded
and classified, never adopted as a second authority.

This boundary is a standing AEAS/Weaver trajectory item, not a one-time prose checkpoint.

### Objective
Continuously reconcile repository truth with the actually deployed and observed system. The Weaver must not promote static repository evidence into production truth without a deployment identity and runtime observation.

### Hourly pulse protocol
On each authorized AEAS/Weaver pulse, inspect this boundary in order:

1. **CURRENT MAIN**
   - Resolve the current `main` SHA.
   - Record the exact commit SHA used as the source of the runtime claim.
   - Detect whether the working/remote state has moved since the previous pulse.

2. **DEPLOYMENT**
   - Discover the current Vercel production deployment and its exact source commit SHA.
   - If the deployment cannot be inspected because of connector/auth/rate-limit constraints, record the boundary as `UNKNOWN`, never infer parity.
   - If a deploy is required and the current authorization permits deployment, deploy the exact current main revision.
   - Do not force deployment when authorization, provider access, or rate limits are unresolved.
   - Record deployment URL/ID, status, source SHA, build result, and relevant build errors.

3. **PRODUCTION VERIFICATION**
   - Verify the production URL resolves successfully.
   - Inspect runtime logs/errors for the verified deployment.
   - Check the critical public routes, including:
     - `/`
     - `/solariun/opportunity-radar`
     - core SolSpire experience/navigation
   - Verify that observed runtime state corresponds to the deployed revision.

4. **UI/RUNTIME EVIDENCE**
   - Use browser/runtime verification where available.
   - Check page load, console/runtime errors, route transitions, visible architecture surfaces, and critical content.
   - Verify Opportunity Radar rendered content against the repository capture state.
   - Verify that private/personal data is not exposed through public surfaces.
   - Capture exact evidence references, timestamps, deployment identity, route, and observed result.

### Evidence states
Every pulse must classify each boundary as one of:

- **VERIFIED** — directly supported by current evidence.
- **FAILED** — contradictory evidence exists.
- **BLOCKED** — an actionable external boundary prevents verification or execution.
- **UNKNOWN** — evidence is unavailable and no stronger claim is justified.
- **STALE** — prior evidence no longer binds to current main/deployment state.

Never convert `UNKNOWN`, `BLOCKED`, or `STALE` into `VERIFIED` through repetition.

### Required convergence
The pulse should continue from the first unresolved boundary rather than merely reporting it. If the boundary is buildable by Weaver, implement the smallest evidence-preserving change, test it, publish it through the governed workflow, and re-run the boundary. If it requires human/provider authorization, stop at that boundary and preserve the exact handoff.

### Scope
This trajectory may include deployment configuration, CI/CD, verification harnesses, browser checks, runtime evidence artifacts, and UI fixes required to establish the chain. It must not create a parallel runtime database or shadow memory system. Reuse the canonical Arkadia/Solariun substrate and evidence model.

### Governance
- **Human authority remains final.**
- A Weaver pulse may inspect, diagnose, propose, implement, test, and prepare evidence only within its active authorization.
- No pulse may self-authorize deployment, merge, production acceptance, architectural expansion, or closure.
- **Specification ≠ implementation. Deployment ≠ verification. Verification ≠ acceptance.**
- The closure target is not “deployment exists.” The closure target is a demonstrated chain:
  **main SHA → deployment SHA → production response → UI/runtime observation → evidence artifact.**

### Current known Gate 2 handoff
Gate 2 is open on production parity. Current main was established at `8f9d509ec4900408e13e15544192dba37fb08ff8`. The existing evidence must not claim production parity until that SHA is tied to a production deployment and the resulting UI/runtime behavior is independently observed.

## AGENTS.md encoding corruption — the codec is cp866, and it is recoverable (gate-hygiene)
- `main`'s `AGENTS.md` carries **179 pre-existing mojibake characters** across **50 lines**:
  `U+0442 U+0410 U+0424` where `—` (U+2014) belongs, `U+0442 U+0416 U+0422` where `→` (U+2192)
  belongs, and similar Cyrillic look-alike sequences for emoji. PR #147 concluded a
  decode-based repair was a **dead end** after sweeping `cp1250, iso8859_2, cp1251, mac_latin2,
  cp1254, cp1257, iso8859_4, cp437, latin_1` — that sweep **omitted `cp866`**, which is the
  correct codec. Its head therefore *preserves* `main`'s 179 corrupted characters (it restores
  the region "verbatim from `main`") and adds 9 more: **188** in a PR titled "repair encoding
  corruption". Repairing `main` and leaving the count non-zero is not a repair.
- The transform is **UTF-8 bytes decoded as cp866**, applied **line-wise**:
  `line.encode('cp866').decode('utf-8')`. Apply it **only to lines that are fully
  cp866-decodable** (50 of them here); the other **33** non-ASCII lines carry genuine `—`/`→`/`§`
  and must be left byte-identical. A whole-file `bytes.decode('cp866')` is wrong — it destroys
  the genuine characters and *increases* the Cyrillic count.
- **Decidability, not a candidate list.** Test the invariant rather than a remembered table:
  the repair is correct iff `corrupt(repair(x)) == x` **on the corrupted domain** (the
  pure-mojibake lines) *and* the untouched lines are byte-identical. 0 of the 12 distinct
  non-ASCII codepoints in the corrupted region fall outside cp866. The earlier "13 characters
  fall outside cp1252" observation was true but irrelevant — cp866 is the codec, not cp1252.
- **Oracle:** the repair reproduces the last clean revision byte-exactly —
  `repaired[:205] == 6c43218a4:AGENTS.md[:205]`. 50 lines repaired, 332 untouched, line count
  preserved (382), mojibake 179 → 0.
- Verify with:
  `python -c "t=open('AGENTS.md',encoding='utf-8').read(); print(sum(1 for c in t if '\u0400'<=c<='\u04ff'))"`
  → must print `0`. A repair PR that still reports a non-zero count has not repaired anything.
- Prefer to describe corrupt sequences by **codepoint** (`U+0442 U+0410 U+0424`), never by
  pasting the literal characters: a literal in the lesson re-introduces the very corruption the
  lesson documents, and the verification above then fails on the documentation itself.
- **The live file is under a standing insertion-only constraint — editing it in place is a
  regression, not a neutral edit.** `scripts/agents_md_encoding_audit.py` (oracle
  `6c43218a48a4`, the last clean revision) audits the *working tree* and asserts the recovered
  text relates to the oracle by **insertions only** (`oracle_alterations == []`). Rewriting a
  line that the oracle already contains yields `alterations=1` → `decidable=False` → exit 2,
  which breaks `test_live_file_verdict_matches_its_state` and
  `test_cli_summarises_the_oracle_without_crashing` (2 new failures) even though the bytes are
  clean and `cyrillic == 0`. Proven: an in-place rewrite of the reproducibility sentence moved
  `tests/test_agents_md_encoding_adjudication.py` from 2F/17P to 4F/15P and the full-suite
  fingerprint from `a59453b8…` (21 nodes) to `f1c7c0c3…` (23 nodes).
- **To change text an oracle line carries, append a correction — never rewrite the line.**
  Stale claims that sit on oracle lines get a dated "measured at `<sha>`: … supersedes the
  above" insertion instead. Lines added *after* the oracle are not constrained. Verify with
  `python scripts/agents_md_encoding_audit.py` → `alterations=0`, `oracle_reproduced=True`,
  **exit 1** — the clean-and-oracle-corroborated status, not a failure. Exit 2 is the
  divergent/undecided one; exit 0 is a successful mojibake *recovery*. Then re-derive the
  fingerprint with `scripts/baseline_fingerprint.py`; the node set must be unchanged.

## Agent Execution Contract — Mandatory for Every Workstream

This section governs every agent session, heartbeat, commit, pull request, merge recommendation, and verification claim. Repository evidence and current runtime state outrank memory, old PR descriptions, copied summaries, and prior agent conclusions.

### 1. Reconstruct current truth before acting
- Read this file and the relevant canonical workstream state before editing.
- Query the live repository default branch SHA, open/closed/merged PR states, exact PR base/head SHAs, commit lists, changed files, review threads, check-runs, and commit statuses. Never reuse a prior queue count or assume a PR is still open.
- State the observation timestamp and exact SHAs in the work log. If sources disagree, stop and reconcile the disagreement before mutation.
- Distinguish check-runs from commit statuses and deployment notifications. A single green status, a ready preview, or a successful static test is not equivalent to all required gates passing.

### 2. Every change must carry its own operating instructions
Before making a change, define: objective; evidence-backed defect or need; exact allowed paths; explicit non-goals; dependencies; verification commands and expected outcomes; rollback or hold conditions; and the human authorization boundary.
- The commit message must name the bounded objective and the substantive change. The PR body must contain reproducible evidence, exact base/head SHAs, changed-path inventory, checks actually run, failures and limitations, and the next permitted action.
- Update the canonical workstream state in the same workstream when the change alters status, ownership, dependencies, or the next action. Do not leave contradictory status in memory files.
- End every work session with a deterministic next-action block: current state, evidence, blockers, authorized action, forbidden actions, and exact completion condition. An agent must be able to resume without relying on conversational memory.

### 3. Use an evidence-first change lifecycle
Follow: RECONSTRUCT → SCOPE → AUTHORIZE → CHANGE → VERIFY → REVIEW → MERGE IF AUTHORIZED → VERIFY INTEGRATION → RECORD.
- Human authority remains final over all merge execution and human-only decisions. Under GOV-03, Weaver may assess candidate eligibility against the retained M1–M13 rubric and prepare evidence only; no agent or automation may execute a merge. An agent's own PR text, labels, green checks, or "ready to merge" statement is not authorization.
- Do not expand scope to repair adjacent failures. Record them as separate proposed work, identify the owner and evidence, and wait for authorization.
- Never claim a fix, pass, deployment, production parity, or acceptance from intent, a PR description, or a successful sub-check. State exactly what was observed and what remains unknown or blocked.

### 4. Review integration, not just individual PRs
Before recommending or performing a batch merge:
- Build a live inventory of all currently open PRs; separately report already merged, closed, draft, stacked, and superseded PRs.
- Inspect every commit and changed path for each candidate. Identify shared files, ancestry, ordering constraints, generated artifacts, stale evidence, and semantic dependencies. Git conflict-free is not proof of semantic compatibility.
- Reproduce the proposed combined tree in the proposed order. Run the relevant tests after each load-bearing step and the full suite on the final composed tree where feasible. Apply any required companion patch before merging the step that depends on it.
- Compare failures by test-node identity against a freshly measured baseline. Report fixed, unchanged, and newly introduced nodes separately. Never call a tree green while any unexplained failure or collection error remains; never substitute a patched-tree result for the unpatched result.
- Re-check exact full head SHA, reviews, required check-runs, commit statuses, and mergeability immediately before each merge. If a head moves, a check is missing/stale, a conflict appears, or composition evidence changes, stop and re-evaluate.

### 5. Evidence and production claims
- Label results precisely: PASS, FAIL, BLOCKED, UNKNOWN, OBSERVED, or NOT CLAIMED. Include command, environment, SHA, and measured result when relevant.
- Re-measure the baseline; do not inherit stale test totals from a ledger or another PR. A local test pass does not prove build success; build success does not prove browser rendering; rendering does not prove deployment identity; deployment identity does not by itself constitute production acceptance.
- Preserve negative controls and regression tests that demonstrate a verification harness can detect the defect it claims to detect.
- Treat contradictory claims as a request for independent measurement, not a reason to choose the more confident narrative. Correct earlier agent claims explicitly and retain the evidence trail.

### 6. Merge and stop conditions
Under GOV-03, all merge execution is human-only. Weaver may assess M1–M13 eligibility and prepare exact-head evidence only; that assessment is advisory and does not authorize execution. `ForbiddenMergeAdapter` remains the runtime refusal boundary. Required human approvals, branch protections, and all human-only decisions remain mandatory. No agent may force-push, bypass branch protection or required checks, weaken tests to manufacture green, or silently resolve a semantic conflict. This governance PR itself requires human review and human merge.
If a candidate is unsafe, ambiguous, stale, non-mergeable, or dependent on an unapplied change, leave it open and post a concise PR comment specifying the evidence, blocker, exact corrective action, and re-entry conditions.
After every merge, verify the resulting main SHA, confirm the intended diff landed, rerun affected checks and the relevant composed-tree test, and update the queue inventory before proceeding. A merge API success alone is not integration verification.

### 7. Required final report
Report: starting and ending main SHAs; exact PR inventory and disposition; each merge commit; changes grouped by subsystem; checks run and their scope; baseline failure delta; deployment/runtime observations; unresolved risks; and the single next authorized action. Do not say "all done" while any required verification remains blocked.

## Gate 2 production parity — deployment identity RESOLVED, observation BLOCKED (2026-09-30)
- **The main→deployment link exists and is queryable.** Do not re-derive it from prose or
  guess it from Vercel's UI:
  `GET /repos/.../deployments?environment=production` then
  `GET /repos/.../deployments/<id>/statuses`. The status carries `environment_url`.
  At main `002b189` this yielded deployment `6749238709` with
  **`ref == sha == 002b189dd95e...`** — i.e. Vercel deploys on the ref, so the record
  names the source SHA exactly. `commits/<sha>/status` also shows `Vercel / success`.
- **The deployment-specific URL is behind Vercel Deployment Protection (SSO).** The correct
  host is **`environment_url` from `/deployments/<id>/statuses`** — at `002b189` that is
  `https://arkadia-prism-ey2ozd5u4-arkadia-prism.vercel.app`, which returns **302 →
  vercel.com/sso**. Do **not** build the URL from the deployment id: `environment_url` is
  `null` on the deployment *record*, and the hostname segment (`ey2ozd5u4`) is a
  provider-generated hash, not the id. Constructing `arkadia-prism-<id>-…vercel.app` yields
  HTTP **404** and reads as "deployment missing" — a mis-diagnosis made and corrected in the
  Pass 3 run. Its build output is not anonymously observable. This is the boundary that keeps
  Gate 2 open: `BLOCKED` on provider auth, not on repository work. Closing it needs a Vercel
  credential, Deployment Protection relaxed, or a runtime observation from someone who has
  access. **Repeating the pass cannot convert BLOCKED/UNKNOWN into VERIFIED.**
- **The alias→SHA binding is UNKNOWN *and immaterial* — do not chase it.** `git log -1 --
  web/public_prism/ ':!web/public_prism/dist'` gives the last commit touching *any* frontend
  build input (`b377a01`, 2026-09-29). **All 12** Production deployments on record are its
  descendants, so all twelve compile byte-identical frontend source and the artifact
  **cannot** discriminate between them. The alias→SHA fact stays unobservable, but
  build↔source lineage does not depend on it. This is strictly stronger than a
  `--since=<deploy time>` window, which only excludes divergence *after* one deployment.
  Recorded so a future pass does not re-spend effort trying to extract a binding the build
  cannot carry.
- **Marker counts are convention-dependent — always name the convention.** The minified
  bundle is a handful of enormous lines, so `grep -c` (*matching lines*) and an
  occurrence-counting harness disagree for the same marker on the same artifact:
  `solspire-object-summary` is **3 lines / 6 occurrences**, `opportunity-radar` **2 / 4**.
  Both are correct. Only the **presence/absence contrast** is load-bearing (marker present
  vs. pre-change control absent); magnitudes are reproducibility detail. Do not read a
  count difference between two evidence sections as drift — Pass 2 recorded line counts and
  Pass 3 records occurrences, and reconciling them took a re-download of the deployed asset.
- **The production alias is readable but does not close the chain by itself.** Vercel
  assigns the alias to the newest Production deployment — that is provider behaviour, not an
  observation, so alias→SHA stays `UNKNOWN` unless the deployment URL can be read.
- **Asset-hash comparison is NOT a parity oracle, in either direction.** Build output is
  env-dependent: injecting `VITE_API_BASE_URL` changes the emitted hash with no source
  change. A mismatch is not divergence; a match is not parity. (Observed: deployed bundle
  is 84,551 bytes larger than a clean local build of the same SHA.)
- **Marker-set comparison IS a valid lineage oracle — use this instead of hashes.** Pick
  string literals unique to a source file that must survive minification (testids, storage
  keys, distinctive prose — they are runtime data, not identifiers), then fixed-string
  `grep` them in the deployed asset. Include a **pre-change control** string that must be
  absent. At `002b189` the deployed asset and a clean local build matched on **every**
  marker and count, while the pre-SG-03 wording was absent from both — and
  `git log -- web/public_prism/src/ --since=<deploy time>` showed zero commits, closing the
  divergence window. Marker sets are robust to env injection; hashes are not.
- **Verify a route from source, not from an HTTP status.** `App.tsx:51 resolvePath()`
  matches `^/solariun(?:/([^/]+))?$` and accepts the segment only when
  `SOLSPIRE_LENSES.has(candidate)`; `/solariun/opportunity-radar` is therefore a real lens
  route. Because `vercel.json` rewrites everything to `/index.html`, a 200 proves nothing —
  read the router. Marker `opportunity-radar` is present in the deployed bundle.
- **`ActivityRuntime` (SG-04) absence was real for its revision and is repaired in source.**
  The historical observation stands: `activity-runtime-draft.v1:` → 0 occurrences in the
  deployed asset while every SG-03 marker → 1; the SG-03 chamber rewrite had displaced the
  SG-04 mount. Repaired in **source** by PR #174 (merge `adf3df29…`), not by PR #185:
  `CapabilityChamber.tsx` imports and renders `ActivityRuntime` from `adf3df2` onward
  (`git show adf3df2:…/CapabilityChamber.tsx` → import + render present), restoring the mount
  the PR #166 squash (`47e4128`) had dropped. PR #185 (merge `52973d99…`) is **test-only** — it
  repairs the expanded-literal pin in `tests/test_spiral_grove_activity_runtime.py`, which is
  now **12 passed** (was 1F/11P at its head, 4F/8P before the source repair). Production parity
  still requires a post-#174 deployment — this is a repository-source claim only, not a
  production-parity claim. Do not reclassify the historical observation as stale.
- **HTTP 200 on any route is not application correctness.** Root `vercel.json` rewrites
  `/(.*)` → `/index.html`, so a route that never existed (e.g. `/api/health`, per
  `git log -S`) returns `200 text/html` identically to any nonexistent path. Prior
  route-reachability results must be read with this caveat.
- `web/public_prism/dist/` is **untracked** (`git ls-files web/public_prism/dist` → 0 paths;
  `web/public_prism/.gitignore` covers `dist/`). It *was* tracked historically — 41 commits
  touched it, the last deletion being `4366c55` (2026-10-01) — so the earlier "tracked but
  stale" wording is superseded by this measurement at `0c8a9f6`. A local build therefore leaves
  a clean tree; do not `git add` a build output, and revert a stray `dist/` modification if one
  appears on an older revision (it is not your change).
- **Gate-2 observation is now one read-only command — use it instead of repeating the manual
  sequence.** `python scripts/gate2_production_observation.py` (add `--json` for machine
  output). Stdlib-only, no Vercel credential, no mutation, never prints a token. It
  re-derives every link from live evidence and prints the boundary classification. Two
  trust properties: it **checks the marker list against source every run** (a literal gone
  from `web/public_prism/src/` is reported as `stale_list` rather than counting 0 and
  masquerading as a regression), and it **re-proves the ancestry closure** in §10.1 via live
  `git merge-base --is-ancestor`. Run it before making any Gate-2 claim.
- Evidence: `docs/control-plane/evidence/gate-hygiene-gate2-production-parity-02/`
  (PR #143).

  (PR #143; Pass 3 = §10, closure argument + harness).
## Test-suite fingerprint is UNSTABLE on main (attribute by name, not count)
- `tests/test_engineering_lab_agent_loop.py::test_agent_loop_does_not_mutate_repository`
  is **intermittent under the full suite** and passes 8/8 in isolation. It snapshots
  **global** `git status --porcelain` on `REPO_ROOT` around `execute_agent_loop`, so *any*
  other test's repository write fails it. Cross-test contamination, **not** a boundary
  violation — do not "fix" the substrate for it.
- Consequence: full-suite counts on the same SHA alternate (observed 20 vs 21 failures
  across four runs). **Never attribute a regression from a count delta alone** — diff the
  failure *names*.
- Current main baseline (measured, not prose): architecture **11/11** (not 9/10);
  full suite **~20F / ~1039P / 13S / 2 collection errors**. The contract's older
  `804p/54f` fingerprint does not reproduce — base `df7a99a` carried 32 failures, current
  main carries ~20, the delta being the steward-filter carrier merged as `002b189`.
- `python -m py_compile api/main.py` before committing boot-code changes; budget 2600
  (currently 2519).
- **Superseded fingerprints have an explained origin — they are not "unreproducible".**
  The pair `a59453b8…` (outcomes) / `9a35c812…` (ids) equals the recorded **20-node**
  baseline set **plus** its depth-dependent *sibling*
  `tests/test_agents_md_encoding_adjudication.py::test_shadow_adjudication_is_proved_by_the_oracle_not_the_codec`.
  That node dereferences the `GATE2_PARENT_REV` read **unconditionally**, so without the
  PR-head revision `7d79f38…` it **errors** (`AttributeError`) rather than skipping — a bare
  clone's live 21-node run hashes to exactly that pair, while the recorded 20 nodes hash to
  the canonical `a578a766…` / `8036fc06…`. (`AGENTS.md` itself recorded `a59453b8…` as a
  21-node fingerprint — the earlier "not reproducible by any convention" verdict was a
  measurement gap, not a true UNKNOWN.) The pair stays **superseded** (clone-depth
  dependent), but its origin is now guarded by
  `tests/test_baseline_fingerprint.py::test_superseded_values_are_the_recorded_set_plus_its_sibling`
  and explained in `docs/control-plane/evidence/gate-hygiene-superseded-fingerprint-origin-01/`.
  The two excluded nodes' own assertion defects (both pin `7d79f38…` and mis-handle its
  absence) remain a **separate proposed workstream** — do not "fix" them inside a
  fingerprint workstream.

## Merge-loss forensics — a merge can invent a state present in neither parent
- A hand-resolved merge is not "one side or the other." `ff80b8c` took the inline
  work-surface from its **second** parent (`5c78fcb`) but the import line from its **first**
  (`cef5a59`), producing `CapabilityChamber.tsx` in a state that existed in *neither* parent:
  a dangling `import ActivityRuntime` (imported, never rendered), a dropped `useEffect`
  binding, and a dropped `surfaceMeta` anchor.
- **Diagnosis procedure that works:** compare the merge against **both** parents token by
  token (`git show <merge>^1:<p>`, `^2:<p>`, `<merge>:<p>`). Never compare against only the
  first parent — that is exactly the diff that hid the defect. A "hybrid" reading (some
  tokens from parent 1, some from parent 2) is the signature of an un-recompiled resolution.
- **Repair is mechanically determined when the loss is real:** if the repaired blob equals
  the merge's own discarded parent blob (`git diff <merge>^2 -- <p>` is empty), the change is
  *loss restoration*, not design. Say so — it removes the need for a design argument and
  bounds review. Prefer this over reconstructing intent by hand.
- **Do not attribute every failure near a merge to merge-loss.** In this case
  `test_chamber_preserves_sg03_downstream_boundary` was *not* merge-loss: the demanded
  literal (`...updates remain separate downstream stages.`) is absent in **every** revision
  including the coherent pre-merge one — the file contains two *near-miss* variants
  (`...mutation remain explicit downstream stages`,
  `...updates remain separate explicit downstream stages`). Check the literal against the
  coherent revision before blaming the merge; otherwise you build an unfalsifiable "repair
  didn't work" signal. `:110` was a test-side literal defect.
- **Prove no regression with the failing-node *set*, not the counts.** Counts vary by
  environment (this sandbox: 761 passed / 48 failed / 27 errors vs the contract baseline's
  804 / 54 / 2 collection errors — a dependency delta, not a regression). Normalise to the
  sorted `FAILED`/`ERROR` node list and compare `sha256`; the environment-independent claim
  is "no node-set delta," and it holds even when the absolute baseline does not match.

## Open-PR budget composition — measure the PR's *own* file, and correct stale citations
- When a branch is suspected of breaching the `api/main.py` 2600-line budget, measure
  **that branch's own blob**, not a commit on `main`. `git show <branch>:api/main.py | wc -l`
  (or the Contents API at `?ref=<branch>`) is the only correct source. A figure quoted for a
  PR can silently be a `main` commit: the Arkana Signal Gate 02 branch was recorded as 2719
  lines, but 2719 is `main` @ `71cbcb8` (the Gate 01 commit) — the live tip `2d0970a`
  measures **2894**. Re-measure before repeating a number.
- To test whether two open PRs compose, apply the other PR's patch onto this one and
  measure the composed file: `git worktree add --detach /tmp/wt <this-branch-sha>` then
  `git apply --3way` the other PR's `api/main.py` diff. A clean apply proves *no textual
  conflict*; it does **not** prove the composed tree passes the gate. Measured: this
  branch 2594 (PASS), branch + #293 = **2683** (FAIL). Report both facts separately.
- **A stale citation is a defect to correct, not to reconcile.** When a PR body or commit
  message carries a superseded measurement, fix it in place (evidence doc + PR body) and
  say which measurement supersedes it. Leaving it standing is what makes the next pass
  re-derive a number that was already wrong.
- **`git push` in this sandbox needs the `gh` credential helper explicitly.** The ambient
  env tokens are unusable (empty `GITHUB_TOKEN`, `GITHUB_PERSONAL_ACCESS_TOKEN` → 401), and
  the remote URL's embedded credential is stripped, so a bare `git push` blocks on an
  interactive username prompt. Configure once per clone:
  `git config credential.helper '!gh auth git-credential'` and push with
  `GIT_TERMINAL_PROMPT=0` so a missing credential fails fast instead of hanging. The ambient
  `gh` session is valid and has push rights; the env tokens are not a substitute.
- `Vercel – arkadia-prism` / `Vercel – console` are **failure on `main` itself** (measured at
  `4550531`), so a Vercel failure on any PR is not attributable to that PR. Classify it as
  pre-existing and say so, rather than reporting it as a new red gate.

## Contradicting PRs: resolve by measurement, not argument
- Two PRs asserting opposite designs for one file can both be **wrong about the conflict**.
  Here `main`, `#163` head, and `#165` head all resolved `CapabilityChamber.tsx` to the *same
  blob*; zero of the 23 open PRs modified it. Before adjudicating a "conflict," hash the
  revisions and query `GET /pulls/{n}/files` across all open PRs — there may be no conflict
  at all.
- Resolve the *design* question empirically: find which test files pin each variant, then
  build the competing variant faithfully and measure. A faithful "restore the mount" variant
  here moved failures 4 → 6 — it satisfied its own mount test while breaking the downstream-
  boundary and draft-persistence pins. The inline design is canonical.
- **A cited test that does not exist is a non-reproducible citation — record it, don't
  reconcile it.** `#165` pass 4 cited `test_spiral_grove_boundary_is_enforced`; `git grep`
  over its head tree, over `main`, and over its own evidence returned 0 matches. Treat such a
  fingerprint as untrusted until re-derived.
- Do **not** "fix" the competing PR's premise by widening scope. The four remaining SG-04
  failures are test-side defects; repairing them is a separate bounded workstream.

## Test-side literal pins are a recurring defect class in this repo
- Frontend/SG tests are source-level string assertions. Two failure modes recur:
  (1) the test demands an **expanded** literal while the source emits a **template** —
  e.g. test wants `data-testid="activity-surface-research"`, `ActivityRuntime.tsx` emits
  ``data-testid={`activity-surface-${kind}`}``; the property holds, the assertion does not
  match its own template. (2) the test demands a **near-miss** of the actual copy.
  When a source-level assertion fails, read the source literal before assuming a code bug.

## MIE MVP-01 — a green CI claim is scoped to the revision that produced it (gate-hygiene)
- `musical-intention-engine/BUILD-STATE.md` cited run `37007483734` (`a336ec30`) as "Kotlin unit
  tests: SUCCESS" while `MieMusicalInterpreterTest.kt` **did not exist** at that revision — it
  arrived four hours later in `bd98696`. The run was real; the conclusion was not transferable.
  A CI result is evidence about one tree. Check the test file is in the run's tree before
  promoting its conclusion onto the current one.
- The same document marked **Gate 02 "CI VERIFIED"** on a revision where the interpretation test
  could not compile, so no assertion had ever executed. A job that *runs* `testDebugUnitTest` is
  not evidence that any test *ran*: the MIE workflow compiles tests before `assembleDebug`, so a
  test-compilation failure reddens the job and suppresses the APK artifact too.
- **Test dependencies can be absent from a repository's entire history, not merely the tip.**
  `MieMusicalInterpreterTest.kt` imports `org.junit.*`, yet
  `grep -rn junit sonata-android --include=*.kts --include=*.toml --include=*.gradle` was empty
  and `git log --all -- sonata-android/gradle/libs.versions.toml` never contained JUnit. Prefer
  the history-wide query over a tip-only look before concluding "it used to work".
- **A copy-paste PR body is a real review hazard.** PR #214's description was byte-identical to
  PR #213's (`39153c6b…`, same md5). A reviewer opening #214 would have read a CP10 allowlist
  proposal against an Android diff and merged on the strength of the wrong evidence. When a PR
  body and its diff disagree, treat the body as unproven and rewrite it from the diff.

## Autocorrelation pitch detection — the subharmonic trap (MIE)
- Keeping the lag of the **global** correlation maximum reports a subharmonic, because a periodic
  signal correlates strongly at every multiple of its period. Measured on the MIE interpreter:
  440 Hz -> 146.8 Hz (`lag = 109` ~ 3 periods), 220 Hz -> 73.4 Hz, 880 Hz -> 80.0 Hz. 110 Hz
  passed only because its first peak was the sole in-range one — a passing case can hide the
  defect.
- The repair is to return the **first local maximum within `PEAK_RATIO` (0.85) of the global
  peak** — the smallest lag that nearly matches — plus parabolic sub-sample interpolation.
- This class of defect is invisible to a single-tone test. A regression suite needs a
  **negative control** (white noise must yield no pitch, not a spurious one) and a
  harmonic-rich case, or the "fix" can be tuned to the one frequency under test.


## Lazy schema materialization — a fixture that constructs a store has not created its schema (gate-hygiene)
- `EnterpriseOrchestrationStore()` does **not** create `data/*.db` or its tables; the
  constructor only resolves `_DB_PATH`. The schema is materialized lazily by the first
  store *operation* (`weaver/enterprise_orchestration.py::_db()` runs the
  `CREATE TABLE IF NOT EXISTS …` script). A test that only *constructs* the store and then
  probes a table with a raw `sqlite3.connect(db)` measures an **uninitialized database**,
  not the invariant it claims.
- Observed on `tests/test_upstream_causal_continuity_01.py::test_api_approval_does_not_create_enterprise_authorization`:
  `sqlite3.OperationalError: no such table: ew_authorizations`, raised before any boundary
  assertion. `os.path.exists(db)` was `False` right after `EnterpriseOrchestrationStore()`.
- **Repair is test-side and mechanical:** call `with ew._db(): pass` in the fixture so the
  schema exists before the probe; the probe then returns `0` and the assertion is real.
  Repaired in PR #228 (merge pending human authority).
- When a raw-SQL test fails on a missing table, read the fixture first: a store that was
  constructed but never *used* leaves no schema. Do not "fix" it by adding schema DDL to the
  production constructor — the lazy materialization is the intended design.
- Full-history vs shallow clone changes the *node set*: `test_agents_md_encoding_adjudication.py`
  adds `test_shadow_adjudication_is_proved_by_the_oracle_not_the_codec` on a shallow clone
  (oracle-revision access), so its live fingerprint differs from the recorded
  `tests/fixtures/baseline_node_set.txt`. Attribute that delta to clone depth / PR #215, not
  to a regression. Measured at `162f574b`: main 20F/1306P (`a59453b8…`), branch 19F/1307P
  (`b45c0753…`) — a `-1/+0` node delta that is exactly the repaired node.

## Workflow trigger injection — `${{ }}` is substituted before the shell parses (gate-hygiene)
- `.github/workflows/gemini-agent-genesis.yml` (`weaver_evolution`) ran on `issue_comment` and
  interpolated `${{ github.event.comment.body || github.event.inputs.task }}` **inside a `run:`
  block**, under `permissions: contents: write`. GitHub expands `${{ }}` before bash parses the
  script, so any commenter posting a `/weaver` comment could append shell metacharacters and
  execute commands with a write token and `GEMINI_API_KEY` in the environment. This is the class
  **ADR-013 §1** closed for the runtime shell tool; it was still open at the CI boundary.
- **The observable symptom was an ordinary CI failure, which is why it went unnoticed.** The real
  trigger was the benign multi-line engineering glance (comment `5974892742` on PR #250). The
  interpolated multi-line glance became the script body and the step died at `exit 126`
  (`run 37164268026` / job `111323865208`) because `python3 weaver.py` named a file that is not in
  the repository — `git log --all -- weaver.py` shows only `9ab26fc` / `377cdb3` ("fix stale URLs,
  **archive legacy Python**"). A dead entrypoint was hiding a live injection.
- **Repair pattern, in order of importance:** (1) drop `contents: write` → `read` when the job only
  reads; (2) pass untrusted event text through `env:` and reference the variable *quoted* — never
  interpolate `github.event.*.{body,title}` into `run:`; (3) point the step at a real governed
  entrypoint. `python3 -m weaver.workbench recon` is the canonical one: read-only by default,
  cannot originate authority, and its state machine stops at `awaiting human authorization`.
  `weaver/__main__.py` and `weaver/cli.py` do **not** exist — do not invent an entrypoint.
- **The workflow also pushed directly to `main`** (`git add . && git commit && git push origin main`).
  Removed. A comment-triggered job must not carry a self-merge path; this is a repository-source
  claim, not a production observation.
- **Guard:** `tests/test_workflow_injection_boundary.py` (22 tests) is parametrized over **every**
  `.github/workflows/*.yml`, so a new workflow interpolating untrusted event text into `run:` fails
  CI rather than shipping. It carries a **negative control** (`test_detector_flags_the_vulnerable_form`)
  that feeds the detector the pre-fix line and asserts it is reported — the detector cannot be
  disarmed by rewriting the workflow without failing that control.
- Measured at `357fbd83` / rebased onto `73b65bac`: failure node-set sha256
  `762a38ae2f38b0025395e547a8627ce8e99f7d2599dfe0fe5c30b518e5b092ee` (24 nodes) on both sides —
  zero regression; the `+22 passed` is exactly the new file. Evidence:
  `docs/control-plane/evidence/security-gemini-agent-genesis-injection-01/`.
- **Baseline fingerprints for one SHA genuinely disagree across measurements.** At `357fbd83`,
  PR #254's body records `57453143…` (29 nodes) while this environment measures `762a38ae…`
  (24 nodes); `tests/fixtures/baseline_node_set.txt` records yet a third (18 nodes, with
  `test_upstream_causal_continuity_01` present and `test_solspire_project_instantiation_ui`
  absent). The clone is **not** shallow (`git rev-parse --is-shallow-repository` → false, 1983
  commits) and pyyaml is installed, so the delta is neither of the two documented causes. Do not
  treat a fingerprint mismatch with a PR body as a regression: re-measure the same tree locally,
  compare **node identity**, and state which measurement is yours.
- Independently verified PR #254 in this environment: its head fixes exactly
  `tests/test_solspire_r2_github_mutation.py::test_legacy_commit_file_fails_closed_without_network_write`
  and introduces nothing new (23 nodes vs 24 on `main`). Its documented `+2` in
  `solspire/tools_github.py` is the `"code": "MUTATION_DISABLED"` refusal field.

## Baseline fingerprint — a recorded node set drifts, and `-rf` hides errors (gate-hygiene)
- `tests/fixtures/baseline_node_set.txt` recorded **18** nodes while a live full-suite run on
  `main` `1b7c089` reports **10**. Eight recorded entries had been repaired by later merges yet
  stayed in the fixture as debt, so the "canonical" fingerprint described debt that no longer
  existed. All 8 were verified passing in isolation (17 passed) before removal — the reduction
  is measurement-backed, not a clone-depth artifact. The era-correct set is retained as
  `tests/fixtures/superseded_baseline_node_set_18.txt` (it still hashes to the superseded pair
  `6c7bf821…`/`2bc35996…`), so the prior values stay reproducible rather than deleted.
- **The documented evidence command used `-rf`, which suppresses pytest's `ERROR` summary
  lines.** pytest's default is `-r fE`; `-rf` alone prints only `FAILED` lines, so a collection
  error is invisible to a line-based extractor. Same run, same tree: `-rf` -> **9** nodes
  (`7d1bf895…`), `-rEf` -> **10** nodes (`9a54f5b4…`). The subset fingerprint looked
  well-formed. `scripts/baseline_fingerprint.py::extract` now raises `ValueError` when the
  summary reports more failures/errors than the log carries `FAILED`/`ERROR` lines, and
  `summary_counts()` anchors on the trailing `in <n>s` duration (optional `(H:MM:SS)` suffix)
  so a synthetic fragment is not mistaken for a summary. Always run the full suite with
  `-rEf`; a fingerprint derived from `-rf` is a **subset**, not a baseline.
- **The load-bearing invariant is the failing/error node SET, not the counts.** Passed counts
  move with how many tests are present (`1414` on `main` vs `1419` with two new controls);
  only the sorted `FAILED`/`ERROR` node list is stable. Compare node identity, never totals.
- Two tests pin the guard so it cannot be disarmed by editing the workflow or the script
  without reddening CI: a **negative control** feeding the exact `-rf` shape (must raise) and a
  **positive control** (must parse). Canonical pair at `1b7c089`:
  `9a54f5b478d1135f27ab9e54d95706f03eae1ceb5d4c1f3ae075bffc4208ab38` /
  `124bfdfd078fe878fe7c9de358ba271e977c4f7b73909b9d7d016b9ae9c1e87f`.

## A green CI job can execute ZERO tests - read the step log, not the conclusion (gate-hygiene)
- `sg-02-fe-2-v.yml` step 21 (`CP10-B broader backend regression`, `python -m pytest tests/ -q`)
  is `continue-on-error: true`, so its step `outcome` is `failure`. Step 35
  (`Enforce CP10 executable gates`) tests it with `test '${{ steps.backend.outcome }}' = success`
  - but **`steps.<id>.outcome` is not available inside a `run:` block**; GitHub exposes it only
  to a step's `if:`. The CI log prints every one of those 16 assertions as the *literal string*
  `test 'success' = success`, because with `continue-on-error: true` the step's conclusion is
  `success` and the substitution is a constant. The enforcement step is **self-satisfying** and
  cannot fail for any outcome. A `run:`-block guard must read `steps.<id>.conclusion`, or the
  decision must move to an `if:`.
- **A collection error makes the suite exit 0 while running nothing.** `weaver/autonomy` is a
  *tracked package* (`__init__.py` + `guard.py` + `proposal_engine.py`, `__status__ = "disabled"`)
  and `weaver/autonomy.py` is a *tracked module* (91 lines) that actually defines
  `load_autonomy_config` / `validate_autonomy_config` / `run_scheduled_once`. `import weaver.autonomy`
  resolves to the **package**, so `tests/test_autonomy.py:2` raises
  `ImportError: cannot import name 'load_autonomy_config'`. Because this is not the first error,
  pytest **interrupts the whole session**: the CI log reads `Interrupted: 1 error during collection`
  and `1 skipped, 1 error in 2.96s`. A `passed|failed` grep over that log returns **0** - the full
  suite ran no tests, yet the job is green. This is the CE-01 module-vs-package collision reserved
  to the sovereign; do not "fix" it inside an unrelated workstream.
- **Consequence worth stating plainly:** `tests/architecture` is executed by exactly one workflow,
  `provider-routing.yml`, path-filtered to `weaver/**` / `providers/**` / two named test files / one
  doc. A commit touching only `api/main.py` runs the architecture suite **nowhere**, so the
  2600-line budget (`test_api_main_line_count_within_budget`, `main` @ `4550531` = **2805**) is a
  repository convention, not a gate. Add `--continue-on-collection-errors` before trusting any
  full-suite CI count.
- **The mutation boundary is a different story - it has teeth.** Step 32 runs
  `scripts/cp10_mutation_boundary_policy.py`, the same module the fitness tests prove, and
  `sg-02-fe-2-v.yml` lists that script and `tests/test_m02a_ci_gate_integrity.py` as trigger paths,
  so a PR that rewrites the boundary is judged by the boundary it rewrites. Verified on PR #295
  (head `fda0091`): 35/35 steps success including step 32, and the branch touches both trigger paths.
- **A frozen schema that nothing validates against is not a contract.** `schemas/arkana/signal/1.0/`
  was admitted to `LEGIT` but `grep -rn "arkana-signal.schema.json" tests/ scripts/ api/` returns 0
  producer/consumer references, so the merged ARK-01 route (`/api/arkana/signal/ingest`) emits
  `arkana.signal` objects that fail its own contract for ordinary model output - candidates without
  the required `status`, and `null` written into the `number`-only `interpretation.confidence` map
  (`$defs.candidate` allows `null` confidence, the top-level map does not). Pin the producer with a
  conformance test, including a negative control per violation, or the schema is decoration.


## A strict xfail is a serialization constraint, not a preference (gate-hygiene)
- `strict=True` records a defect a PR *expects* to be repaired — which means the repair is
  the exact event that turns the node into a **failure** (XPASS). Two open GATE-07 PRs
  (#329 = the guard with a strict xfail; #342 = the clean-stop repair that flips it) are
  each green alone and **cannot both merge in either order**. Measured in a worktree at
  `#329`'s tree with `#342`'s `weaver/` patch applied: `1 failed (strict XPASS), 5 passed`.
- A PR body's suite delta can be true and still blind to the conflict. `#342` reported
  `10 failed -> 9 failed` — correct **for `main` alone**, which counts the xfail as an
  *expected* failure the repair resolves. It cannot see a *strict* xfail on another branch.
  Before composing PRs, check whether any of them records the defect another one repairs.
- Reconciliation rule (decision record, not an implementation):
  `docs/control-plane/evidence/gate07-strict-xfail-composition-reconciliation-01/`. Merge
  order is `#329` (with a companion change re-materializing the xfail as a strict positive
  quiet-stop assertion) **then** `#342`, or one composed PR. The pre-repair literal is
  preserved verbatim in the guard so the node stays reconstructable.
- Guard: `tests/test_gate07_strict_xfail_composition_reconciliation.py` — a pure-source
  detector (imports no `weaver` module) with a negative control that feeds it the measured
  pre-repair pair and a positive control proving it is silent when the repair is absent.
  It fails on the composed tree and passes on `main`: a guard that is silent on both is not
  a guard.

## Gate-2 deployment window — an ordered, paginated endpoint makes a fixed window a false absence (gate-hygiene)
- `scripts/gate2_production_observation.py` read a **single fixed** `/deployments` window
  (`per_page=60`) and filtered it client-side to `environment == Production`. `/deployments` is
  ordered by **creation time across every environment**, so Preview traffic dominates: at `main`
  `24a00f85` the newest Production deploy sat at **index 71** — past the window — and the harness
  printed `main -> deployment identity := UNKNOWN` while main **was** deployed and sha-identical.
  The `UNKNOWN` read as *no deployment evidence*, which is exactly the dangerous direction for a
  boundary whose purpose is to detect a missing deployment. A standing hourly pulse must not
  report a false `UNKNOWN`/absent boundary when main is deployed.
- **Proof of the artifact, not the deployment:** same SHA, same token — pre-repair `UNKNOWN` /
  0 Production records; repaired `VERIFIED` / 4 records, newest `sha == main`. Slice check:
  first 60 unfiltered records -> 0 Production; first 100 -> 4. Newest Production record was at
  index 71 of the unfiltered list.
- **Repair:** bounded newest-first page walk (`DEPLOYMENT_SCAN_PAGES = 5`, <=500 records, never
  full history) that stops as soon as a Production record appears; plus a **window guard** — a
  window shorter than the scan ceiling carrying **no** Production record returns `[]`
  (unprovable absence -> `UNKNOWN`), never a `STALE` claim drawn from a truncated view.
  `production_deployments()` stays a `scan_ceiling=limit` wrapper so existing call sites hold.
- Generalise: **a fixed-size window over a time-ordered, paginated feed is not an absence
  oracle.** Either page until the predicate matches (bounded), or treat an exhausted window as
  unprovable. The negative control (`test_negative_control_truncated_window_hides_a_production_record`)
  feeds the pre-repair shape a window one record short and asserts it yields nothing, so the
  guard cannot be disarmed by narrowing the window.
- Regression: full-suite failing/error **node set** unchanged vs `main` `24a00f85` (133 vs 133,
  `comm -3` empty); the `+5 passed` is the new tests. Architecture 11/11. `api/main.py` untouched.
- PR #368 (branch `gate-hygiene/gate2-deployment-window-01`). Does **not** close the standing
  Gate-2 boundary — `deployment build output observed` stays `BLOCKED` on Vercel Deployment
  Protection (SSO); production parity remains **NOT CLAIMED**.

## Gate-2 deployment window vs marker oracle — two PRs, one file, independently necessary (gate-hygiene)
- Measured 2026-10-09 at main `24a00f85`. `scripts/gate2_production_observation.py` has **two**
  open bounded repairs touching it and its test, and **both are needed**: PR #368
  (`gate-hygiene/gate2-deployment-window-01`) and PR #366
  (`gate-hygiene/gate2-marker-oracle-soundness-01`).
- #368 is the *deployment-window* fix: `GET /deployments` is ordered by creation time across
  *every* environment, so a busy Preview cohort pushes the newest Production record off a single
  page and the harness reports `main -> deployment identity := UNKNOWN` while main **is** deployed
  (the absent state, not the real one). The fix **pages** the window
  (`per_page=100&page=N`, bounded by `DEPLOYMENT_SCAN_PAGES`) instead of trusting one page.
- #366 is the *marker-oracle* fix and does **not** paginate — it widens the fixed window with
  `per_page = max(args.limit * 5, 50)`, which is strictly weaker: a cohort can still exceed any
  fixed bound. #366 repairs a different soundness defect: the harness scored the **console**
  artifact against **Prism** literals after the root `vercel.json` was repointed at `404452e0`
  (2026-10-02), so every marker read 0 — which is "this is a different application", not
  "the artifact disagrees with the source". #366 also introduces `KNOWN_FRONTENDS`/`MARKER_APP`.
- **Textual conflict is real and measured, not assumed.** `git apply --3way` of #366's patch onto
  #368's head in a detached worktree yields `UU` on **both** files; the script has one conflicted
  region and the test two. The hunks are the adjacent constant blocks at `BUILD_INPUTS`
  (`DEPLOYMENT_SCAN_PAGES` vs `KNOWN_FRONTENDS`/`MARKER_APP`). Git conflict-free is not proof of
  semantic compatibility — and here it is not even conflict-free.
- **The ABSENT marker rows do not contradict the lineage summary.** The run prints e.g.
  `separate explicit downstream stages  0  (expect>0)  <-- ABSENT` for the deployed bundle, which
  reads as a Prism divergence. It is not: the alias manifest is `assets/index-*.js` while the
  Prism build emits `dist/assets/index-*.js`, so the harness **falls back** to `alias_bundle`
  (printed explicitly) — the Console artifact. The marker table measures the Console artifact;
  `SOURCE-LINEAGE CLOSURE` (ancestry-only) is independently `True`. The two are consistent. Do
  not read the ABSENT rows as a Prism regression, and do not "repair" them inside #368.
- A running harness can still *cite* a verification it never performs: `classify_source_lineage`
  returns the literal `"VERIFIED (marker set matches, source closed)"` while never receiving the
  marker comparison — the computed `match` is printed but fed to no classifier. PR #366 fixes
  this (its `classify_source_lineage` comment says claiming a match "from closure alone" is
  unsound) by splitting out `classify_marker_oracle`. Leave it to #366; do not duplicate it in
  #368 (would compound the conflict).
- **Merge order is the human sovereign's.** Recommended: **#366 first**, then **#368 rebased**
  onto it retaining both the page loop and `KNOWN_FRONTENDS`/`MARKER_APP`. Do not open a third
  competing PR on this file — compose into #368. Do not merge both unreconciled.
## Baseline-fingerprint guard is now executable — and its inputs are derived, not restated (gate-hygiene)
- `tests/test_baseline_fingerprint.py` pins `tests/fixtures/baseline_node_set.txt` to a
  published fingerprint; it does **not** measure live. Measured at `main` @ `24a00f85`:
  the live suite reports **17** failing/error nodes while the fixture holds **10**, and the
  guard passes on both. Its verdict is a function of the fixture and the four
  `FINGERPRINT_DOCS`, not of the repository's live debt. At that revision **no workflow ran
  it** either (`grep -rn baseline_fingerprint .github/workflows/` → 0), so even the narrower
  reconciliation held only when a human invoked it by hand — a guard no workflow executes is
  decoration. `.github/workflows/baseline-fingerprint.yml` is the executable surface.
- **A workflow's trigger filter must name every input the guard reads, not just the test
  file.** The first draft named the guard, the script and `tests/fixtures/**` — incomplete,
  because the guard also asserts that four published documents carry the canonical
  fingerprint (`FINGERPRINT_DOCS`). A commit editing `.bootstrap/01_STATE.md` would change
  what the guard asserts without executing the guard. The detector bit on that real
  defect before it bit on any synthetic one.
- `tests/test_baseline_fingerprint_ci_wiring.py` reads `FINGERPRINT_DOCS` from the guard's
  source **by AST** rather than restating the list. A second hand-maintained copy drifts,
  and a drifted copy makes the coverage assertion vacuous. Accepted consequence: adding an
  entry to `FINGERPRINT_DOCS` requires adding the same path to the workflow filter in the
  same change. Proven by a negative control that edits only the guard's list.
- The invariant is stated over **every** workflow that runs the guard (parametrized), not
  against this one file, so a second wiring is judged by the same rule and deleting this
  one cannot make the assertions vacuous. Five negative controls cover: workflow omitting
  its own file, a shallow checkout (`fetch-depth: 0` removed — the node set is
  clone-depth sensitive), a dropped fixture glob, a dropped published doc, and a
  guard-side-only input addition.
- **A new workflow adds passing nodes to the generic scanner suites by construction**
  (`test_ci_gate_trigger_coverage.py` +3, `test_ci_suite_collection_continuation.py` +1,
  `test_workflow_injection_boundary.py` +1), so the branch's `+14 passed` exceeds its own
  test file's 9. Measured by diffing `--collect-only` per file across both trees
  (1809 → 1823), not inferred from the count delta.
- Measured at `24a00f85`: full-suite node set **identical** on `main` and the branch —
  outcomes `26c2b4c7…`, ids `571e599f…` (17 nodes, 16F/1E) on both. Architecture suite is
  **11 passed** (the contract's "9/10" does not reproduce). Evidence:
  `docs/control-plane/evidence/gate10-baseline-fingerprint-ci-wiring-01/`.
- The **seven** pre-existing failures on live `main` were recorded, not repaired. Four are
  owned: the CP10 `deploy/` allowlist omission (PR #354, `deploy/n-atlas-server/` added by
  `e074a63b` / merged `a27c6c80` 2026-10-07) and the `n-atlas-developer-lab.yml` trigger
  filter (PR #355). Three are **unowned drift** and must not be "fixed" opportunistically:
  the Landing copy pin (`2b87e8ef`, 2026-10-04), and two `tests/test_engineering_lab_api.py`
  pins broken by the new `/api/lab/engineering/n-atlas/*` mutating endpoints (`72432353`)
  and by `require_auth` → `require_lab_auth` (`f96d5fd2`, PR #353). `api/lab_routes.py` is an
  authority surface in `LAYER_MAP.py` and carries the Lab mutation boundary, so repairing
  those two is an authority-boundary change — sovereign-only. Propose; do not execute.
- At the reconciliation commit `05e031a1` (2026-10-04) neither `deploy/n-atlas-server/Dockerfile`
  nor `.github/workflows/n-atlas-developer-lab.yml` existed (`git cat-file -e 05e031a1:<path>`
  → absent) and the CP10 `LEGIT` list had no `deploy` rule, so the seven-node delta is **drift
  after** the reconciliation, not debt it chose to ignore. A fixture-vs-live gap on `main` is
  therefore not automatically a stale fixture — date the surfaces before classifying it.

## Baseline-fingerprint guard: wiring is runtime-proven, scope is fixture-only (gate-hygiene)
- The wiring is no longer a source-level claim. At branch head `26aa0d9a` run **`37863051418`**
  (`event=pull_request`, `completed/success`) is the first execution of the guard under CI;
  before this branch `grep -rn baseline_fingerprint .github/workflows/` was **0 matches**, so
  the guard held only when a human invoked it by hand. All **7** check-runs on that commit are
  `completed/success`, and the PR is `MERGEABLE` / `CLEAN`.
- **Do not restate the scope overclaim this pass corrected.** The guard pins the *fixture* to
  hardcoded constants (`grep -nE "subprocess|pytest\.main|--collect"
  tests/test_baseline_fingerprint.py` → nothing); it does **not** measure live. Measured at
  `24a00f85`: live suite 17 failing/error nodes vs fixture 10, guard green on both trees. A green
  guard is therefore **not** evidence that the recorded set describes live debt — the
  live-measurement gap is a recorded, non-executed follow-on.
- The `+14 passed` a branch adding one workflow file carries is **not** a regression signal:
  three generic suites iterate `.github/workflows/*.yml` and gain passing nodes by construction
  (1809 → 1823). Compare the failing/error node **set**, never the totals.
- The `tests/test_engineering_lab_api.py` pins (2) and the Landing-copy pin are **unowned drift**,
  not fixture debt. Repairing the Lab ones edits `api/lab_routes.py` — an authority surface
  carrying the Lab mutation boundary — so it is sovereign-only and was proposed, not executed.



## The P1-A boot-syntax guard was real but executed by no gate (gate-hygiene)
- `tests/test_boot_syntax_boundary.py` (PR #297, `8d2d251a`) makes the P1-A guard
  continuous: `api/main.py` and every tracked Python file must `compile()`. Measured at
  `f9ced6b6`, `grep -rn test_boot_syntax .github/workflows/` returned **0** - it ran only
  when a human invoked the suite by hand. `api/main.py` is named by exactly one workflow
  path filter (`n-atlas-developer-lab.yml:12`, three named tests), and the CP10 workflow
  is filtered to `web/public_prism/**`, `spiral_grove/**`, `lab/**`, `api/lab_routes.py`
  and named test files, so a P1-A-shaped boot break runs the guard nowhere. This is the
  same "a guard no workflow executes is decoration" class already closed for
  `test_baseline_fingerprint.py` and `scripts/baseline_preflight.py`.
- **A wiring filter for a whole-corpus guard must select the corpus, not a file list.**
  The guard's domain is every tracked `.py` file (556 at `f9ced6b6`); a `paths:` list of
  a few files omits the tree where the next boot-broken module lands. Use `**/*.py` plus
  `*.py` (a leading `**/` also matches root). `tests/test_boot_syntax_ci_wiring.py`
  derives the domain from `git ls-files -- '*.py'` at test time rather than restating it,
  so a new module is judged by the same rule. Its glob is a real glob->regex translation
  (`**/` -> `(?:.*/)?`), not a segment-count match - a naive matcher both misses root
  files and passes incomplete filters.
- **The boot guard uses `compile()`, not `import`**, so its CI job needs no application
  dependency (only `pytest` + `pyyaml`): a dependency gap cannot be misreported as a boot
  break. Keep it that way when wiring similar syntax guards.
- Prove the wiring bites with a **live** negative control, not a synthetic one: replace
  `**/*.py` with `api/main.py` in the working tree and the coverage test must fail.

## SPA-mode alias observation — an Accept header decides what the harness reads (gate-hygiene)
- `scripts/gate2_production_observation.py::head()` fetched the canonical alias with
  **no** `Accept` header. `api/main.py::root` serves the single-page app only when the
  request is a browser navigation: otherwise it returns the tiny liveness JSON
  (`{"status":"Arkadia Rebirth online",...}`, ~40 bytes). The harness therefore measured
  the **liveness payload, never the SPA** — and because the minified marker strings live
  only in the bundle, every marker, including the SG-04 `activity-runtime-draft.v1:`
  mount, read `0` and printed a **phantom SG-04 regression**. Repaired with an explicit
  `BROWSER_ACCEPT` (`text/html,application/xhtml+xml,...`) on the fetch.
- **Dangerous direction.** A sentinel that defaults to "absent" turns a harness defect
  into a production alarm ("the mount was dropped again"), which is indistinguishable
  from the real regression it was built to catch. When a marker reads 0, first prove the
  fetch actually retrieved the artifact that carries the marker: check the response's
  `manifest`/asset name and byte size, not just HTTP 200.
- **A polarity-blind oracle launders a real fix.** `classify_marker_oracle` scored
  `all(count > 0)`, but the marker table deliberately includes a **control literal that
  must be absent**. A correct `0` for the control was scored as a violation, so a
  legitimately matched marker set could not read `VERIFIED`. The oracle must know each
  entry's expected polarity (`expect > 0` vs `expect == 0`; a control may print either
  ABSENT or a legacy ACCEPT value). Guarded by a **polarity negative control** —
  a control-literal observation that is *correct* under its declared polarity and must
  not be reported as a violation.
- **A retirement invalidates a state-pinning test.** `tests/test_gate2_alias_app_binding.py::`
  `test_live_root_config_names_a_known_frontend` pinned the *pre-retirement* root
  `vercel.json`. The Render reconciliation removed that file at `5a292e11`
  (2026-10-10). The test was made retirement-aware (call no root config a safe
  NON_BINDING observation; keep the real cross-frontend violation a failure). Repairing
  it removed the single failing node vs `main`.
- Measured at `07834232`: `ALIAS https://arkadia-qzu4.onrender.com/` → HTTP 200,
  `manifest assets/index-BzLymmg4.js` (892397 B), SG-04 `in deployed artifact: 1`,
  marker-set oracle → `VERIFIED (marker set observed in served artifact)`. The
  marker-list-stale guard still fires if a literal leaves source. `deployment build
  output observed` stays `BLOCKED` (deployment URL behind Vercel SSO) and production
  acceptance stays `NOT CLAIMED` — a harness that observes the served artifact is not a
  deployment-identity observation.
- Evidence: `docs/control-plane/evidence/gate2-render-alias-observation-01/`. PR #403.

## A path-filtered guard with no `workflow_dispatch` has no execution at a revision that does not touch its paths (route-composition acceptance)
- The composed-route contract `tests/test_solspire_route_composition.py` is executed by exactly
  one workflow, `.github/workflows/solspire-route-composition.yml`, which is path-filtered to
  `solspire/**`, `tests/test_solspire_route_composition.py`, `scripts/production_runtime_probe.py`
  and itself. Measured at `main` `3b74c19d`: it has **1** run on record (`38066134354` at
  `73fbb51a`, the PR #404 merge) and carries **no `workflow_dispatch`**, so any revision that
  changes nothing under `solspire/**` — including `3b74c19d` itself — has **no** route-composition
  execution, and the contract cannot be re-run against an exact revision on demand. Do not read
  the absence of a run as a pass: `grep -rn test_solspire_route_composition .github/` names the
  one workflow, and `status?head_sha=<full 40-char sha>` (never abbreviated) tells you whether it
  ran at the revision you mean.
- **Obtaining an execution at an exact revision does not require editing the workflow.** A
  workflow *that already runs the same test* can be dispatched at `ref=main`:
  `provider-routing.yml` runs `pytest tests/ -q -rEf --continue-on-collection-errors`, which
  includes the contract, and it is dispatchable. `POST .../actions/workflows/<file>/dispatches`
  with `{"ref":"main"}` yields a run whose `head_sha` is the current `main` SHA. Verify the
  contract's node is **absent from the FAILED/ERROR list**, not merely that the job exited 0 — a
  job can be red on unrelated pre-existing debt while the contract passed (measured: 22F/2047P at
  `c8abb28e`, contract absent from the failing set).
- **Repair the gap, then prove the repair at runtime.** Add `workflow_dispatch` to the dedicated
  gate, select the new wiring guard in both `paths` filters, and run the guard **inside** the gate
  so a rewrite of the gate is judged by itself. `tests/test_solspire_route_composition_ci_wiring.py`
  states the invariant generically over every workflow that runs the contract (runs it;
  dispatchable; filter names the contract file **and** `solspire/**`; step can fail) with a
  negative control per defect form. A dispatched run then proves the wiring end-to-end rather than
  asserting it in source — and, once the filter names the test file, the pull_request event
  triggers the gate too (observed on PR #408: `router-composition` = success).
- **`--collect-only` is how you attribute a `+N passed` delta.** A branch adding one test file
  gains exactly its node count; here `+7 passed` (1822 -> 1829) matched `--collect-only` -> 7.
  Compare the sorted failing/error **node set** across trees in the **same environment**, never
  the raw failure count: the local debt (105 nodes) differs from CI's (23) by dependency set at
  the same SHA, while `comm -3` on the node sets was empty on both `3b74c19d` and `c8abb28e`.
- **A mid-examination deployment move must be re-measured, not reconciled by argument.** PR #405
  merged while the first pass ran, advancing `main` `3b74c19d` -> `c8abb28e` and moving production
  with it (`/api/version` followed). PR #405 touched only `scripts/production_runtime_probe.py`'s
  `request_without_redirects` (the focused anomaly sub-probe), not the inventory/auth logic — but
  the inventory was **re-dispatched and re-derived** at `c8abb28e` anyway and came out identical
  (288 paths / 331 ops, 331/331 source match, same 40/98/9/6 classifications, 5/5 EDEN-OPS-02).
  Record the drift; keep the superseded pass as such rather than silently restating it.
- **`/openapi.json` is not an authorization oracle here.** The deployed document declares **no**
  `components.securitySchemes` and no per-operation `security` across all 331 operations, while
  98 of the 153 probed GETs return 401/403 at runtime (`security_declared == 0`). Establish the
  boundary from **live probes**, never from the schema; and read the anonymously-reachable list
  (40 routes, incl. `/api/keys`, `/api/provider-keys`, `/api/tts/keys`) as observed reachability,
  not a declared public contract. `ARKADIA_PROBE_LOW_PRIVILEGE_BEARER` is unset, so 401
  (unauthenticated) vs 403 (unauthorized) is **NOT TESTED** — record the limitation, do not claim
  the distinction.
- Evidence: `docs/control-plane/evidence/route-composition-acceptance-01/ACCEPTANCE.md`. PR #408.
- **A wiring guard must test *execution*, not *mention*.** The first cut of
  `tests/test_solspire_route_composition_ci_wiring.py` decided "this workflow runs the
  contract" by substring-matching the path in a step's `run` string — so
  `echo tests/test_solspire_route_composition.py` and even a comment passed it. Tokenise
  the command (`shlex`, comments dropped) and require an actual `pytest` invocation whose
  arguments contain the contract file *or its containing directory* (`pytest tests/ -q`
  executes it too). Also inspect the **whole** exemption path: step *and* job
  `continue-on-error`, plus step *and* job `if: false` — step-level alone lets a job-level
  `continue-on-error: true` hide an always-passing gate. Prove the tightened detector on
  the **real** workflow file (mutate the executing step to `echo`, and the job to
  `continue-on-error: true`; both must redden the guard), then restore it byte-identically.
- Corrected in PR #408 (second commit). Scope stayed the guard + record; the route
  inventory and authorization findings were not touched.
- **A guard that looks for the word `pytest` still has the mention-vs-execution hole.** Fixing
  the substring match to a token match is not enough: `echo pytest tests/test_solspire_route_composition.py`
  tokenises to `["echo","pytest",...]`, and a detector that accepts a `pytest` word *anywhere* still
  passes it. Require `pytest` to be the **invoked command word** — `pytest x` directly, or
  `python -m pytest x` (the token immediately before it is `-m`) — and the contract to be an
  *argument to it* (file, `file::test` node-id, or the containing directory). Prove it by mutating
  the **real** workflow file to the `echo pytest …` form and asserting the guard reddens, then
  restore byte-identically. (Applies to `tests/test_solspire_route_composition_ci_wiring.py`, now 24 tests.)
- **Acceptance vs configuration.** A read-only runtime endpoint can settle an acceptance question
  without a credential: `GET /api/lab/engineering/n-atlas/catalog` returns the **effective** N-ATLAS
  provider state (`{"status":"UNCONFIGURED","detail":"N_ATLAS_BASE_URL is not configured"}`), which
  is why a "genuine N-ATLAS inference" is BLOCKED rather than absent. Do not infer effective
  configuration from repository defaults or from a `N_ATLAS_*` env-var name existing in source.
- **Masked key metadata is a real, small disclosure.** `GET /api/keys`, `/api/provider-keys`,
  `/api/tts/keys` are unauthenticated by design and fall back to the process-global env key; they
  return `key[:4]+"****"+key[-4:]` (e.g. `AQ.A****FRAA`) — never the full secret, but a prefix
  and suffix plus provider-presence metadata. Adjudicate the payload (fetch it) rather than calling
  the endpoint "safe" or "a leak". Separately, `api/key_routes.py` write endpoints (`POST /api/keys`,
  `POST /api/provider-keys`, their `DELETE`/`PATCH`) resolve community targets via the same fallback
  — a source-level unauthenticated-mutation surface, runtime effect NOT TESTED, sovereign-only to repair.

## Acceptance-record currency: an inherited PR status can be stale, and a path-filtered browser gate leaves no observation at the new revision (AEAS-04)
- An inherited baseline said PR #409 was a *draft* with acceptance pending. It was already
  **merged** (merge commit `6115de9a` = `main`, 2026-10-10T20:23:29Z) before the pass began.
  Re-derive PR state (`pulls/{n}` -> `merged`, `merge_commit_sha`) before treating a "pending"
  status as current; a merged PR is not a PR to reconcile.
- The live canonical runtime tracks `main` automatically: at `main` `6115de9a` the live
  `GET /api/version` `source_revision` == `6115de9a` (Render `RENDER_GIT_COMMIT`), so source<->runtime
  consistency is a one-command check. The prior acceptance record measured `b58408ef`; a new record
  is needed whenever `main` moves, because evidence binds to a revision.
- `canonical-render-browser-smoke.yml` is **path-filtered** to `web/public_prism/**`,
  `web/console/**`, `api/frontend_routes.py`, `Dockerfile`, and itself. A merge that touches none of
  those (e.g. #409, a docs/test/guard change) fires **no** browser run, so the new revision has
  **no browser observation** until `gh workflow run canonical-render-browser-smoke.yml --ref main`
  is dispatched. Treat the absence of a run as unproven, not as a pass.
- **`/api/health` is not a backend route**; `/health` is (`{"status":"radiant"}`). A `404` for
  `/api/health` is correct, not a regression.
- **The key-management write paths are anonymous-reachable at the handler level, runtime-observed.**
  `api/auth.py::get_current_user` is an *optional* dependency that returns `None` (never raises), so
  `api/key_routes.py`'s `if not user_id:` fallbacks run for anonymous callers. Proven without any
  write: anonymous `POST /api/provider-keys {"provider":"__probe__","key":"x"}` -> `400 Unknown
  provider` (handler executed, provider validated), and anonymous `POST /api/keys {"key":""}` ->
  `400 'key' is required`, while a protected route returns `401`. A `400` (validation) rather than
  `401` (auth) is the tell that the handler ran unauthenticated. The write effect itself is NOT
  TESTED (no credential was mutated). Repairing it edits authorization -> sovereign-gated.
- The documented N-ATLAS external acceptance criterion is **two independent human testers**
  (`docs/submission/NAIC-2026-PS1-BETA-VALIDATION.md`, records A and B), both currently MISSING.
  A genuine governed inference (`RUN-*` -> `EVD-*`) satisfies *one* execution, never that criterion.
  At `6115de9a` the canonical route produced `RUN-766769015520` -> `EVD-e2203f62d506` with
  `response_sha256 f82de127...`, byte-identical to the CI external-beta evidence and the prior
  canonical run for the same prompt — three independent executions agree.

## A "provider outage" can be your own deployment's missing identity — and the public admission signal was there all along (gate-hygiene)
- The canonical N-ATLAS route returned `503` ("provider emitted error event with null/empty data")
  for ~45 minutes while the **GitHub Actions** runner and, later, **Render** succeeded on the
  identical `/generate` request. The failure was initially misclassified as a provider-wide
  ZeroGPU outage (`ENVIRONMENTAL`). It was **`ATTRIBUTABLE`**: the deployment's own environment
  lacked the provider credential. Measured 2026-10-10 at deployed revision `4f09b558` (==
  `origin/main`, `revision_conflict false`): after the operator added an HF credential to Render,
  `RUN-fefcc4967e1a -> EVD-29a396500a41` and `RUN-1480c94a1211` both completed (`terminal_event
  complete`); a same-instant sandbox control (no credential, **both** `curl` and `requests`) still
  produced `event: error` / `data: null`.
- **Do not let "works in CI" stand in for "works in the deployment."** They exercise different
  network positions and different environments. A green CI job is evidence about the CI runner,
  never about the product's egress. The differential is detectable in seconds: run the deployment
  route and a direct probe *in the same minute* and compare — a client-side differential with a
  live provider rules out a provider outage without any credential.
- **The ZeroGPU admission signal is PUBLIC.** `GET /api/spaces/<space>/events` needs no token and
  carries `event: stage` + `event: zero-gpu-count`. The forensics workflow read it **only under
  `HF_TOKEN`** and wrote `SKIPPED` otherwise, so the observability the incident needed was thrown
  away for want of a secret. It is now always captured (`space-admission.json`, echoed into
  `summary.json.space_admission`).
- **An endless SSE stream makes `response.text` a hang, not a read.** The pre-existing
  `get_text("runtime-events.txt", …/events…)` call was a latent hang: `/events` replays recent
  events then holds the connection open. The repair races a line cap and a deadline, and treats a
  per-read timeout as **"the buffered prefix is complete"** — not as a failure. A first cut caught
  the timeout as a `RequestException` and discarded everything already collected, so the artifact
  showed `stage: null, zero_gpu_count: null`: the fix measured nothing while the job stayed green.
  **Inspect the artifact, not the job conclusion**, when the artifact *is* the deliverable.
- **Attribute by same-instant control, and separate correlation from causation.** The credential
  was added *between* the failing and passing Render measurements, so the link is a temporal
  correlation, not a controlled A/B; the exact admission rule is **NOT TESTED**. Recorded
  unreconciled: the GitHub runner is admitted **without** any credential, so admission is **not
  solely token-gated**. A hypothesis disproved by experiment (the sandbox failed with `requests`
  too, killing the client-library theory) belongs in the record alongside the one that held.
- **Before "add a self-host runtime", check that one is not already tracked.**
  `deploy/n-atlas-server/` already serves an OpenAI-compatible `/v1/chat/completions` over
  `QuantFactory/N-ATLaS-GGUF`, selected by `N_ATLAS_PROTOCOL` (`openai_compatible` default) +
  `N_ATLAS_BASE_URL` (`lab/engineering_lab/gateway.py:191,437-439`). The gap was not
  implementation but a **contract pin**: `tests/test_natlas_selfhost_contract.py` now holds the
  gateway to the adapter's expectations with a negative control that proves the detector flags a
  missing route (it failed on first run and caught a wrong expectation in the test itself).

## Adding tests to a repository that pins the *whole* test corpus
- `tests/test_m02a_ci_gate_integrity.py` asserts every tracked path is admitted by
  `scripts/cp10_mutation_boundary_policy.py`. New test files and workflows are admitted by the
  existing rules (`tests/…`, `.github/workflows/…`), so no allowlist edit was needed — but run
  `printf '<path>\n' | python scripts/cp10_mutation_boundary_policy.py --judge` for any
  unfamiliar path before committing, rather than assuming.
- A new workflow adds passing nodes to the generic workflow-scanning suites by construction
  (`test_ci_gate_trigger_coverage.py`, `test_workflow_injection_boundary.py`). Compare the failing
  /error **node set**, never raw totals.


## Docker IS available in this sandbox — via `sudo`, not `dockerd` as the user (gate-hygiene)
- `dockerd` run directly as the unprivileged user fails: *"dockerd needs to be started with root
  privileges."* `sudo dockerd > /tmp/dockerd.log 2>&1 &` then `sleep ~14` starts it, and **every**
  docker call needs `sudo` (`sudo docker build|run|inspect`). Do not record a "no Docker available"
  limitation from a failed unprivileged attempt — retry with `sudo` before writing `UNAVAILABLE`
  into an evidence record. Two passes here downgraded a real defect to "NOT TESTED" on a false
  premise.
- **A `docker build` that exits 0 does not mean the image can start.** The n-atlas-server image
  built cleanly and died instantly at `docker run`:
  - base image declares **exec-form** `ENTRYPOINT ["/app/llama-server"]`;
  - the Dockerfile's **shell-form** `CMD` is appended to an exec-form ENTRYPOINT as *extra argv*,
    so the final command was `/app/llama-server /bin/sh -c "/app/llama-server -hf …"`;
  - llama-server exited with `error: invalid argument: /bin/sh` and the image **could never serve a
    request**. Docker's own build warning names the class: `JSONArgsRecommended`.
  - Repair: `ENTRYPOINT []` so the shell-form CMD is the whole command and `${PORT}` /
    `${N_ATLAS_MODEL_REPO}` still expand. Verified: model loaded, `listening on
    http://0.0.0.0:8080`, `/health` -> `{"status":"ok"}`, and a real `NAtlasAdapter.generate`
    returned `'OK'`.
- **Test the shipped adapter, not a hand-rolled curl.** Driving
  `lab/engineering_lab/natlas.py::NAtlasAdapter` end to end is what proves the OpenAI-compatible
  contract the product actually speaks; a `curl` proves only that *a* request works.
- **A test that freezes a shape can freeze a BUG.** An earlier revision of
  `tests/test_natlas_selfhost_contract.py` asserted the broken shell-form `CMD` "so a fix is a
  visible change" — which means the repair reddens the guard that was supposed to protect it.
  When you pin a shape you have not executed, say so in the test, and re-point it the moment you
  have evidence. Prove the pin bites by *removing the fix* and asserting the test reddens.
- **A runtime echo is not a safety mechanism.** Asked for `model="N-ATLaS"`, the self-host adapter
  returned `QuantFactory/N-ATLaS-GGUF:Q4_K_M` — the community quantization's own id. It is good
  that the identity leaked here, but an `EVD-*` record would still have carried
  `provider=n_atlas`; the **boundary**, not the echo, is what forbids substituting a derived model
  for the official one (`NCAIR1/N-ATLaS` is `gated: auto` and ships **no GGUF**).
- **Check the whole deployed unit's lineage before trusting its files.** `e074a63b` replaced
  `deploy/n-atlas-server/Dockerfile` with the upstream llama.cpp image and never `COPY`s
  `app.py`/`requirements.txt`; `grep -rn "deploy/n-atlas-server" .github/` is **0**, so nothing in
  CI builds the directory. Files that exist and pass tests can still be absent from the runtime.
- **Clean up your containers, and do not leave a daemon running** when the measurement is done.


## A dev-server browser gate cannot see a serving-path collision (AEAS-05)
- The CP10 gate (`sg-02-fe-2-v.yml`, step "CP10 browser route verification") drives the
  **Vite dev server** on port 5000. Vite serves the SPA for *every* path, so a route the
  console declares but the canonical origin cannot serve still reads **200** in CI. Measured
  at `main` `a58f0849`: the console declared its SolSpire surface at `path: "/solspire"`,
  the gate probed `/solspire` and logged `status=200`, and the job was green — while the
  canonical FastAPI origin returns `{"detail":"Route not found"}` (404) because `/solspire`
  is a reserved backend namespace (`solspire/console_router.py` `prefix="/solspire"`;
  `api/frontend_routes.py::_RESERVED_PREFIXES` refuses to serve the SPA there).
- **A dev server is not the serving path.** Any route assertion in a browser gate must be
  paired with an origin-level assertion, or it can only prove the bundle *mounts*, never
  that a route *resolves* in production. `tests/test_canonical_frontend_routing.py` now binds
  every declared surface path to the served SPA through `configure_frontends` (FastAPI
  origin), with a reserved-namespace negative control; `tests/test_aeas05_canonical_frontend_acceptance.py`
  binds the CP10 probe route to the declared surface table so the two cannot drift.
- The surface path moved to `/enterprise` (no top-level backend route; only
  `/solspire/enterprise/*` exists, under the reserved prefix). The `/solspire/*` **API
  contract is unchanged** — only the UI route moved. A second contract defect was measured
  live: `endpoints.solspireProjects` was `/api/solspire/projects` (404); the real path is
  `/solspire/projects`. **Probe declared contract paths against the deployed `/openapi.json`
  rather than trusting the endpoint map** — the console's `endpoints.ts` is a source claim,
  not a measurement.
- `/api/commune/resonance` is **POST-only**; a `GET` probe returning 404 is not a defect.
  Classify before repairing.
- Rollback doc staleness is a defect: `archive/frontend/arkadia-prism/README.md` still said
  the Dockerfile and `api/frontend_routes.py` "name the retired path `web/public_prism`",
  but after the cutover both name `web/arkadia_console`, so the documented rollback was not
  followable. Corrected, and a **rehearsal** recorded: at `main` `a58f0849`, `git mv` back +
  `pnpm install --frozen-lockfile` + build emits `assets/index-BzLymmg4.js` (890.33 kB) — the
  same bundle the last measured Production deployment serving Prism (`c8abb28e4ac0`) served.
  A recovery path that has never been executed is a claim, not readiness.
- `Vercel – console` / `Vercel – arkadia-prism` commit statuses are **`failure` on `main`
  itself** (measured at `a58f0849`), so a Vercel failure on a PR is pre-existing, not
  branch-caused. Confirm against `main` before attributing.

## A reserved-prefix denylist is not a collision oracle — scan the real route table (AEAS-05)
- A static `_RESERVED_PREFIXES` check proves a console surface is not on a *reserved*
  namespace, but it registers **no backend handlers**, so it cannot see a surface placed on
  a **real, non-reserved** route. FastAPI matches that handler before the SPA catch-all, so
  the surface serves **raw JSON** — the exact failure class the reserved-prefix test was
  written to prevent. Demonstrated: a `/dashboard` handler returns `{"backend":"json"}` at
  `200` on a synthetic app while the reserved-prefix guard stays green.
- **The synthetic-app test and the route-table scan are different properties.** Register a
  fake backend route to catch the collision shape; the correct oracle for "does this surface
  reach the SPA" is a scan of the **real** app's route table —
  `starlette` `Route.matches({"type":"http","method":"GET","path":p,...})`, skipping the SPA
  mount paths (`/`, `/{path:path}`). `tests/test_canonical_frontend_routing.py` now carries
  both, each with a negative control. Verified on the live table: all nine surfaces
  unshadowed, `/health` correctly reported shadowed (so the detector is not trivially true).
- **A guard that is silent on both the defect and its absence is not a guard.** The added
  control must fail on a planted defect (`/dashboard`) *and* stay silent on an unrouted path
  (`/enterprise`) in the same test.
- Served-artifact truth for the canonical runtime comes from the runtime's own revision
  probe: after the merge, `/api/version` `source_revision == main` **and** the served bundle
  is sha256-identical to a local build of that revision. The GitHub deployments API's newest
  **Vercel** Production record can predate the merge while the canonical **Render** runtime
  is already current — the two are different systems; do not read the Vercel record as the
  Render runtime's revision.
- `/solspire/projects` is the real, auth-gated backend contract (`401
  {"detail":"Authentication required"}`) — a UI route must never be placed on `/solspire`,
  which is reserved for that API.


---

## Active workstream amendment — Prism UI reconciliation overnight (2026-10-11)

**This dated addendum supersedes conflicting older UI-rebuild instructions and the older AEAS/Weaver hourly-pulse wording where it names Vercel as the production deployment target.** Historical text is retained for provenance; it is not the current instruction.

Read and follow `docs/control-plane/overnight/PRISM-UI-RECONCILIATION.md` on every Upper Hands Engineering Lab / Weaver / Hourly Weaver pulse. It is the current operational contract for reconciling the archived Prism UI with `web/arkadia_console/`. The present console is a scaffold relative to the archived Prism product; the goal is evidence-led feature and interaction reconciliation, not a blind archive restore and not acceptance of the scaffold as feature-complete.

Current starting main supplied and checked for this workstream: `1fd96e767575ade56e953a02fcf8f1db46073336` (PR #415 merge). Re-fetch live `main` and PR state on every pulse; this SHA is a starting observation, not a permanent pin.

### Current deployment boundary correction

The sole canonical production origin is `https://arkadia-qzu4.onrender.com` under ADR-016. The human reports disconnecting Vercel; three post-disconnect observations of the previously triggering branch-push / draft-PR event class produced no Vercel status/deployment, and a positive control demonstrated that the detector still observed the pre-disconnect behavior. Classify the tested event class as **VERIFIED**; provider-side settings themselves remain **REPORTED**, not directly inspected.

From this addendum onward:
- **Never deploy to, reconnect, promote, or accept Vercel as production.**
- Do not follow older pulse wording that instructs an agent to discover/deploy Vercel production.
- Treat an unexpected new Vercel deployment as a boundary regression: record exact evidence and stop for human review.
- No merge execution, production deployment, or acceptance is authorized to agents by the overnight UI workstream. Weaver's M1–M13 review is eligibility assessment only; all merges are performed by a human.

### Branch and review discipline

Keep `feat/prism-ui-reconciliation-overnight-01` as this reconciliation workstream's long-lived branch/PR. The accepted four-workstream plan runs alongside it: #423 owns shared shell/route integration, #420 opportunity/NovaNet feature modules, #421 Solariun/Knowledge OS, and #422 Arkana/Weaver/Lab. Read `docs/control-plane/parallel-ui/SHARED-CONTRACTS.md` on every pulse; respect its exclusive file ownership and integration protocol. Do not duplicate source changes already owned by another PR. GOV-03 and SHARED-CONTRACTS.md §9 define the canonical human-only merge-execution rule; Weaver may assess eligibility and prepare evidence only. Human authority over required approvals, production deployment, and acceptance remains final. Follow the route/suffix reconciliation, backend-contract reuse, archive-preservation, evidence, test, and stop conditions in both governing documents.

## A content-derived guard domain grows silently, and sibling PRs compose into a red `main` (gate-hygiene)
- `tests/test_prism_console_ci_wiring.py` (PR #435, merge `18a450d0`) derives the console-contract
  domain from `git ls-files` **at test time** and requires
  `.github/workflows/prism-console-contract.yml` to execute the whole derived domain. The gate names
  its guards **explicitly**, in three places (the `pull_request` `paths` filter, the `push` `paths`
  filter, and the executing step). Measured at `main` `17988afd`: derived domain **16**, gate
  executes **13** — three console guards merged after #435 entered the domain without entering the
  gate (`test_prism_opportunity_entry_flow.py` #430 `7b378cec`; `test_knowledge_projects_boundary.py`
  + `test_knowledge_timeline_boundary.py` #431 `bcc6a8b4`). The gate workflow failed on both of
  those push runs (`38146791182`, `38146795295`), and `main` was red.
- **This is a composition hazard, not a per-PR defect — no single pull request could have observed
  it.** #429 (`65403304`) landed *before* the guard existed, so it could not fail; #430 and #431 were
  branched from `f390526a`, before the guard landed in `18a450d0`. Every PR was green against the
  tree it was built on. When a guard's domain is **derived from the repository**, adding a matching
  file on a sibling branch composes into a red `main` even though both branches passed. A
  content-derived domain cannot be validated by the branch that adds a member to it — only by the
  composition.
- **Attribute by node identity, never by count.** The only failing/error nodes that changed between
  `f390526` (19) and `17988afd` (21) are exactly the two wiring-guard nodes
  (`test_a_workflow_executes_the_whole_console_contract`,
  `test_wiring_workflow_is_a_complete_gate_that_selects_itself`); full-suite node set sha256 at
  `17988afd` is `c2b6e0998382af6f3b75011f5fd8de899d966e68624211990eb2e3e0a3a8c5c4`. The guards
  themselves were never broken — all 279 tests in the gate step pass. The defect was purely
  **wiring/selection**.
- **Repair is bounded to the gate** (9 inserted lines, 1 file): the three guards added to both
  `paths` filters and the executing step. Prove it with a **live negative control** — remove one
  guard from the real step, assert both nodes redden (`2 failed, 17 passed`), restore
  byte-identically and assert `21 passed`. A synthetic fixture would not prove the detector reads
  the real file.
- **The recurrence risk is structural and was recorded, not repaired.** A hand-maintained list in
  three places drifts again on the next console guard. Executing the derived domain directly (a
  committed `scripts/run_prism_console_contract.py`, or `pytest tests/` with a derived `-k`) removes
  the class — but it widens an execution surface, so it is a separate bounded workstream for
  sovereign review. Discovery does not authorize execution.
- `git push` in this sandbox needs `git config credential.helper '!gh auth git-credential'` and
  `GIT_TERMINAL_PROMPT=0`; a bare push blocks on an interactive prompt. Evidence:
  `docs/control-plane/evidence/gate10-prism-console-contract-domain-completion-01/`. PR #439.

## A shallow clone fails four AGENTS.md adjudication nodes on *every* revision (gate-hygiene)
- Measured this pass on a `--depth` clone (`git rev-parse --is-shallow-repository` -> `true`):
  `tests/test_agents_md_encoding_adjudication.py` reports **4 failed, 13 passed, 6 skipped** on
  `main` `f390526` *and* identically on the branch head `b16d066` — the same four nodes:
  `test_live_file_verdict_matches_its_state`, `test_corruption_origin_is_re_derivable`,
  `test_cli_summarises_the_oracle_without_crashing`,
  `test_exit_code_does_not_call_a_divergent_clean_file_verified`.
- The cause is the **oracle revision**, not the working tree: `git cat-file -t 6c43218a48a4` ->
  `fatal: Not a valid object name`. `_rev()` returns `None`, so `oracle_checked` is `False`,
  `decidable_basis` falls to `"none"`, and `exit_code()` takes exit **2** instead of the
  exit **1** that `test_live_file_verdict_matches_its_state` demands for a mojibake-free file.
  The live file is clean (`cyrillic == 0`, `corrupted_lines == 0`); the *verdict* is what the
  shallow clone cannot reach.
- **Consequence for a regression claim:** when the baseline is measured in the same shallow
  clone, those four nodes sit in the failing set on *both* sides, so a node-set comparison is
  unaffected. Do not read them as branch-caused, and do not "repair" them — the repair is
  `fetch-depth: 0`, which is already the documented requirement for this guard's CI wiring.
- **A `+N passed` delta is still attributable by node identity.** This pass reproduced the
  branch's recorded fingerprint exactly: `main` `22 failed, 2342 passed, 22 skipped, 1 error`
  and branch `22 failed, 2368 passed, 22 skipped, 1 error`, with the sorted failing/error node
  lists hashing identically (`sha256 8bc3c64dd160c369687b55bdfdf2789e1fd98c3dbfdb68ea5a11720dc1de9e40`,
  23 nodes each, `comm -3` empty). The `+26` is the new wiring file's 21 nodes plus the
  generic workflow-scanning suites gaining nodes by construction.
- **An append that only adds lines leaves the AGENTS.md audit verdict untouched — but only
  when the oracle revision is reachable.** Measured on a shallow `--depth` clone:
  `scripts/agents_md_encoding_audit.py` reports `oracle_checked=False`,
  `decidable_basis="none"`, `cyrillic_before == cyrillic_after == 0`, exit **2** — identical
  on the committed blob and after an insert-only append. The counters that move are the
  audit's own derived ones (`lines` 1388 -> this file's current length, `clean_lines` 1130 ->
  +33, `non_ascii` 318 -> the count including the legitimate em dashes in this prose; Cyrillic
  stays 0). Record the *baseline* values and the *delta*, never the post-append absolute
  counts: a bullet that quotes its own file's length goes stale the moment it is edited, which
  is how the first draft of this bullet came to assert `1409` — a number nobody measured.
- **The decisive control is `git fetch --unshallow`.** Same file, same commit, oracle now
  present (`6c43218a48a4`): `oracle_checked=True`, `decidable_basis="oracle"`,
  `oracle_reproduced=True`, `oracle_alterations=[]`, and exit **1** — the clean-and-corroborated
  code, not 2. The same two AGENTS.md-facing suites move from `4 failed, 79 passed, 6 skipped`
  to `84 passed, 5 skipped` (adjudication alone: 4 failed -> 18 passed over the same 23 nodes).
  So exit 2 was *entirely* clone depth and the append was never implicated. `decidable` stays
  `False` even with the oracle because `cruft_delta_vs_oracle` is non-zero — **pre-existing
  on HEAD** (delta 4: six U+00A7/U+00B7 against the oracle's two). This bullet must name
  those characters by **codepoint**, never paste them: pasting them is itself what raises
  the delta (the first draft of this line moved it 4 -> 6). `decidable` and `exit_code`
  are different verdicts, and only the exit code carries the clean-file claim.
  Insert-only edits are safe here; a line *rewrite* of oracle-carried text is not.

## A broad-suite CI step can execute ZERO tests while its job stays green (gate-hygiene)
- Measured 2026-10-12 at `main` `850216fc`. `sg-02-fe-2-v.yml` step `CP10-B broader backend
  regression` runs `python -m pytest tests/ -q 2>&1 | tee cp10-backend.log` with
  `continue-on-error: true`. **The `continue-on-error` is not the defect** — a non-judging
  surface need not gate. The defect is that it also **executes nothing**: the session aborts
  at the CE-01/dependency collection error, so the step cannot even *report*. Runtime proof,
  run `38186457230` (`event=pull_request`, `conclusion=success`, head `12f8a0a6`):
  `##[group]Run python -m pytest tests/ -q 2>&1 | tee cp10-backend.log` immediately followed
  by `Interrupted: 1 error during collection`. Locally at `850216fc` a bare
  `python -m pytest tests/ -q` yields `1 skipped, 76 errors in 5.70s` — **zero tests**.
- **Consequence: two path filters reach no whole-suite execution at all.** `spiral_grove/**`
  and `lab/**` select CP10-B (which aborts) and do *not* select `provider-routing.yml` (the
  only other broad-suite surface). A PR touching only those trees runs no whole-suite step.
- **Do not conflate `continue-on-error` with the defect, and do not read a green job as a
  pass.** The check is: did the step *reach* the suite? Read the step log for
  `Interrupted:` / `no tests ran` before treating a broad-suite step as coverage.
- **Repair measured, not proposed blind:** `python -m pytest tests/ -q
  --continue-on-collection-errors` on the same tree completes in **124 s**
  (`88 failed, 1651 passed, 21 skipped, 96 errors`) instead of aborting. The flag hides
  nothing — the collection errors and pre-existing failures are still reported. One token in
  an already-selected file; it does not touch `continue-on-error`, so it cannot turn `main`
  red for debt it did not introduce. **`--continue-on-collection-errors` is the documented
  repair for this class and was the missing token here.**
- **Executes to selects is a two-condition invariant, and the second condition is the one
  normally skipped.** "A workflow executes this file" is not "a change to this file executes
  this workflow". Measured over the live tracked corpus at `850216fc`: of **255**
  `tests/**/test_*.py` files, **78** are executed by a gate a PR touching the file would
  trigger; **177** are reached only through a broad-suite step — and this defect is why 177
  is not automatically coverage. A file-targeted gate is not required when a real whole-suite
  surface covers the path; only an aborting or absent surface breaks that cover.
- **The directory-argument exclusion is unsupported.** `tests/test_gate_filter_selection.py`
  (PR #458) excludes `pytest tests/` from the executes-to-selects invariant "by design". This
  defect is the counterexample: a broad-suite step is the *only* execution site for 177 files
  and can execute zero of them. The three properties `tests/test_ci_gate_trigger_coverage.py`
  asserts (self-selection, `push`/`pull_request` filter symmetry, architecture-suite
  selection) are narrower than the class and notice none of this. A directory argument is a
  valid execution site only if it *reaches* the suite.
- **Runtime-verified, not prose:** the `steps.<id>.outcome` claim is now observed. Same run
  `38186457230`, the terminal enforcement step prints the literal string
  `test 'success' = success` **16 times** — the substitution is a constant, so the enforcement
  is self-satisfying. `steps.<id>.conclusion`, or an `if:`, are the workable forms.
- Evidence: `docs/control-plane/evidence/gate10-ci-coverage-reconnaissance-01/RECONNAISSANCE.md`
  (PR #461). The Defect-A repair is **proposed, not performed** — it mutates
  `sg-02-fe-2-v.yml` and needs sovereign authorization; discovery does not authorize execution.


## A fix you are authorized to write can land on `main` while you write it (gate-hygiene)
- The slice-08 escalation authorized a shared-substrate repair to `lab/observatory/git.py`.
  Between the pass starting at `main` `17988afd` and its push, `main` advanced **six**
  commits and merged its **own** equivalent repair (`eaea5162`, 2026-10-11T16:15:17+01:00:
  `_redact_remote_url()` + `tests/test_repository_remote_redaction.py` +
  `.github/workflows/lab-security-contract.yml`). The draft branch then conflicted on that
  file. **Re-measure the base before pushing an authorized change, not only before
  authoring it** - an authorization to fix a defect does not reserve the fix.
- **Do not rebase a duplicate over reviewed work, and do not force-push.** The contract's
  "do not expand scope" rule cuts both ways: adopting `main`'s version and re-proposing
  only the additive remainder is the correct reconciliation. Measured first that `main`'s
  redactor was *sound* (the full edge-case matrix: `user:token@`, bare `token@`, a password
  containing `@`, `ssh://`, SCP-style `git@host:path`, port/query/fragment, and
  credential-free URLs returned unchanged) - then left it alone.
- **A returned value is not a reading.** `main`'s `repository_state()` returns only the
  redacted string, so a consumer cannot tell the configured remote from a rewritten one;
  `remote_redacted` is now derived by comparing raw vs redacted (`bool(remote) and redacted
  != remote`), so a **credential-free remote truthfully reports `False`**. A hardcoded
  `True` would be the same defect as the blanket `values_redacted` flag it accompanies.
- **Scope a blanket flag by naming what it covers.** `security.values_redacted: true` is set
  only by `security_observations()`, which classifies *file paths* mentioning credential-ish
  names and has never inspected `repository.remote`. Adding `redaction_scope:
  "security.observations"` plus a separate `remote_userinfo_redacted` states both facts
  instead of letting one flag imply the other.
- **Extend the test file a judging gate already runs; do not add a parallel one.** `main`'s
  `lab-security-contract.yml` already executes `tests/test_repository_remote_redaction.py`
  in a step with no `continue-on-error`, so extending that file needs **no new workflow**
  and no new wiring guard. Runtime-proven: run `38153892202` logged `14 passed in 2.81s`
  (14 = `main`'s 7 + 7 added) - read the step log, not the job conclusion.
- **`weaver/recon.py::git_identity` still returns the raw remote** (measured on `main`); it
  reaches `weaver/analysis.py:122` via `build_context_packet`. The Weaver workbench is not
  served by the canonical runtime (`grep -rn workbench api/main.py` -> 0), so exposure is
  local-operator only. Recorded as a separate bounded change, **not** repaired under an
  authorization that named `lab/`.
- **`test_ci_gate_trigger_coverage.py::test_push_and_pull_request_filters_are_identical[openapi-security-metadata.yml]`
  fails on `main` `7097d6a4` itself** (`1 failed, 74 passed`), identically on the branch.
  Pre-existing, not attributable, not repaired.
- Measured at `7097d6a4` (base) / `2488f133` (branch): failing/error node set
  `6cd8bea1f7a4387f716e766a22704954b8bafd363396e95b12a0b02b80fc5dac` (20 nodes) **identical**
  on both; `+7 passed` == `--collect-only` 7 -> 14. Evidence:
  `docs/control-plane/evidence/security-lab-remote-userinfo-redaction-01/`. PR #451
  (draft); PR #448 closed as superseded.

## A guard that prints a verdict but does not act on it is not a guard (gate-hygiene)
- `scripts/lane_state.py --check` compared the snapshot's `base_main` against live `main` and
  **exited 0 regardless**. The freshness comparison was a print, not a decision, so a snapshot
  measured against a superseded `main` passed silently — the exact staleness that makes every
  currency claim in `docs/control-plane/parallel-ui/AGENT-0N-*.md` unsound. A surface that
  computes the right answer and then discards it is worse than no surface: it manufactures
  confidence.
- **A snapshot that cannot answer its own central question is undecidable, not lenient.** Lane
  1's `merged_prs` held bare PR numbers, so "is this PR merged?" was not derivable from the
  snapshot alone. Schema `arkadia.lane-state/1.1` stores `{number, merge_commit_sha}` objects
  with **full-length** SHAs; `_liveness_findings` then decides merged-ness by
  `git merge-base --is-ancestor <merge_commit_sha> HEAD`, i.e. by repository ancestry rather
  than by trusting a field the snapshot itself wrote.
- **A liveness oracle changes the checkout's requirements.** An ancestry-based check on a
  depth-1 clone reports every PR undecidable, which reads as a pass in exactly the direction the
  check exists to catch. The workflow carries `fetch-depth: 0`; the guard needs it.
- **Abstain rather than claim parity.** When `main` is unresolvable the guard prints `unknown`
  and neither passes nor reports drift. An unprovable freshness is not a pass.
- **The node count is the attribution, and a stale number is a defect to correct.** The evidence
  doc recorded `15` nodes / `+22` / `2 failed, 13 passed`; re-measured at this head it is `23` /
  `+30` / `2 failed, 21 passed`, and the `+30` decomposes as 23 new nodes plus 7 the generic
  workflow-scanning suites gain by construction from one new workflow file. Re-measure, then say
  which value supersedes which — do not reconcile the two.
- **Textual composability is not semantic compatibility.** Of 55 paths touched across 10 open
  lane PRs, 4 are touched by more than one PR. `git merge --no-commit --no-ff` in a detached
  worktree showed **zero** conflicted paths for both contended pairs, which proves only that the
  trees merge cleanly. Whether the composed tree passes its gate is a separate measurement.
## Composition is a branch merge, not a single-file patch (parallel-lane gate-hygiene)
- Two open PRs in the same lane can touch the same test file without conflicting. Verified here:
  `#538` (`solspire/buyer_recon.py` + `tests/test_prism_opportunity_entry_flow.py`) and `#492`
  (`feat/prism-next7-02-pipeline-strip`, which rewrites the opportunity/NovaNet frontend and appends
  to the same test file). `git merge --no-edit <#492 head>` onto the #538 branch in a detached
  worktree produced **zero unmerged files**, and the composed entry-flow module is **83 passed**.
- **A one-file patch is not a composition.** Applying only #492's diff of that single test file read
  `7 failed / 37 errors` — not a conflict, but the missing frontend (`ProspectEntryForm.tsx`,
  `ProjectOpportunityRadar.tsx`, the `novaNet/**` components) that #492's new assertions exercise.
  A partial tree produces failures that look like a merge problem and are not one.
- **Diff against the other PR's own merge base, not against your HEAD.** `git diff HEAD <other-head>`
  silently reverts every unrelated `main` advance between the two branches, so the patch you test is
  not the patch the other PR contains. Check with
  `git merge-base --is-ancestor origin/main <other-head>`; when it fails, use
  `git merge-base origin/main <other-head>` as the base.
- **`git apply --3way --check` is textual only and passes on a semantically broken composition.**
  It exited 0 on the bad probe above. It answers "do the hunks land", never "does the tree work".
  Compose the branch and run the tests.
- Prefer `git merge --no-edit` on a worktree over patch surgery: it is the operation the human will
  actually perform, and it reports conflicts by file rather than by hunk.
## Residual recovery: a closed PR's fix can be half-landed, and the missing half is the guard (gate-hygiene)
- PR #482 was closed unmerged, and its headline fix (`fetch-depth: 0`) **is on `main`** (landed
  separately by `b287659e`). Treating "the fix is already there" as "the residual is resolved"
  is wrong: the *guard* was never landed, and running it against live `main` fails **2** nodes
  (`test_a_workflow_selects_itself_and_the_guard[provider-routing.yml]`,
  `test_a_workflow_selects_every_input_its_guard_reads[provider-routing.yml]`). Re-run a
  recovered guard against current `main` **before** deciding a residual is already present —
  the guard is often the only artifact that still carries the defect.
- The residual was a `paths:` filter omission, not a `fetch-depth` omission. `provider-routing.yml`
  executes `tests/test_agents_md_encoding_adjudication.py`, which reads `AGENTS.md`, yet
  `grep -rn "AGENTS.md" .github/workflows/` matched only **comments** — so an `AGENTS.md`-only
  commit ran no whole-suite gate anywhere in the repository. A workflow's `paths:` filter must
  name every **input** its guards read, not just the test files it runs.
- The `#553` variant is not a competing repair. It failed the same 2 nodes on the same tree with
  a differently-named assertion — same defect, different detector. Compare variants by the
  **defect** they detect, not by their assertion text or their PR titles.
- **`clone_is_shallow()` on `lane_state.py` was missing, and the fail-open shape is why it
  matters.** A truncated checkout and a rewritten `main` both reach the same non-ancestor branch
  and emitted the same finding ("was main rewritten?"). Worse, in `_liveness_findings` a merge
  commit that is **present but unwalkable** has `commit_is_present == True` (so the absent-object
  guard does not fire) while `--is-ancestor` exits non-zero (so a naive reader concludes "not
  merged") — the harness reported **nothing** for a stale open-claim on a genuinely merged PR.
  Two conditions needing opposite responses (fetch history vs. re-measure the lane PRs) must not
  share one verdict.
- **Disable the behavior at its definition, not at a call site.** A negative control that patched
  `if clone_is_shallow(...)` to `if False` reddened only one node, because the two call sites in
  `_freshness_findings` and `_liveness_findings` share the same indentation and the `str.replace`
  hit one of them twice. Patching the function body to `return False` reddened **both** intended
  nodes. When a repair has several call sites, prove it through the shared definition.
- **A repair that splits a verdict must keep the original verdict alive.** The controls that
  matter here are the *positive* ones: under the disabled split, the rewritten-`main` case still
  says "rewritten" and the full-clone stale claim is still reported. A guard that only proves the
  new branch is a guard that may have swallowed the old one.
- **"Approximately 15 residual lines" is not a specification.** #499's load-bearing change is
  `TERMINAL_DONE` losing `merged`, which decides *when a merge becomes authoritative* — squarely
  the directive's mandatory human-review gate. The repository had already classified it: the
  decision record on `main`
  (`docs/control-plane/evidence/gate07-trajectory-status-vocabulary-decision-01/EVIDENCE.md` section 5)
  says the candidate repairs "are not behaviour-equivalent" and the choice "decides an authority
  question". Read the existing decision record before re-deriving a governance question from
  scratch — and record `merged_acceptance_pending` as **already present** when the guard behaviour
  exists under different vocabulary rather than as "blocked".

## A one-way prefix strip makes a served-path oracle wrong in both directions (gate-hygiene)
- `tests/test_console_endpoint_registry_contract.py` decided "is this advertised `contract=` string
  served?" by stripping a leading `/api/` from the **advertised** value only
  (`value[4:] if value.startswith("/api/") else value`). A one-way prefix removal is not a
  normalization — it is a *falsification* in the direction it was not written for.
- Measured at `main` `b5bc34cb`, wrong both ways: a **served** route advertised with a page-local
  parameter name (`/api/lab/engineering/sessions/{id}/execute` vs the served `{session_id}`) read
  as **unserved**, and an **invented** `/api/solspire/proposals` read as **served** by collapsing
  onto its real bare twin. `grep -rn '"/api/solspire' api/ solspire/` -> no match; the mount is
  `/solspire`. The false negative is the dangerous one: a guard whose whole job is catching an
  invented endpoint must not manufacture a match by removing the prefix that made it invented.
- **A guard that keys its extraction by file judges only one literal per file.** The extractor fed
  the oracle via `found[name] = match.group(1)`, so a page with four `NotYetWired` panels had
  **three** of them silently unjudged. Return *every* literal per file; a dict keyed by file is a
  last-one-wins race against the source order.
- **Parameter names are display copy, not contract.** Normalize `{...}` to a placeholder on **both**
  sides (`_param_normalized`) and keep `/api` significant on **both**, so the oracle compares route
  *identity*. Editing the page's parameter name to match the backend is a scope violation when that
  page belongs to another lane (`SHARED-CONTRACTS.md` §1) — record the drift instead.
- `RECORDED_ADVERTISED_DRIFT` fell 6 -> 1 on the repair: four entries had never been drift (they
  were artifacts of the one-way strip) and two are no longer advertised. A drift set that grows
  monotonically is the symptom; a *shrinking* set is what a correct oracle produces.
- Two negative controls, one per polarity, fail against the pre-repair shape and the file was
  restored byte-identically afterwards. `--collect-only` attributes the delta: 18 -> 20 nodes
  (+2) = exactly the new controls; the full-suite failing/error node set (9 nodes,
  `c280ddc616fe4f4e9110bf4e6b6e538783a83d3764148d8a6d7ac45f6e8bc46b`) contains **zero**
  endpoint-registry nodes.
- The console-contract gate derives its inventory (`scripts/console_contract_domain.py`) rather than
  restating it, so this guard is executed without editing the workflow: the CI step log reads
  `944 passed` / `30 passed`, not merely a green job. Evidence:
  `docs/control-plane/evidence/lane1-endpoint-registry-oracle-symmetry-01/EVIDENCE.md`. PR #588.

## `GH_TOKEN` can expire mid-pulse; the PAT secret is the working fallback (gate-hygiene)
- A pulse can start with `gh` authenticated and lose it partway through: measured this
  pass, `gh pr checks` returned `HTTP 401: Bad credentials` after several successful calls
  in the same session, and `gh auth status` then reported "The token in GH_TOKEN is
  invalid." The `git` push path was unaffected because it uses the credential helper.
- **Do not classify this as BLOCKED, and do not curl the stale env token to "prove" it.**
  `${GITHUB_PERSONAL_ACCESS_TOKEN}` was valid and answered `gh api user` -> the expected
  account. Recover with `export GH_TOKEN="${GITHUB_PERSONAL_ACCESS_TOKEN}"` and re-run the
  read. The token that fails is the ambient `GH_TOKEN`, not the session credential.
- An unset-`GH_TOKEN` retry does **not** help: with both env tokens removed, `gh` reports
  "You are not logged into any GitHub hosts", so there is no stored host credential to
  fall back on in this sandbox. The working value is the injected PAT, not a helper entry.
- Re-verify the final head **after** any such recovery: checks read before the failure are
  evidence about the head they were read at, not about the current one.

## `git add -A` sweeps SQLite sidecars whose family rule is missing (gate-hygiene)
- `economic_seams/engine.py` resolves its store under the **same** `SOLSPIRE_DATA_DIR`
  convention as the canonical SolSpire store, so a session that reaches it materialises
  the same SQLite family. `.gitignore` had `data/solspire_projects.db*` but **no**
  `data/economic_seams.db*`, so the sidecars were stageable — and lane commit `0bb4a18`
  ("Record the mid-pulse GH_TOKEN expiry and its working recovery") folded a **357 KB**
  rollback journal into the branch via a `git add -A`. The commit's own message is about
  something else entirely, which is the tell: an unrelated hygiene sweep carried it in.
- **The asymmetry is per-store, not per-extension.** `*.db` covers every database *file*;
  it never covers `-journal`/`-wal`/`-shm`. Each store needs its own family rule, so
  `tests/test_repo_hygiene_gitignore.py` now pins `ECONOMIC_SEAMS_FAMILY` (4 paths)
  alongside the existing SolSpire family. `git check-ignore --no-index -q` is the oracle,
  so any equivalent rule form satisfies it.
- **The load-bearing fix is the sandbox, not the ignore rule.** Ignoring hides the
  symptom; `conftest.py::_sandbox_economic_seams_store` rebinds `DB_PATH` (note: the
  engine uses the **unprefixed** name `DB_PATH`, not `_DB_PATH` like the SolSpire
  modules) and forces `ECONOMIC_SEAMS_DB`, so a later import agrees with the rebind.
  Measured: the five economic-seam test modules that previously left the journal behind
  now leave `data/` clean.
- Prove the guard with a **live negative control**: delete the `data/economic_seams.db*`
  line and exactly the three sidecar parametrizations fail (`*.db` still covers the base
  file); restore byte-identically and all 16 pass. A guard that reddens on all four or on
  none is measuring the wrong thing.
- **Check `.gitignore` family coverage before any `git add -A` in a hygiene pass**, and
  prefer explicit paths over `-A` when committing inside a lane branch.

## A hygiene guard can enter a content-derived gate domain and redden a file you never touched (gate-hygiene)
- Measured 2026-10-29 at `main` `b5bc34cb`. The `data/economic_seams.db*` `.gitignore` guard
  added to `tests/test_repo_hygiene_gitignore.py` names the `economic_seams` seam, so it entered
  the domain that `tests/test_economic_seam_ci_wiring.py` derives **at test time** (`git ls-files
  -- tests/` plus a needle scan). The `economic-seam-engine.yml` executing step **enumerates** that
  domain, so the guard was in the domain and executed by no gate: `21 passed` on `main`, `2 failed,
  17 passed` on the branch, with `_complete_gates()` returning `[]`. The failing file was one the
  change never touched. This is the composition hazard already recorded for the console-contract
  gate: **a content-derived domain cannot be validated by the branch that adds a member to it, only
  by the composition.**
- The gate's own header comment carries the contract — "a guard added, renamed, or removed reddens
  that judge until this step is updated in the same change" — so the repair is mechanical: add the
  guard to the executing step (1 line) and record provenance. No `paths` filter change was needed
  because it already selects `tests/**`.
- Prove it with a **live** negative control on the real workflow file (remove the guard from the
  step → both judge nodes return; restore byte-identically → 21 passed). A synthetic fixture would
  only prove the judge agrees with itself.
- Attribute by the failing/error **node set**, not the count: the two nodes are
  `test_a_workflow_executes_the_whole_economic_seam_contract` and
  `test_wiring_workflow_is_a_complete_gate_that_selects_itself`.


## A guard that reads the FIRST declaration when its contract says LAST stops judging a live lane (lane-doc-currency)
- `scripts/lane_state.py::declared_idle` compared the idle declaration against the **first** `_PR_RE`
  match while the sibling `declared_pr` — and `declared_idle`'s own docstring — specify **last-wins**.
  A doc carrying a pointer *before* the idle line and a newer pointer *after* it was reported idle, so
  the guard silently stopped judging a live lane. Reproduce with pointers at `[0, 51, 78]` and idle at
  `26`: pre-repair `declared_idle` -> `True` (reads the stale #121), repaired -> `False` (reads #11099).
  A shape with the idle line **outside** the pointer range does not reproduce the defect — the
  discriminating shape needs pointers on **both sides** of the idle declaration.
- **The oracle repair and the snapshot refresh are one atomic change.** Repairing `declared_idle` alone
  is green on `main` but red on the branch that owns the doc (`--check` exit **1**): `AGENT-01-SHELL.md`
  appends its own `**Active PR:**` pointer, so the corrected oracle finally sees lane 1 as live and then
  requires the doc to agree with a snapshot that still calls it idle. Adding the ownership line alone is
  red on **both** trees. Compose the matrix before choosing the slice; a variant that is green on `main`
  can be red on the tree that carries it.
- **A synthetic control that deep-copies live state is not hermetic.** `_state_with_open_lane` copied the
  live snapshot and overrode one lane, so a `deferred_to_pr` / `doc_guard` on *another* lane leaked in and
  failed a test the control never constructed. Clear the live disposition before applying the synthetic one.
- **`unassigned_open_prs` is written and printed but never judged.** `lane_state_refresh.py` writes it
  (line 289) and prints it (line 390); `grep -rn unassigned_open_prs` finds **no reader** in
  `lane_state.py` or its tests. The committed snapshot listed #587 there while #587 was merged and *was*
  `main` HEAD. A merged PR cannot be "unassigned open" — the field is a write-only artifact. Wiring it
  into a decision changes what the gate judges: a separate bounded workstream, recorded not repaired.
- **`check_lane_docs` returns `[]` when a lane's doc declares a PR the snapshot calls idle**
  (`lane 1: open_prs=[], unassigned=[588]`, doc declares #588 -> no finding). Recorded, not repaired.
- Lane 1's `LANE_OWNERSHIP` omitted `tests/test_console_endpoint_registry_contract.py`, so a Lane 1 PR
  touching its own contract test was classified unassigned and lane 1 stayed idle.
- Measured on PR #588 head `77ef6792`: lane suite **46 passed**, lane + wiring **58 passed**,
  `--check` exit 0, `--check --verify-live` exit 0 (`doc-guard lanes: ['2','3','4']; deferred: ['1']`),
  architecture **11 passed**, and the `lane-doc-currency` check-run itself **success** — the repaired
  guard is runtime-proven, not source-asserted. Full suite once: 8 failed / 3680 passed / 1 error, and
  the 9 failing/error nodes are **identical** to the same files on `main` `b5bc34cb` — zero regression,
  attributed by node identity.

## A snapshot field the guard never reads is a recorded fact, not a judged one (lane-doc-currency)
- `docs/control-plane/parallel-ui/lane-state.json` carries a `head_sha` per open lane PR, and
  `scripts/lane_state.py` never reads it: `grep -c head_sha scripts/lane_state.py` -> **0**. The guard
  compares the doc's `Active branch:` / `Active PR:` pointers against the snapshot **by position**, so a
  snapshot naming a **superseded but still full-length** head stays green. Measured negative control this
  pass: overwriting lane 4's `head_sha` with the real-but-stale `9d83ab3c` left `--check` at **exit 0**.
  A field that is derived and printed but never judged cannot detect the drift it exists to describe.
- **The field is structurally unjudgeable as a tip comparison, so the repair is not "compare it".** The
  lane-currency commit that records the tip *becomes* the tip: after pushing `12a44395`, live head is
  `12a44395` while the snapshot that commit carries names its parent `e4738a50`. Recording a head and
  then asserting it equals the current head is unsatisfiable for every such commit. A correct oracle must
  **scope** the claim (name the derivation instant, or compare against the head at `observed_at`) rather
  than compare it to the current tip. Do not "fix" this by adding a tip-equality assertion — it reddens
  every lane-currency commit, including the correct ones.
- **Re-derive, do not hand-edit, and update snapshot + doc in the same change.** `lane_state_refresh.py
  --write --base-main <sha>` is the derivation; hand-editing produces a snapshot that disagrees with the
  next refresh. Because a lane's `doc_guard` (`current` -> `deferred`) is a function of *whether its own
  doc is mid-repair on an open PR*, changing a lane's status without the snapshot in the same commit is
  the exact drift `tests/test_lane_instruction_doc_currency.py` exists to catch.
- **`unassigned_open_prs` is written and printed but never judged** (no reader in `lane_state.py` or its
  tests). A PR matching no lane's exclusive paths belongs there rather than being omitted — the derivation
  puts it there, so a committed `[]` that disagrees with the derivation is a real staleness even though no
  guard reddens. Note `doc_guard: "deferred"` is legitimate **only** while an open PR repairs that same
  doc; it is not a general-purpose escape from the currency check.
- Measured at `main` `d14c2598` / branch head `12a44395`: `--check` exit 0 and `--check --verify-live`
  exit 0 (`doc-guard lanes ['1','2','3']; deferred ['4']`), `tests/test_lane_instruction_doc_currency.py`
  **49 passed**, `tests/test_lane_currency_ci_wiring.py` **12 passed**, architecture **11 passed**, and all
  **17/17** check-runs on `12a44395` `completed/success` including `lane-doc-currency` itself. Docs-only
  change: the 10-node failing/error set
  (`69a6f8ab3d80f0317ec294c06f2d0a87cab8d2d1a6dd98eb3481862cec71990e`) is unchanged `main` debt.



## GOV-03 — Human-only merge execution; Weaver eligibility assessment retained (2026-11-16)

**Authorization:** explicit human authorization in the 2026-11-16 conversation.
**Canonical rule:** all GitHub pull-request merge execution is human-only. No agent, Weaver worker, scheduler, OpenHands process, provider adapter, or automation may execute a merge, enable auto-merge, or route around this boundary.
**Weaver's retained function:** assess candidate eligibility under the existing M1–M13 criteria and prepare a timestamped, exact-head merge-readiness report. Assessment is advisory evidence only; it is not permission, authority, approval, or execution.
**Runtime:** `weaver/execution_adapter.py::ForbiddenMergeAdapter` remains the refusal boundary. The worker contract records `merge: human_only`. No replacement merge adapter or merge-capable credential is authorized.
**State vocabulary:** `ELIGIBLE_TO_MERGE` means only that Weaver's assessment found the candidate eligible for human consideration. `HUMAN_AUTHORITY_REQUIRED` means evidence is missing, stale, contradictory, or the change is reserved. `MERGED` may be recorded only after GitHub independently confirms a human-performed merge. An eligibility report must never emit or imply `MERGED`.
**Required controls:** no direct push to `main`; no force-push; no bypass of branch protection, required reviews, checks, merge queues, or CODEOWNERS; no waived approval; no self-approval. Unknown, stale, unavailable, or contradictory evidence fails closed. Required human approvals remain mandatory.
**Reserved human decisions:** constitutional or identity changes; authority-model and approval-enforcement changes; K15/K3; scope expansion/exceptions; security/privacy decisions requiring sovereign judgment; deployment/provider/configuration; and product/production acceptance.
**Non-effects:** this amendment does not merge any PR, change deployment configuration, activate a runtime capability, or accept any product state. This governance PR itself must be reviewed and merged by a human.

GOV-03 supersedes the execution-delegation language in GOV-01/GOV-02 and the corresponding sections of this contract. GOV-01's M1–M13 criteria are retained as the Weaver assessment rubric only. Where older text suggests delegated merge execution, this GOV-03 rule controls.

Lane ownership, the one-open-PR-per-lane constraint, branch protection, and the required-checks/reviews rules are unchanged by GOV-03. This amendment changes merge execution only; it does not authorize scope expansion, deployment, or acceptance, and a merge does not imply deployment verification or acceptance.

## A path-filtered gate's red can surface on an unrelated PR — the failing assertion can live in the base tree (gate-hygiene)
- PR #614 (Lane 1) carried a red `test` check that had nothing to do with its diff. `test` is the
  `economic-seam-engine` job; its `paths` filter selects `tests/**`, and #614 touched
  `tests/test_console_legacy_route_coverage.py`, so the gate ran and executed
  `tests/test_m02a_ci_gate_integrity.py`, which fails on **pre-existing `main` debt**:
  `arkadia-webview-poc/` is tracked but omitted from the CP10 allowlist.
- **Read the failing assertion before attributing it to the PR.** `gh pr checks <n>` names the
  check; `gh run view <run> --log-failed` gives the node and the message. The `test` check name is
  shared by many workflows — resolve it via
  `commits/<head>/check-runs` -> `details_url`, or
  `actions/runs?head_sha=<full sha>` -> `.path`. An abbreviated SHA silently returns zero runs.
- **The tree landed silently because no gate ran the invariant.** `arkadia-webview-poc/` arrived
  with PR #608 (`e67c1faf0a`) plus its own workflow, and touched neither `tests/**`
  (economic-seam-engine) nor anything in `sg-02-fe-2-v.yml`'s filter, so the CP10 completeness
  invariant never executed. `main` @ `f2a7158f11` carries only `weaver_evolution (skipped)`,
  `lane-doc-currency (success)`, `Full-history secret scan (success)` — no CP10 run at all. Same
  class already recorded for the console-contract and economic-seam domains: **a content-derived
  domain cannot be validated by the branch that adds a member to it, only by the composition.**
- **Repair the prerequisite on its own branch; do not widen the PR under investigation.** The fix
  is one allowlist entry (`r"|arkadia-webview-poc/"`, trailing slash so lookalike roots are not
  over-admitted) plus four companion pins in the `federation/` convention, opened as a separate
  gate-hygiene PR (#615) from `main`. #614's diff stayed untouched.
- **Prove the composition, do not assume it.** `git worktree add --detach <pr-head>` then
  `git merge <fix-sha>` — zero conflicted files, and the economic-seam domain reads **86 passed**.
  `git apply --3way --check` would have proven only that the hunks land.
- **A gate that judges its own rewrite is the strongest available signal.** #615's `validate`
  check *is* `SG-02-FE.2-V`, and it passes on a branch that edits
  `scripts/cp10_mutation_boundary_policy.py` and `tests/test_m02a_ci_gate_integrity.py`, both of
  which are trigger paths. `test` (economic-seam-engine) passes too, so the previously-red
  invariant is green in CI, not merely locally.
- The m02a guard was 3F/65P before and **72 passed** after; `--collect-only` 68 -> 72 (+4 = the
  new pins, measured per file rather than inferred from the delta). `tests/architecture`
  **11 passed**. Live negative control (entry removed from the real policy module) reddens exactly
  the 3 new pins + 3 completeness invariants, then restores byte-identically.
- Full-suite baseline at `main` `f2a7158f11`: 12 nodes, sha256
  `06fe4438aaddbbb8cf83da0343123057c3680a1d831ce911ceb0ac38e310d4aa` (9 pre-existing + the 3
  repaired). Attribute by node identity, never by count.
- **A green branch is not a merge.** #615 is `CLEAN`/`MERGEABLE` with 11/11 checks but stays a
  **draft**: OpenHands does not inherit Weaver's merge authority, and marking a PR ready because
  an agent finished a turn is prohibited. Merge order is human-only: **#615 first, then #614** —
  #614's `test` cannot go green until the failing assertion leaves the base tree.

## A lane snapshot that records its own PR open reddens `main` the instant it merges (lane-doc-currency)
- A lane PR's `lane-state.json` is committed *while its PR is open*, so recording that PR under
  `open_prs` is self-contradicting: the merge closes it, and the snapshot then claims an open PR
  that is `MERGED`. Measured on #614 (`main` `0c615bda`): left unrepaired, the merge reddens
  `lane-doc-currency` on `main` exactly as #610 did (merged `6b28ddba`, repaired by follow-up
  #613). The defect is structural, not a slip — the snapshot cannot be both "written by the PR"
  and "free of the PR".
- **`doc_guard` does not exempt the claim.** Measured against the live decision function
  `scripts/lane_state.py::_pr_state_findings` with #614 reported `MERGED`, all three values
  produced the same finding: `current`, `deferred`, and `idle` each returned
  `PR #614 (lane 1 open_prs) is recorded as open but is MERGED`. Only `open_prs=[]` returns `[]`.
  Do not reach for `doc_guard` as the repair; empty the claim.
- **The decision table is total.** `_pr_state_findings` iterates `claimed_open_prs(state)` —
  `open_prs` plus `deferred_to_pr` — and has no exemption for the snapshot's own PR. Do not
  add one: the self-reference is the defect, so an exemption would encode it.
- **Repair is re-derivation plus a no-self-pointer doc, in one commit.** Hand-editing the
  snapshot to `open_prs: []` works only because the post-merge derivation agrees; do it via
  `scripts/lane_state_refresh.py --write --base-main <sha>` so the two cannot disagree. The lane
  doc must then declare no active PR (`**Active PR:** none declared`) and leave lane status to
  the derived snapshot, otherwise `check_lane_docs` compares a doc pointer against an idle lane.
- **Prove it on the live function, not a simulation.** `--check --verify-live` cannot demonstrate
  the pre-repair failure while the PR is still open (the live API correctly reports it open).
  Drive `_pr_state_findings` directly with a synthetic `MERGED` record and the two snapshots
  (pre-repair blob vs repaired worktree); that is the control that discriminates. Then confirm
  post-merge that `--check --verify-live` exits 0 with **0** DRIFT findings on the merged `main`
  — the repair's whole purpose is that the gate stays green once the PR is closed.
- Lane 1 held no PR after the merge and no bounded, owned slice was outstanding that was not
  already a separate authorization question (`unassigned_open_prs` is derived and printed but
  judged nowhere; wiring it changes what the gate judges). Zero open PRs was reported as a
  deficit rather than filled with an unverified PR.

## A negative control must carry the field its classifier reads, or it tests the wrong branch (gate-hygiene)
- Driving `scripts/lane_state.py::_pr_state_findings` with a synthetic `MERGED` record, the first
  attempt omitted `merged: True` and produced
  `PR #614 ... has an unrecognised live state 'closed'; classified UNKNOWN, not a pass` — the
  **UNKNOWN** branch, not the MERGED branch the control existed to exercise. `pr_status` consults
  `record["merged"]` **before** `record["state"]` because GitHub returns `state == "closed"` for
  both outcomes; a record carrying only `state` is deliberately classified UNKNOWN. With
  `merged: True` present the same call returns the MERGED finding. Both outcomes are correct
  behaviour; only one is the control.
- **Consequence:** a control that silently lands on the UNKNOWN branch still returns a non-empty
  finding, so it *looks* like it proved the defect. It proves the classifier is suspicious of
  malformed input, which is a different property. Read the returned **message**, not its
  non-emptiness — the two branches share the "a finding came back" shape and differ only in text.
- Recorded because the first draft of this pass's PR body quoted the MERGED message while the
  command that produced it had emitted the UNKNOWN one. The quoted evidence was not the measured
  evidence. Re-run the control against the live function and paste **its** output; the merge commit
  in the message (`0c615bda`) is also the check that the right record was fed.

## GOV-04 — bounded merge delegation (ACTIVE 2026-11-24; PR #722)

PR #722 was human-merged at `fd0a4fdc081064b2074aab9e17b4c7841736dd9f`; GOV-04 is active. The designated reconciliation operator may merge only exact-head, eligible PRs through GitHub's normal protected merge API after every gate in `docs/control-plane/evidence/gov-04-bounded-merge-delegation/AUTHORIZATION.md` passes. Drafts require owner action to become ready; no silent conversion. Fail closed on stale, missing, or contradictory evidence. No auto-merge, direct/force push, protection/check bypass, deployment, or acceptance. The runtime worker actuator remains separately disabled and fail-closed.

GOV-03's historical human-only execution rule is superseded prospectively by active GOV-04 for the designated reconciliation operator, strictly within the canonical authorization record. Runtime worker merge remains disabled pending separate verified implementation.

## A tracked artifact turns a read-model leak into a published one (secret-hygiene)
- `weaver/recon.py::git_identity()` returned `git remote get-url origin` verbatim, and
  `write_context_packet()` persists that value into `data/weaver/context/current.json`,
  which `git ls-files` reports as **tracked**. So a token-bearing remote -- the documented
  remediation when a push credential expires -- was written into a file `git add` can
  publish, and the disclosure would then sit in history where no later edit withdraws it.
  Before calling a field "just a report", ask what consumes it and whether the consumer
  writes to a tracked path.
- The lab read model (`lab/observatory/git.py::repository_state`) already redacted this;
  the *persisting* writer did not. There were exactly two readers of the raw remote
  (`grep -rn "get-url" --include=*.py` -> 2 hits). Search for the **reader**, not for the
  concept: "we already redact remotes" was true and incomplete at the same time.
- **Promote one implementation, do not copy it.** `_redact_remote_url` became the public
  `redact_remote_url` in `lab/observatory/git.py` and `weaver/recon.py` imports it. The
  direction is already established (`weaver/console_adapter.py` imports
  `lab.engineering_lab.sandbox`) and `lab/observatory/git.py` is stdlib-only, so the recon
  path gains no application dependency (measured 0.17 s, no cycle).
- **Report the redaction as a reading, not a constant.** `remote_redacted =
  bool(raw) and redacted != raw`, so a credential-free remote truthfully reports `False`;
  a hardcoded `True` is the same defect as the blanket flag it would accompany.
- **The gate must be selected by every input its guard reads.** `lab-security-contract.yml`
  runs `tests/test_repository_remote_redaction.py` and named `lab/observatory/git.py` in its
  `paths` filters but **not** `weaver/recon.py`, so a weaver-only commit changed the guard's
  subject without executing the guard. Same class as the `AGENTS.md`/`provider-routing.yml`
  omission; add the input to both filters and keep them symmetric.
- Prove the writer with a **negative control at the definition**: monkeypatch
  `weaver.recon.redact_remote_url` to identity and the written packet must contain the
  token; reverting `git_identity` to the raw shape reddens exactly the two defect-detecting
  nodes (2 failed / 16 passed) and restoring returns 18 passed. A control that only asserts
  absence cannot distinguish a working redaction from a fixture that never reached the
  writer.
- Measured at `main` `034d8879` / branch `7e56c57e`: contract 14 -> 18 passed (+4 collected
  nodes), guards 246 passed, architecture 11 passed, CP10 `PASS`, and the full-suite
  failing/error node set **identical** (113 nodes,
  `2658c0e1f1a1a4637af112a5250b7f0757f3b5d41c8e3e115c88154ad8f873f1`). Evidence:
  `docs/control-plane/evidence/security-weaver-recon-remote-userinfo-redaction-01/`.

## Governed execution provider — the contract exists, dispatch is still not a route (EL-11)
- `openhands_compatible` in `lab/engineering_lab/gateway.py` remains a **label only**
  (`AGENT_PROVIDER`, line 43; no adapter registered, `describe()` returns `UNCONFIGURED`).
  Execution dispatch is a **different seam** from model routing; do not "wire up" the gateway
  label to make dispatch appear to exist. The seam is `lab/engineering_lab/execution_provider.py`
  (`arkadia.execution-provider/1`), `openhands_provider.py`, `dispatch.py`, and the composition
  root `api/execution_providers.py`.
- **Dispatch is not exposed as a Lab route, deliberately.** The Lab's mutation set is pinned by
  `test_lab_mutation_endpoints_are_exactly_the_lab_state_set`; adding one is a reviewable act,
  not a side effect of an adapter landing. Only a read-only observation was added:
  `GET /api/lab/engineering/execution/provider`.
- **Adding one Lab operation changes the composed-operation inventory.** The route moved
  `tests/test_openapi_security_production_contract.py` from 355 to 356 and reddened it. The
  repair is the file's own convention: name the new operation, assert its
  `x-arkadia-auth-boundary` classification (`firebase_bearer` via the router-level
  `require_lab_auth`), then move the count. Do not move the count alone.
- **Four status axes never collapse:** `configured`, `reachable`, `ready`, `verified`.
  `verified` is hard-coded `False` in the adapter — a healthy runtime, a reachable host and a
  completed execution are each *not* verification. An HTTP error means the host answered
  (reachable, not ready); only a transport failure is unreachability.
- **A provider cannot approve.** `sanitize_outcome` strips `approved`/`reviewed`/`reviewer`/
  `decision`/`production_deployed`, and the stripped **names travel on the outcome** so the
  ledger records the attempt instead of hiding it. Review exists only via
  `runtime.review_evidence`, which requires the session at `READY_FOR_REVIEW` — so `finalize`
  walks the session there through legal transitions only.
- **A non-reentrant `threading.Lock` plus a public accessor is a deadlock, not a slow path.**
  `api/execution_providers.py` held `_LOCK` and called `get_execution_provider()`, which
  re-acquires it: the first call in a fresh process hung forever. Fixed with `_provider_locked()`
  (caller holds the lock) — the same shape already recorded for the Gemini key pool. The guard
  runs first-use in a daemon thread with a bounded `join`, because a deadlock hangs the suite and
  a hang reports nothing.
- **An additive column needs its index created after the `ALTER`.** `el_runs.idempotency_key`
  is added by `ALTER TABLE`, and the partial unique index over it fails on an existing database
  if it sits inside the schema script. SQLite: `_migrate` creates it after the ALTER.
  PostgreSQL: `pg.ADDITIVE_COLUMNS` then `pg.POST_MIGRATION_STATEMENTS`.
- Idempotency is checked **before** the lifecycle and authority gates (a replay is a read of an
  existing record, not a new dispatch), while ownership stays subject-scoped. An *interrupted*
  dispatch (provider never reached) is retried on the same run.
- Config is explicit and fail-closed: `OPENHANDS_EXECUTION_BASE_URL` + `OPENHANDS_EXECUTION_TOKEN`,
  optional `OPENHANDS_EXECUTION_CAPABILITIES`. A bearer token over cleartext to a non-loopback
  host is refused at configuration time. Both are unset here, so the adapter reports
  `configured=False` and **no live runtime has been contacted** — every execution measurement is
  against the loopback fake (`tests/support/fake_execution_runtime.py`).
- This branch is **stacked** on `feat/durable-engineering-governance`: `lab/engineering_lab/pg.py`
  does not exist on `main`, so a PR based on `main` cannot contain this work.
- Sandbox note: this environment intermittently loses `~/.local` packages mid-session
  (`pytest`, `pydantic`, `fastapi`, `starlette`, `requests`, `jwt`, `cryptography`,
  `python-multipart` all vanished at different points). Re-run `pip install -r requirements.txt`
  rather than installing one package at a time, and re-check the interpreter before concluding a
  test failure is real.

### Principle — Configured is not Reachable is not Ready is not Verified (EL-11)

Named by the repository owner as a permanent Arkadia principle, not an implementation detail of
one adapter. The four facts are reported **separately** and must never be collapsed into a
single "the provider works":

| Fact | Question it answers |
| --- | --- |
| `configured` | is a base URL and credential present at all? |
| `reachable` | does a health request come back? |
| `ready` | does the runtime report itself able to execute? |
| `verified` | has an execution been independently checked? |

`verified` is hard-coded `False` in `describe()` until an execution has actually been inspected.
A healthy endpoint is not a compatibility claim; a completed run is not an acceptance. Collapsing
these four into one boolean is how a system manufactures confidence it has not earned.

Corollary, same pass: a provider cannot approve. Approval-shaped fields are stripped from the
provider's response *and their names recorded*, so the attempt is visible instead of hidden.

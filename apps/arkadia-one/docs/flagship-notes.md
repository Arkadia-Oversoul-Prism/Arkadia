# Arkadia One — Flagship Workspace Experience (ARKADIA-ONE-FLAGSHIP-001)

> **Later pass:** ARKADIA-ONE-FLAGSHIP-001 rebuilt the shell around a
> conversation-first rail, a project console and a context inspector. Read
> [`flagship-workspace.md`](flagship-workspace.md) for the current
> architecture; the notes below record the earlier pass.


## Starting point

- Repository: `Arkadia-Oversoul-Prism/Arkadia`
- Fresh `main` SHA at start: `879d479280be520c3954153d1a037a84c3921671`
- Application: `apps/arkadia-one/` (existing Arkadia One application)
- Baseline: `tsc --noEmit` clean, 143/143 tests passing, production build green.
- Baseline screenshots: `verification/flagship/before/` (1440×900, 1280×800, 1024×768, 390×844, 360×800, 430×932).

## What changed

### Design system (`src/index.css`, `src/workspace.css`)
- Centralized tokens: obsidian/graphite surface ladder, champagne-gold primary accent, subtle teal secondary, warm-white/silver text, spacing, radii, elevation, motion, layout widths.
- Typography scale for identity, title, section, body, metadata, labels, technical identifiers and code.
- Removed decorative glow/orb gradients from the workspace chrome; kept the restrained brand mark.
- Added `:focus-visible` outlines and `prefers-reduced-motion` handling.
- Existing MVP mission-panel styles preserved (appended unchanged) so no regression.

### Unified shell (`src/components/workspace/WorkspaceShell.tsx`)
- One DOM for all viewports: rail, dominant canvas, collapsible inspector.
- Desktop ≥1280px: three columns; inspector collapses independently.
- 1024–1279px: rail + canvas; inspector is a sheet.
- <1024px: canvas only; rail and inspector are independent full-height sheets with a scrim.
- Opening one sheet closes the other; Escape closes; focus moves into the sheet; Tab is trapped.
- Preserved all existing test ids and aria labels.

### Project onboarding (`src/components/ProjectSelection.tsx`, `src/lib/projectCreate.ts`)
- Replaced the zero-project dead end with a real creation form.
- Uses the existing canonical contract `POST /solspire/projects` (`{name, template_id:"enterprise", metadata}`); no new backend, no frontend project store.
- Client validation (required name, length limits), submission progress, backend error surfaced verbatim, success only after backend confirmation.
- After creation the canonical list is re-read and the server-confirmed project is selected once it appears in the refreshed list.
- Creating/selecting a project never creates a mission or authorizes execution.

### Inspector (`src/components/workspace/Inspector.tsx`)
- Grouped, collapsible sections: Scope, Execution, Capabilities, Evidence.
- Honest states: unavailable/not-recorded shown explicitly; no zero-value success claims.
- Preserved the "selecting a project does not create a mission" wording.

### Conversation (`src/components/conversation/ConversationCanvas.tsx`)
- Context-aware empty state with project/general distinction and starter prompts.
- Readable max-width, message hierarchy, composer hint retained.

## Verification

- `tsc --noEmit`: clean.
- Tests: 154/154 passing (143 baseline + 11 new: project creation validation/API/error paths, shell sheet exclusivity, first-project onboarding integration).
- Production build: green.
- Browser (Chromium, live local backend + Vite):
  - 6 viewports: 0 horizontal overflow, 0 console errors.
  - Mobile nav sheet opens/closes; context sheet opens; Escape closes; never two sheets at once.
  - Project creation against live backend: created, listed, selected, persisted across reload.
- After screenshots: `verification/flagship/after/`.

## Known limitations / external blockers

- No production deployment, no merge, no execution-permission expansion (per commission).
- Project creation uses the existing `template_id: "enterprise"`; the contract does not expose a user-selectable category, so no category field is shown.
- Backend tests were not modified (no backend change was required).
- Visual acceptance and human review remain with the human owner.

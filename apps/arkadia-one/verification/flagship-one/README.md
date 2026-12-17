# Arkadia One — flagship responsive and interaction evidence

**What this is.** Screenshots and measurements of the real Arkadia One
components (providers, shell, project console, inspector, lenses) mounted through
`apps/arkadia-one/harness.html` against deterministic local fixtures. It is
**harness evidence**, not an authenticated production acceptance run. No real
project, file, mission, authorization or execution record was created.

**Reproduce.**

```bash
cd apps/arkadia-one
corepack pnpm install --frozen-lockfile
python verification/capture.py          # starts Vite on :5199, captures, exits non-zero on a failed check
python verification/capture.py --json   # machine-readable summary
```

The script writes `report.json` next to the images. It fails if any viewport has
horizontal overflow, a console error, the wrong control surface for its width,
or fewer than eight inspector sections.

## Viewports captured

| Device | Viewport | Control surface | Overflow | Console errors | Inspector sections | File preview |
| --- | --- | --- | --- | --- | --- | --- |
| Small mobile | 360 × 800 | bottom bar, rail/context sheets | none | 0 | 8 | full-height, list replaced |
| Standard mobile | 390 × 844 | bottom bar, rail/context sheets | none | 0 | 8 | full-height, list replaced |
| Large mobile | 430 × 932 | bottom bar, rail/context sheets | none | 0 | 8 | full-height, list replaced |
| Tablet | 768 × 1024 | bottom bar, rail/context sheets | none | 0 | 8 | full-height, list replaced |
| Compact desktop | 1024 × 768 | rail + canvas, inspector sheet | none | 0 | 8 | list + preview |
| Desktop | 1280 × 800 | rail + canvas + inline inspector | none | 0 | 8 | list + preview |
| Large desktop | 1440 × 900 | rail + canvas + inline inspector | none | 0 | 8 | list + preview |

Measured by `capture.py` (`report.json`): `overflow_count: 0`,
`console_error_count: 0`, `failures: []`.

## Screenshots

Each viewport produces the same journey, prefixed by the viewport name:

| Suffix | What it shows |
| --- | --- |
| `01-conversation` | Landing surface: conversation-first rail, Arkana canvas, inspector |
| `02-nav-sheet` | (mobile/tablet) the rail as a full-height sheet with projects and account |
| `03-project-overview` | Project console: identity, canonical workspace, "where to work", coordination state |
| `04-files-list` | Files tab: search, list, upload, delete |
| `05-file-preview` | Rendered Markdown preview (mobile: full-height with a back action) |
| `06-artifacts` | Solariun artifact canvas: list, provenance, rendered decision record |
| `07-knowledge` | Knowledge OS: status metrics, corpus search, graph |
| `08-activity` | Project events timeline and the evidence trail |
| `09-missions` | The governed mission surface inside the project console |
| `10-context-inspector` | The eight-section context inspector (inline or sheet) |

Example: `large-desktop-03-project-overview.png`,
`standard-mobile-05-file-preview.png`, `standard-mobile-06-artifacts.png`.

## What the journey exercises

- Project selection from the canonical project list, then opening the project console.
- Each project tab: Files, Knowledge, Engineering Lab, Missions, Artifacts, Activity & Evidence.
- A file opened and rendered as Markdown (the list is replaced on mobile).
- Artifacts derived from a real assistant reply (decision record, table, diagram).
- Project events and the evidence trail from the canonical reads.
- The context inspector, in its inline column or as a sheet.

## Defects found and fixed during capture

| Finding | Resolution |
| --- | --- |
| React warning: a `key` was spread into JSX in the Markdown preview (`FilesWorkspace.tsx`) | key and className are now passed explicitly |
| Harness favicon request returned 404 (console error) | data-URI icon added to `harness.html` |
| The rail rendered the full mission-selection panel, crowding the conversation-first order | replaced with the compact `ProjectRail` |
| Mobile artifact header crowded the title behind the back/copy actions | header wraps; title first, actions below |
| A status pill wrapped mid-word on narrow screens | pills are `nowrap` |

## Not covered here

- Authenticated production journeys against the deployed API (needs a real
  identity and real records).
- Voice/read-aloud and conversation attachments — not implemented in Arkadia One
  (see `docs/flagship-workspace.md` §7).
- PDF byte rendering is exercised by unit tests and the file workspace, but the
  fixture PDF is a header-only stub, so no page image is shown in these captures.

# Arkadia One MVP refinement — verification evidence

Baseline: `1a5304f` (production baseline).
Branch: `feat/arkadia-one-mvp-experience-refinement`.

All screenshots were produced against a local, disposable test identity and a
controlled FastAPI-shaped mock. No production project, mission, authorization
or execution record was created.

## Screenshots

| File | What it shows |
| --- | --- |
| `before-390.jpg` | Baseline workflow at 390px: full UUID project cards, expanded diagnostics, "Deploy agent" and "Attempt before authorization" in the ordinary path. |
| `before-1440.jpg` | Same baseline state at 1440px. |
| `after-390-initial.jpg` | Refined first view at 390px: readable project cards, duplicate short ids, selected state, collapsed technical details. |
| `after-390-awaiting-authorization.jpg` | Mission created, execution blocked, results phase `AWAITING_AUTHORIZATION`. |
| `after-390-results.jpg` | Recorded run at 390px: awaiting human review, operations, targets, git status, evidence, artifacts, collapsed diagnostics. |
| `after-768-results.jpg` | Same recorded result at 768px. |
| `after-1440-results.jpg` | Same recorded result at 1440px. |

## Responsive and console checks

| Width | Document scroll width | Viewport width | Horizontal overflow | Console errors |
| --- | --- | --- | --- | --- |
| 390 | 390 | 390 | None | None |
| 768 | 768 | 768 | None | None |
| 1440 | 1440 | 1440 | None | None |

The baseline produced a favicon 404 at 390px. The refined app declares an
inline favicon, so the final run produced no console errors.

## Automated checks

```text
apps/arkadia-one: pnpm test
  4 files passed, 87 tests passed

apps/arkadia-one: pnpm run build
  tsc --noEmit passed
  vite build passed

repository root: pytest tests/test_arkadia_one_vertical_slice.py tests/test_cors_preflight_arkadia_one.py
  22 passed
```

The backend tests pin the server-side facts this surface depends on: a
project-bound session cannot execute before a human authorization, GIT_STATUS
is not a bounded-task operation, the repository observation requires a
session-scoped `git_status` grant, and the recorded authorization is
human-originated with merge/deploy prohibited.

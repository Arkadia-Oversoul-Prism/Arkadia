# Arkadia One MVP refinement — verification evidence

Baseline production commit: `1a5304f`.
Branch base: `c0b0fc9` (`feat(arkadia-one): refine MVP project-to-evidence experience`, #772).
Branch: `feat/arkadia-one-mvp-01-evidence-workflow`.

All screenshots were produced against a local, disposable test identity and the
local FastAPI backend. No production project, mission, authorization or
execution record was created.

## Screenshots

| File | What it shows |
| --- | --- |
| `before-390.jpg` | Baseline workflow at 390px: full UUID project cards, expanded diagnostics, "Deploy agent" and "Attempt before authorization" in the ordinary path. |
| `before-1440.jpg` | Same baseline state at 1440px. |
| `after-390-initial.jpg` | Earlier refinement at 390px: readable project cards, duplicate short ids, selected state, collapsed technical details. |
| `after-390-awaiting-authorization.jpg` | Mission created, execution blocked, results phase `AWAITING_AUTHORIZATION`. |
| `after-390-results.jpg` | Recorded run at 390px: awaiting human review, operations, targets, git status, evidence, artifacts, collapsed diagnostics. |
| `after-768-results.jpg` | Same recorded result at 768px. |
| `after-1440-results.jpg` | Same recorded result at 1440px. |
| `mvp01-390-initial.png` | Current branch first view at 390px: unnamed-project fallback, duplicate-name disambiguation, selected binding, readable operation availability. |
| `mvp01-390-results.png` | Current branch GIT_STATUS mission at 390px: `AWAITING HUMAN REVIEW`, persisted operation summary, changed paths, repository status, evidence. |
| `mvp01-768-results.png` | Same recorded GIT_STATUS mission at 768px. |
| `mvp01-1440-results.png` | Same recorded GIT_STATUS mission at 1440px with a two-column results layout. |

The `mvp01-*` screenshots resume a mission created in the local disposable
environment. The mission was created, authorized and executed through the
ordinary UI; the resumed view reads the session, run and evidence back from the
backend. No result is pre-populated by the frontend.

## Responsive and console checks

| Width | Document scroll width | Viewport width | Horizontal overflow | Console errors |
| --- | --- | --- | --- | --- |
| 390 | 390 | 390 | None | None |
| 768 | 768 | 768 | None | None |
| 1440 | 1440 | 1440 | None | None |

## Automated checks

```text
apps/arkadia-one: tsc --noEmit
  passed

apps/arkadia-one: vitest run
  4 files passed, 94 tests passed

repository root: pytest
  tests/test_arkadia_one_vertical_slice.py
  tests/test_cors_preflight_arkadia_one.py
  tests/test_engineering_lab_agent_loop.py
  tests/test_engineering_lab_dispatch_truth.py
  tests/test_runtime_worker_api_integration.py
  93 passed, 1 skipped
```

The backend tests pin the server-side facts this surface depends on:

- a project-bound session cannot execute before a human authorization;
- GIT_STATUS is a bounded read-only operation that runs on the canonical host
  git boundary without the isolated worker;
- execution requires a session-scoped grant that names `git_status`;
- a GIT_STATUS run persists one run and one evidence record, including the
  project reference;
- the repository observation route also requires a session-scoped `git_status`
  grant;
- the recorded authorization is human-originated with merge and deploy
  prohibited.

## Scope notes

- The application reuses the canonical console contracts for identity,
  projects, workspace, sessions, authorization, runs and evidence.
- Agent registration remains an internal prerequisite of mission creation.
- The ordinary workflow has no pre-authorization execution attempt, no deploy
  control, and no merge, push, commit or deployment authority.
- READ, LIST and GIT_STATUS are the only permitted operations.
- A finished run is rendered as `AWAITING HUMAN REVIEW`; only a server-recorded
  `COMPLETED` state is presented as human acceptance.

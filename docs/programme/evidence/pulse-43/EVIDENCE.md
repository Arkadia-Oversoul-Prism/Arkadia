# Pulse 43 evidence — composing the eight-open-head queue

**Bound move:** compose `#851`–`#858` into one exact head and measure it.
**Base:** `Arkadia` `main` `accd44b8a0afc6b77dcfea59171c41251bb1ce29`.
**Head:** the branch head recorded in the pull request (`prog/pulse-43-queue-composition-01`).
**Authority exercised:** none.

| Artifact | What it records |
| --- | --- |
| `composition-order.txt` | the eight merges in the order derived from the stack bases |
| `conflicts.txt` | which paths conflicted, what each conflict meant, and the resolution rule |
| `composed-paths.txt` | the 65 paths the composition changes (18 non-docs, 47 docs/evidence) |
| `full-suite-composed.log.txt` | the full-suite run on the composed head |
| `node-set-composed.txt` / `node-set-main.txt` | the 12 failing/error nodes on each tree |
| `regression.txt` | the `comm -3` comparison and the node-set sha256 |
| `collect-attribution.txt` | the `+73` collected-node delta, per file |
| `tests.txt` | the targeted suites, architecture suite, boot syntax, boundary inventory |
| `negative-controls.txt` | NC-1 (fixture is load-bearing) and NC-2 (F-1b survives composition) |
| `cp10.txt` | the mutation-boundary judgement over the composed diff |

**Headline measurements.**

- Composed full suite: **11 failed, 6419 passed, 34 skipped, 2 xfailed, 1 error**.
- Failing/error node set: **12**, `sha256 650b48ac…`, **identical** to `main` `accd44b8` in the same
  environment (`comm -3` empty) — zero regression, attributed by node identity.
- Contended platform/security suites: **158 passed, 1 skipped**; wiring suites **492 passed**;
  architecture **11 passed**; CP10 **PASS**.
- OpenAPI boundary inventory composed to **399** operations with **no drift** — the reclassifications
  (#852/#856) and the additions (#855/#857) are consistent on the same app.

**What this is not.** Not a merge, not a deployment, not an acceptance. `main` is not updated by
this evidence; G5 is unproven at this head until its checks are read, and G6's deployed leg, G7 and
G8–G10 remain open.

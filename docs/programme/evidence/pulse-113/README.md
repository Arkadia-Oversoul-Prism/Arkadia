# Pulse 113 evidence — the whole-suite gate now judges the merged result

Every file here is a captured command output, not a retyped conclusion. Measured at `main`
`c49f6e6dd1e72d6aa4fa59670efc06942353ed4e` and on the branch built from it.

| File | What it shows |
| --- | --- |
| `boundary-inventory.txt` | every workflow that judges a pull request and declares **no** `push` trigger: **6 of 65** before the repair, **5** after, with `provider-routing.yml` the one repaired |
| `self-comparison-proof.txt` | on the real repository `git merge-base origin/main origin/main` **is** `origin/main`, so the pre-repair push-side resolution compared a tree with itself; the shipped rule refuses that value with exit **2** |
| `workflow-invocation.txt` | the workflow's own argument form, executed: push → baseline = the replaced commit; dispatch at the tip → its first parent |
| `guard-repair.txt` | `79 passed` over the two guards, with `--collect-only` node attribution (15 new + 64) |
| `negative-controls.txt` | two controls on the **real** workflow file, each reddening the expected nodes, then restored byte-identically (`sha256 26c8e043…`) |
| `adjacent-guards.txt` | `637 passed` across every workflow-scanning guard, `tests/architecture`, and the register guards |

## What is not here

- **No post-merge execution.** The `push` trigger starts working when a human merges this branch.
  Nothing in this directory is an observation of that run.
- **No full-suite node-set delta.** One full-suite baseline run on `main` was started and did not
  complete inside the cycle; the regression claim is scoped to the affected domain (716 nodes across
  the two files above), not to the whole corpus.
- **No CI verdict.** G5 for this head is read after the push and is unproven until then.

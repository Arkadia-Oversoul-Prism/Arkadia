# D9 — Offline finish-line demonstration

## The question

Can an ordinary engineering instruction become a human-authorized,
deterministically applied and independently verified change through Arkadia's
actual production path?

## The answer

**Yes — with one caveat stated plainly: model generation was not exercised.**

Every step below ran through production components against a disposable git
checkout. No network, no push, no deployment, no merge. Reproduce with
`python3 scripts/d9_offline_demonstration.py`; the machine-readable artifact is
`demonstration.json` beside this report.

## The path that ran

| Step | Component | Result |
| --- | --- | --- |
| instruction | `conversation_execution.build_request` | preview persisted |
| authorization | `authorization_service.approve` | granted by the owner |
| proposal | producer (deterministic fixture) | patch-shaped, writes nothing |
| application | `execute_approved` → `run_transaction` → `run_authorized` → `apply_bound` | exact bytes written |
| verification | `verify_applied` | clean |
| publication | capability gate | `CAPABILITY_REQUIRED`, publisher never called |

## Twelve assertions, all passing

1. **`undeclared_repository_refused`** — the request was rejected before the
   repository was attached (`APPROVAL_REPOSITORY_NOT_DECLARED`). No implicit
   attachment.
2. **`no_mutation_before_authorization`** — checkout state identical before and
   after the preview was persisted.
3. **`exact_approved_bytes_applied`** — `session.py` on disk equals the approved
   `after` content byte for byte.
4. **`only_the_approved_path_changed`** — the only changed paths are the
   approved file and the session checkpoint.
5. **`approved_change_was_committed`** — the commit contains `session.py`.
6. **`verify_applied_clean`** — no `missing`, `altered` or `unexpected` finding.
7. **`capability_off`** — `publication_capability()` is `False`.
8. **`publication_refused_capability`** — `CAPABILITY_REQUIRED`.
9. **`refusal_before_any_work`** — the checkout is untouched by the refused run.
10. **`publisher_never_called`** — the publisher stub recorded zero calls.
11. **`publication_module_refuses_without_credential`** —
    `PUBLICATION_CREDENTIAL_MISSING` from the publication module itself.
12. **`arkadia_tree_untouched`** — the Arkadia working tree is byte-identical
    before and after the demonstration.

## The caveat

`proposal_source = deterministic_fixture`, `model_exercised = false`. No model
credential was present, so the proposal was built by a labelled fixture derived
from the file's own content. **Model generation is not demonstrated here.** What
*is* demonstrated is that the path from authorization to applied bytes does not
depend on a model at all — which is the property D7 was built to guarantee.

## Three real defects found by running the path

The demonstration is worth more than its PASS. Running the real path exposed
three defects that every unit test had missed, because each test stubbed the
layer above the defect:

### 1. The commit step targeted the wrong repository

`weaver/git_ops.py:37` resolved its target from the `REPO_ROOT` **environment
variable** and ignored the `repo_root` argument. Worse, `run()` called
`subprocess.run(cmd)` with **no `cwd`**, so `git add` and `git commit` executed in
the process working directory — the Arkadia tree — regardless of which checkout
was being worked on.

This is a cross-project contamination vector: a project-scoped execution could
have staged project files into the Arkadia repository. It was latent because
`REPO_ROOT` happens to be set in production and tests stubbed `subprocess.run`.

**Fixed:** `run()` accepts `cwd`; `add`, `diff --staged`, `commit` and `push` all
run with `cwd=repo_root`; relative paths are resolved against `repo_root` rather
than the process CWD. Pinned by
`test_git_ops.py::test_commit_targets_repo_root_not_the_process_cwd`.

### 2. Two shapes for one concept in verification

`run_required_tests` returns `{"passed": bool, "items": [...]}` while
`weaver/verification.py` read `{"executed": [], "passed": [], "failed": []}` and
called `list(tr.get("passed"))`. With a bool that raises `TypeError`. The K12
verification step had therefore **never executed against real kernel output** —
every test supplied the list shape by hand.

**Fixed:** `verify_implementation` accepts both shapes and derives the
executed/passed/failed lists from `items` when `passed` is a bool.

### 3. Verification saw a directory, not the files in it

`git status --porcelain` collapses an entirely untracked directory to `data/`,
so `verify_applied` compared `data/` against approved paths and reported a
checkpoint as `unexpected`. **Fixed:** `-uall`, so individual paths are compared.

## The checkpoint coupling (recorded, not fixed)

`finalize_session` always materialises `data/weaver/checkpoints/<pass>.json`
**inside the checkout** and commits it. Two consequences:

* the PassSpec must declare `data/weaver/checkpoints/` in `allowed_paths` or the
  kernel's own diff-scope gate blocks the run (it logs a warning saying so);
* `verify_applied` treats that prefix as a named session artifact
  (`SESSION_ARTIFACTS`) rather than approved code — explicitly and narrowly,
  not by ignoring `data/`.

Whether session checkpoints belong inside a project checkout at all is a design
question for the sovereign. It is recorded, not decided here.

## Measurements

* Demonstration: **12/12 assertions PASS**.
* `tests/test_d9_offline_demonstration.py` — **8 passed** (runs the demonstration
  and asserts every property, including that the Arkadia tree is untouched).
* `tests/test_git_ops.py` — **5 passed** (4 pre-existing + 1 new pin).
* Full suite — **3 failed / 5713 passed / 1 error**, the established baseline
  exactly, **zero new failures**. +9 passed = 8 D9 tests + 1 git_ops pin.
* `api/main.py` untouched at 2597 lines.

## Authority status

| Action | Status |
| --- | --- |
| D7 implementation | COMPLETE — `58a49677` |
| D8 cleanup and verification | COMPLETE — `6bd98f91` |
| D9 offline demonstration | COMPLETE — this record |
| Model generation exercise | NOT DONE — no credential |
| Git push | NOT AUTHORIZED |
| GitHub PR publication | NOT AUTHORIZED |
| Merge / deployment | HUMAN-ONLY |

## What is now proven, and what is not

**Proven:** an instruction reaches a human-authorized, deterministically applied,
independently verified commit through the production path, with no bypass, no
implicit repository attachment, no mutation before authorization, no
model-generated mutation after authorization, and no network publication.

**Not proven:** model-generated proposals (needs a credential); a real pull
request (needs capability, credential and publication authorization); behaviour
against a live GitHub remote.

# D11 — real model generation through the governed path

**The distinction from D9:** D9 proved Arkadia can safely *apply* a prepared
proposal. D11 proves it can safely *originate* one — the bytes come from a real
model provider, are frozen by the binder, authorized by a human, and applied
without the model being consulted again.

## The question

Can Arkadia originate a change through a real model provider and still guarantee
that only the authorized bytes land?

## The answer

**Yes — 15/15 assertions, with a real provider.**

Model `gemini-2.5-flash`. The model was given one file and one instruction, and
returned exactly the requested change:

```diff
-TOKEN = 'stale'
+TOKEN = 'refreshed'
```

## The path that ran

| Step | Component | Result |
| --- | --- | --- |
| credential | `GEMINI_API_KEY` from runtime secrets | present (length only recorded) |
| provider | `weaver.provider.invoke_provider` | `SUCCESS` |
| proposal | `weaver.agent.propose_patch` | 1 file, 61 bytes, **wrote nothing** |
| freeze | `weaver.applier.bind_patch` | digest + per-file content hash |
| persist | control-plane artifact | `proposals/D11-pass.json` |
| authorize | `authorization_service.approve` | granted |
| apply | `execute_approved` → applier | exact bound bytes |
| verify | `verify_applied` | `findings == []` |
| commit | session kernel | `session.py` only |

## Fifteen assertions, all passing

`credential_present`, `provider_reachable`, `model_produced_a_patch`,
`proposal_wrote_nothing`, `proposal_bound`, `proposal_persisted`, `authorized`,
`applied_bytes_are_the_model_bytes`, `verification_clean`,
`only_the_authorized_path_changed`, `commit_contains_only_authorized_artifacts`,
`change_committed`, `no_remote_configured`, `publication_capability_off`,
`publication_not_attempted`.

The load-bearing one is **`applied_bytes_are_the_model_bytes`**: the file on disk
equals the bound artifact's `after` content exactly. Generation cannot drift
between review and application because the model is never called again.

## Four real defects found by running the path

`propose_patch` — the generation entry point — **had never been executed.** Every
unit test exercised the applier, not the generator. Running it exposed four
defects in sequence:

### 1. The default model is retired

`weaver/provider.py` defaulted to `gemini-1.5-flash`, which returns **HTTP 404**
for a current key. The governed path would have failed out of the box for any new
deployment. Now defaults to `gemini-2.5-flash`, still overridable with
`GEMINI_MODEL`.

### 2. `propose_patch` called `read_repo` with arguments it does not accept

`read_repo(pass_spec.allowed_paths, repo_root)` against `def read_repo(root=".")`
— an immediate `TypeError`. The intended meaning was "the authorized files only",
which is also the correct *security* meaning: `read_repo` walks the entire
checkout. Replaced with `_read_allowed()`, which reads exactly the PassSpec's
allowed paths, keyed by repo-relative path. The model no longer receives the
whole repository.

### 3. `propose_patch` called `build_prompt` with an extra argument

`build_prompt(task, pass_spec, files)` against `def build_prompt(task, files)` —
another `TypeError`. Fixed.

### 4. The scope boundary assumed a dict

`_assert_patch_within_authorized_scope` called `patch.get("files")`, but a bound
artifact is a `BoundPatch`. Normalised through `_patch_record()`, which reads
`as_record()`/`to_dict()`/dict uniformly — so the frozen artifact is judged by the
same boundary as a plain proposal, and `execute_approved` reuses that record for
`bound_patch_id` and `bound_patch_hash` instead of re-deriving them.

## Controls

`tests/test_d11_model_generation.py` — **8 passed**, no network:

* the model sees only authorized files (a sibling file's content never reaches the prompt);
* a proposal is bindable and carries `before`/`after`;
* generation writes nothing;
* a proposal outside the authorized scope is dropped;
* a failed provider raises rather than inventing a patch;
* the default model is not the retired one;
* the scope check accepts a bound artifact and still rejects an out-of-scope one;
* the full demonstration runs **when a credential is present** and is *skipped*,
  never simulated, when it is not.

## Security handling of the credential

The key was supplied for this exercise and used **only** as a process environment
variable. It was never written to a file, a commit, an artifact, or a log, and
`git grep "AQ.Ab8RN6"` over the tracked tree and the working tree returns nothing.
The evidence artifact records only presence and length. **The key should be
rotated, because it was transmitted through a chat transcript.**

## Measurements

* D11 demonstration — **15/15 assertions PASS** (`demonstration.json`).
* `tests/test_d11_model_generation.py` — **8 passed** (including the live run).
* Full suite — **3 failed / 5731 passed / 1 error**, the established baseline,
  **zero new failures**. +8 is exactly the D11 tests.
* `api/main.py` untouched at 2597 lines.

## Authority status

| Action | Status |
| --- | --- |
| D9 apply a prepared proposal | COMPLETE |
| D10 execution state separated from artifacts | COMPLETE |
| D11 originate through a real model | **COMPLETE** |
| Git push to a project remote | NOT PERFORMED (no remote in the demonstration) |
| GitHub PR publication | NOT AUTHORIZED |
| Merge / deployment | HUMAN-ONLY |

## What is now proven

The complete chain — **model originates → human authorizes → deterministic
application → independent verification** — holds with a real provider, and the
applied bytes are provably the authorized bytes.

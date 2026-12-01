# Credential-store ignore family — `.gitignore` named two of three key stores

**Base:** `main` @ `2790f3f7cee496e5d87ec2ac255166c2d2c1b71e` (2026-11-30T18:14:33Z)
**Workstream:** `security-credential-store-ignore-family-01`
**Authority:** none beyond normal review. No merge, no deployment, no acceptance claimed.

## The defect, measured on `main`

`data/` holds a family of credential-bearing runtime stores. `.gitignore` admits two of
them and omits three:

```console
$ for f in data/tts_keys.json data/source_connections.json \
           data/google_workspace_connections.json \
           data/api_keys.json data/provider_keys.json; do
    printf '%-46s ' "$f"
    git check-ignore --no-index -q "$f" && echo IGNORED || echo "NOT-IGNORED"
  done
data/tts_keys.json                             NOT-IGNORED
data/source_connections.json                   NOT-IGNORED
data/google_workspace_connections.json         NOT-IGNORED
data/api_keys.json                             IGNORED
data/provider_keys.json                        IGNORED
```

The writers resolve into that tree by default (`SOLSPIRE_DATA_DIR` unset):

```console
$ python3 -c "import api.tts_key_manager as t, api.source_connections as s, api.google_workspace_store as g; print(t._KEYS_PATH, s._PATH, g._PATH, sep='\n')"
data/tts_keys.json
data/source_connections.json
data/google_workspace_connections.json
```

- `api/tts_key_manager.py:26` — `_KEYS_PATH = Path(_DATA_DIR) / "tts_keys.json"`; the module
  stores **TTS/ElevenLabs API keys** (`AGENTS.md:14` documents it as "multi TTS/ElevenLabs keys").
- `api/source_connections.py:24` — per-source connection records whose declared fields include
  `token` (`SOURCES["github"]["fields"] == ["token", "repository"]`).
- `api/google_workspace_store.py:8` — "Encrypted per-user Google Workspace connection state".

`git ls-files` returns **0** for all three, so nothing is committed today; the defect is that a
`git add -A` would commit them. That is the exact class already recorded for
`data/solspire_projects.db*` (a 357 KB rollback journal reached lane commit `0bb4a18`),
`data/economic_seams.db*`, and `data/engineering_lab/` (#688).

The repository's own reconnaissance record treats the three key stores as **one family**:
`docs/control-plane/evidence/gate02-07-pr94-95-composability/EVIDENCE.md:159` reads
"`data/api_keys.json`, `data/provider_keys.json`, `data/tts_keys.json` → **not tracked**".
The ignore list is an incomplete inventory of that family, not a deliberate exclusion.

## The repair

| path | change |
|---|---|
| `.gitignore` | the three credential stores added to the existing "API key stores (contain sensitive credentials — never commit)" block |
| `tests/test_repo_hygiene_gitignore.py` | `CREDENTIAL_STORES` family: ignored / not tracked / **pin bound to its producer** / a scope control |

The producer binding is the load-bearing assertion: it compares the pinned basename against the
module attribute that writes the file, so renaming a store in source reddens the pin instead of
silently un-covering the new name. Only the basename is compared — `SOLSPIRE_DATA_DIR` is
process-wide, and a sibling test module redirecting it is a separate defect.

## Verification

| Measurement | Result |
|---|---|
| `pytest tests/test_repo_hygiene_gitignore.py -q` (before) | **16 passed** |
| same, after | **26 passed** (+10 = 3 ignored + 3 not-tracked + 3 producer-bound + 1 scope control) |
| `git check-ignore --no-index -q` on all three | **IGNORED** |
| `git ls-files` on all three | **0** |
| `printf '.gitignore\ntests/test_repo_hygiene_gitignore.py\n' \| python3 scripts/cp10_mutation_boundary_policy.py --judge` | **PASS**, exit 0 |
| `pytest tests/architecture -q` | **11 passed** |

### Live negative control (the real `.gitignore`, not a fixture)

The three rules were deleted from the working tree's `.gitignore`:

```
3 failed, 23 passed
FAILED …::test_credential_store_is_never_stageable[data/tts_keys.json]
FAILED …::test_credential_store_is_never_stageable[data/source_connections.json]
FAILED …::test_credential_store_is_never_stageable[data/google_workspace_connections.json]
```

Restored byte-identically (`sha256 874d87858a8faade4fa30db1b78be38fb3b6cd8054da26dd2525b1cfa50447c1`)
→ **26 passed**. Exactly the three family members redden; the `not tracked`, `producer-bound` and
scope-control nodes do not, which is the correct discrimination — a rule removal changes
stageability, not the writer or the blast radius.

## Composition with the other `.gitignore` PR

**#688** (`gate-hygiene/engineering-lab-event-log-sandbox-01`, head `766f1b2d`) edits the same two
files: it inserts a `data/engineering_lab/` block immediately above the credential block and
appends its own tests.

| Check | Result |
|---|---|
| `git merge-tree --write-tree HEAD refs/pull/688/head` | exit **0**, no conflicted file |
| real `git merge` in a detached worktree | **0** unmerged files |
| composed tree: `pytest tests/test_repo_hygiene_gitignore.py tests/test_m02a_ci_gate_integrity.py -q` | **97 passed** |

Textual cleanliness is not semantic compatibility, so the composed tree was executed rather than
assumed. Either merge order is safe; the recommendation is #688 first (it owns the neighbouring
block) and this change second.

## Not done, deliberately

No merge, no draft→ready, no branch deletion, no force-push, no deployment, no acceptance. No
product code, workflow, governance record or deployment configuration is touched. No credential
value was read, printed or stored: the evidence above names paths and field names only.

## Next legal action

Human review. The remaining queue-level decisions recorded in the portfolio ledger (the four
authority-bound conflicting pairs, draft→ready for the 68 drafts, merge execution under GOV-04)
are unchanged by this change.

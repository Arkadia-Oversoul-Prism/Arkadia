# Pulse 108 evidence

Reproduce every claim in `../../pulses/PULSE-108.md` from a clean checkout of the branch.

| File | What it proves |
| --- | --- |
| `merge-loss-proof.txt` | the `integration-proof` job was authored in `3a32e9a2`, survived to `9fdd8e8c`, and exists in **no** tree on `main` after the merge `6053113a` |
| `guard-before.txt` | the wiring guard reddens against `main`'s own blob — the live negative control, on the real file |
| `guard-after.txt` | the same guard is green against this branch's blob |
| `composition-929.txt` | this branch and #929 conflict by adjacency only, and the composed tree passes the five conformance suites |
| `ci-run-53234235343.txt` | the restored job's first execution: 8/9 steps success, the ninth red on #917's `SyntaxError` |
| `proof-media-os-composed-tree.json` | the proof against `church-media-os` `93acb10f` on a tree that imports — 12/12 PASS |
| `proof-farm-os-composed-tree.json` | the proof against `rhema-farm-os` `8c6c6ac8` on a tree that imports — 14/14 PASS |

## Commands

```bash
# 1. the merge-loss measurement
for r in 3a32e9a2 9fdd8e8c ba0998c7 6053113a 3a44a6ed c49f6e6d; do
  printf '%-10s %s\n' "$r" \
    "$(git show $r:.github/workflows/platform-adapter-conformance.yml | grep -c integration-proof)"
done

# 2. the guard, before and after
git show main:.github/workflows/platform-adapter-conformance.yml \
  > .github/workflows/platform-adapter-conformance.yml
python -m pytest tests/test_platform_adapter_conformance_ci_wiring.py -q -rEf   # 4 failed, 24 passed
git checkout -- .github/workflows/platform-adapter-conformance.yml
python -m pytest tests/test_platform_adapter_conformance_ci_wiring.py -q -rEf   # 28 passed

# 3. the node set, attributed by identity rather than count
python -m pytest tests/test_platform_adapter_conformance_ci_wiring.py \
                 tests/test_platform_integration_proof.py \
                 tests/test_platform_adapter_conformance.py \
                 tests/test_derive_adapter_manifest.py \
                 tests/test_workflow_injection_boundary.py \
                 tests/test_ci_gate_trigger_coverage.py -q -rEf
# main: 10 failed, 364 passed, 25 errors (35 nodes)
# here:  6 failed, 368 passed, 25 errors (31 nodes); comm -13 (regressions) empty
```

## Environment note

The remaining 25 errors and 6 failures in selection 3 are `SyntaxError` at
`solspire/platform_workspace_router.py:1554` — #917's defect, claimed by #927/#928/#929 — reached
through `solspire.platform_adapter_conformance.platform_facts()`. They are not this change's and
they are identical on both sides of the comparison. `requirements.txt` must be installed, or every
conformance node additionally fails on `ModuleNotFoundError: fastapi`, which is a dependency
artifact and not a measurement of the tree.

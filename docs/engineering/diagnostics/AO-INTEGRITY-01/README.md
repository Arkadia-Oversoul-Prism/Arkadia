# AO-INTEGRITY-01 artifacts

Read `REPORT.md` first. Everything else is evidence or a machine-readable register.

| Path | What it is |
|---|---|
| `REPORT.md` | The diagnostic report: findings, gate ledger, what could not be determined |
| `registers/01-repository-register.json` | Verified heads, protection state, deployment observations |
| `registers/02-pr-inclusion-matrix.json` | Every PR in all three repositories, classified by ancestry and per-file content |
| `registers/03-platform-capability-matrix.json` | The eleven universal entities, per state (DESIGNED…DELIVERED) |
| `registers/04-interop-reconciliation.json` | Pins, adapter endpoints, trust model, proof items |
| `registers/05-integrity-findings.json` | F-01…F-11, severity-ranked, each with its evidence |
| `registers/06-remediation-candidates.json` | Ordered candidates, each naming the authority it needs |
| `evidence/` | Raw captures: `gh api` payloads, workflow inventory, junit runs, per-file blob comparisons |

## Reproducing

```bash
export GH_TOKEN="$GITHUB_TOKEN"
pip install -r requirements.txt
python3 -m py_compile solspire/platform_workspace_router.py     # SyntaxError: line 1554
gh pr checks 917                                               # 13 failing checks
python3 -m pytest tests/ -q --continue-on-collection-errors    # 111F / 6146P / 190E
```

## What this directory is not

It is not a fix, a plan of record, or an acceptance. No code was changed to produce it, no branch
was merged, and nothing was deployed. Findings state what was measured; where a measurement was
impossible the register says `UNPROVEN` with the reason rather than inferring an answer.

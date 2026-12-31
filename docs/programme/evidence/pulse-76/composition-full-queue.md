Pulse 76 — the queue composition oracle re-run over the CURRENT queue
================================================================
Measured 2026-12-31T08:16:40Z in this sandbox.

$ git rev-parse origin/main
3716ef77bebfd3b60b75a3745cc0af6b1e96f634
$ python3 scripts/programme_queue_composition.py --base main --sequence <28 heads, #884 excluded>

# Queue composition — base `main` @ `3716ef77bebf`

| Step | Head | Outcome | Conflicted |
| --- | --- | --- | --- |
| 1 | `origin/pr/863` | CLEAN | — |
| 2 | `origin/pr/864` | CLEAN | — |
| 3 | `origin/pr/865` | CLEAN | — |
| 4 | `origin/pr/866` | CLEAN | — |
| 5 | `origin/pr/867` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 6 | `origin/pr/868` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 7 | `origin/pr/869` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 8 | `origin/pr/870` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 9 | `origin/pr/871` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 10 | `origin/pr/872` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 11 | `origin/pr/873` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 12 | `origin/pr/874` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 13 | `origin/pr/875` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 14 | `origin/pr/876` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 15 | `origin/pr/877` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 16 | `origin/pr/878` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 17 | `origin/pr/879` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 18 | `origin/pr/880` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 19 | `origin/pr/881` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 20 | `origin/pr/882` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 21 | `origin/pr/883` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 22 | `origin/pr/885` | CLEAN | — |
| 23 | `origin/pr/886` | UNRESOLVED | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 24 | `origin/pr/887` | UNRESOLVED | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md, tests/test_openapi_boundary_determinism.py, tests/test_openapi_security_production_contract.py |
| 25 | `origin/pr/888` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 26 | `origin/pr/889` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 27 | `origin/pr/890` | CLEAN | — |
| 28 | `origin/pr/891` | CLEAN | — |

**Unresolved:** `origin/pr/886`, `origin/pr/887`

Full machine report: composition-full-queue.json

Reversed-order probe (pulse order reversed: #883 -> #863), same base and allowlist.

| Step | Head | Outcome | Conflicted |
| --- | --- | --- | --- |
| 1 | `refs/pr/883` | CLEAN | — |
| 2 | `refs/pr/882` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 3 | `refs/pr/881` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 4 | `refs/pr/880` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 5 | `refs/pr/879` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 6 | `refs/pr/878` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 7 | `refs/pr/877` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 8 | `refs/pr/876` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 9 | `refs/pr/875` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 10 | `refs/pr/874` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 11 | `refs/pr/873` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 12 | `refs/pr/872` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 13 | `refs/pr/871` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 14 | `refs/pr/870` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 15 | `refs/pr/869` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 16 | `refs/pr/868` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 17 | `refs/pr/867` | RESOLVED_APPEND_ONLY | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 18 | `refs/pr/866` | UNRESOLVED | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 19 | `refs/pr/865` | UNRESOLVED | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 20 | `refs/pr/864` | UNRESOLVED | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |
| 21 | `refs/pr/863` | UNRESOLVED | docs/programme/ARK-ECOSYSTEM-001-REGISTER.md |

Unresolved: refs/pr/866, refs/pr/865, refs/pr/864, refs/pr/863

Interpretation: the 17 heads based on `main` (#867-#883) union in either order, but
the four-head stack (#863-#866) carries a mid-file insertion in addition to its
appended block, so an incoming stack head is not a pure end-of-file append and the
resolver fails closed. The stack must therefore merge in its own order and before
the sibling heads. This is an ordering constraint, not a defect in the resolver.

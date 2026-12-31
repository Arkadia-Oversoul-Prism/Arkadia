# Pulse 81 evidence — published audit-chain verification rule

Base: `Arkadia-Oversoul-Prism/Arkadia` `main` = `3716ef77bebfd3b60b75a3745cc0af6b1e96f634`
(PR #862, pulse 46). Branch: `prog/pulse-81-audit-chain-verifiability-01`.

| File | What it is |
| --- | --- |
| `guard-run.txt` | the 17-node guard and the 10-node wiring guard on this branch |
| `negative-control-store-drift.txt` | live control: the store's digest rule altered at its definition |
| `negative-control-wiring.txt` | live control: one input removed from the gate's `paths` filter |
| `composition.txt` | merges with five open heads, measured in a detached worktree |
| `platform-suites-composed.txt` | the platform/organisation/workspace suites on the composed tree |
| `branch-suite.txt` (if present) | full suite on this branch, `-rEf --continue-on-collection-errors` |

Every number in `docs/programme/pulses/PULSE-81.md` comes from one of these files.

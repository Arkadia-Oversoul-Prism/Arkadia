# Pulse 57 — negative controls

Five mutations, each planted at the **definition** of the rule so every call site inherits it, so
the control measures the rule rather than one caller. Each was restored from a saved pristine copy
and verified with `sha256sum -c` before the next control ran.

Pristine sha256 (restored and re-verified after every control):

```
d65665cfa8183ba0e76b12720b6f524f16116854a3e62d838a9bb49b5cc3e9c8  src/lib/procurement-validation.ts
daccf396c6fa2219ad55f9cd2f17bae4d7baf9df9e63005528737967effbc49e  src/lib/procurement-metrics.ts
50ee2ae5490c7fe8e7f0350f93ed304c8f38862001c750cc898822a43be016db  src/lib/services/procurement.ts
```

Restore method: `cp` from `/tmp/pristine/`, then `sha256sum -c /tmp/pristine.sha` → `OK`.
`git checkout --` was deliberately **not** used: the new modules are untracked on this branch, so a
checkout would silently restore nothing and stack each mutation on the last — the mis-measurement
pulse 56 recorded against its own harness.

| Control | Mutation | Unit result | Atomicity result | Nodes reddened |
| --- | --- | --- | --- | --- |
| A | `assertSeparateDecider` condition forced false | 15 pass / **1 fail** | 19 pass / **1 fail** | `the person who raised an order cannot approve it` (unit) and (atomicity) |
| B | `assertReceiptWithinOrder` condition forced false | 15 pass / **1 fail** | 19 pass / **1 fail** | `over-receipt is refused rather than clamped to what was ordered` (unit); `over-receipt is refused and writes no movement` (atomicity) |
| C | `statusAfterReceipt` completion branch forced false | 15 pass / **1 fail** | 19 pass / **1 fail** | `receipts complete an approved order and never move any other status` (unit); `a fully received order becomes completed` (atomicity) |
| D | empty-order `orderedValue` set to `0` instead of `null` | 15 pass / **1 fail** | 20 pass / 0 fail | `an order with no lines has an unknown value, not a value of zero` (unit only — no order in the suite has zero lines, so the rule is reachable only through the pure function) |
| E | `assertDivisionInActorOrg` condition forced false | 16 pass / 0 fail | 18 pass / **2 fail** | `an engagement for another organisation's division is concealed as absent`; `another organisation's administrator cannot read the order` |

After control E the tree was restored and re-verified, and the unmutated suites re-ran:
unit **181/181**, acceptance **24/24**, atomicity **103/103**.

Each control reddened a different, small set. A control that reddened everything or nothing would
have measured the wrong thing.

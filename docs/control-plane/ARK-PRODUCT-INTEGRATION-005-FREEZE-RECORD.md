# ARK-PRODUCT-INTEGRATION-005 — Repository Freeze Record

**Status:** `FROZEN — DESIGN SPECIFICATION — NO IMPLEMENTATION AUTHORIZATION`
**Record date:** 2026-12-06
**Companion to:** `docs/ARK-PRODUCT-INTEGRATION-005.md` (frozen at v2.2)

---

## 1. Purpose

This record preserves the technical disposition and the governance state of
ARK-PRODUCT-INTEGRATION-005 so that a future session can resume accurately
without reconstructing the work from conversation history.

It is a **companion record**. It does not revise, replace, or extend the frozen
specification. The frozen specification is the authoritative technical text;
this record is the authoritative statement of what was decided, what was
closed, what remains open, and what is prohibited.

Two things are deliberately kept separate:

- **Technical work** — what v2.2 specifies, which findings closed, and the
  evidence behind each closure.
- **Governance state** — what remains unresolved, what is prohibited, and what
  must happen before implementation may begin.

A specification closure is not an implementation verification. A design
approval is not an operating control. Neither authorizes implementation.

---

## 2. Freeze identity

| Field | Value |
|---|---|
| Frozen document | `docs/ARK-PRODUCT-INTEGRATION-005.md` |
| Frozen revision | **2.2** |
| Size | 181,675 bytes |
| Lines | 2,983 newline-terminated (2,984 content lines) |
| SHA-256 | `ff1a5fac003051664f221f67a33c2180cb5c5685d66ecd7a1c54763e6bb0d01f` |
| Last modified | 2026-12-06 12:53:19 UTC |
| Baseline HEAD | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` |
| Tracking status | **Untracked** — retained deliberately |
| Tree at freeze | 0 modified, 0 staged, 1 untracked, 0 commits ahead |

The frozen document must not be edited to accommodate this record. If the
hash above ever differs from the on-disk file, the freeze is broken and the
discrepancy must be reported, not silently reconciled.

---

## 3. Revision lineage

| Revision | SHA-256 |
|---|---|
| v1.4 | `e9113ec9617d3449f395b6539d4f372ca60d448912f9be3d374f4717de030812` |
| v1.5 | `3b658f068251d9992c5bbb5f4b6ca8732696f86bdc9038acb63e8a61473de565` |
| v1.6 | `e4fee3aa6823a74de65d7193c1c509818878702fea022268bdb0f24f4022b3a7` |
| v1.7 | `b5e1224c1833b080ec81c45fe4770b4cdfc732a4d978e7a90852e06d1140bf0e` |
| v1.8 | `4473316f6af87759e186cc463c555f9661837652e918e67c203e3039de1af5c8` |
| v1.9 | `58f29dd0f69467ddee86f0593ad2db0bb670f1741b0aad7ffe51dfaf5d8f4fab` |
| v2.0 | `6f4252648fd2eb9d64013db38f8a580212a227e23a38e96e673ea2a159a39f03` |
| v2.1 | `7b880689884b69549a253cf2258b7fbead05b6dfecc943e6bfebeb35ece254ef` |
| **v2.2 (frozen)** | `ff1a5fac003051664f221f67a33c2180cb5c5685d66ecd7a1c54763e6bb0d01f` |

---

## 4. Final technical dispositions

### 4.1 B-09 — timestamp exactness — CLOSED

Exact rational conversion via `Fraction.from_float(ts) * 1_000_000`, with a
denominator-of-one test. The authoritative value is the integer microsecond
column; the legacy REAL is display-only. The domain is the signed safe-integer
range, and non-finite values are rejected before conversion. Boundary vectors
are recorded in §7.5.2/§7.5.5.

### 4.2 B-10 — retry semantics — CLOSED

Attempt outcome is separated from intent lifecycle. `FAILED` means no effect;
`CLOSED_WITH_EFFECT` preserves an applied effect. Retry is permitted only after
`FAILED_NOT_APPLIED` is established. Each risk basis is conditional on evidence,
and forced retry is a separate risk-accepted operation with bound authorization.

### 4.3 B-11(A) — supersession consistency — CLOSED

`CHECK (target_id <> superseded_by)`, composite `(id, deployment_reference,
environment)` foreign keys, temporal ordering, replacement-activity, acyclicity,
and historical consistency (an insert may not retroactively invalidate an
existing link). Both insertion orders were exercised in an in-memory SQLite
database; the retroactive order is rejected.

### 4.4 B-11(B) — timestamp derivation and enforcement boundary — CLOSED AT SPECIFICATION LEVEL

The exact-conversion rule is enforced by the mandatory writer. The database
enforces only the `exact` marker. Direct-write bypass remains possible and is
recorded as **R-01**, not claimed eliminated. See §5.

### 4.5 D-08 — coverage artifact — CLOSED

Insert-only-`VALID` lifecycle, trigger-enforced append-only behaviour, a
complete immutable-column freeze on invalidation, and reviewer attestation
rather than a bare `reviewer_uid`.

### 4.6 D-09 — registry membership and canonical digest — CLOSED

Versioned, append-only registry membership; composite run/version foreign key;
byte-exact snapshot serialization with a conformance vector; normalized
identifier collision rejection; `PRAGMA foreign_keys=ON` verified per
connection.

### 4.7 D-10 — identity assurance — CLOSED AT SPECIFICATION LEVEL

`identity_assurance` is `IDENTITY_LINKED` until IMPL-02 is implemented and
independently verified. `VERIFIED_HUMAN` is rejected by the writer. An
authority-event foreign key proves existence, not authenticity.

### 4.8 The distinction that must survive

Every item above is a **specification** closure. None of them is evidence that
the control operates in the deployed system. Implementation verification is a
separate, unauthorized step.

---

## 5. Residual limitation R-01 — direct-write bypass

### 5.1 What is and is not enforced

| Level | Guarantee | Limitation |
|---|---|---|
| Writer | `record_target_supersession` derives the timestamp with `Fraction.from_float`, rejects a non-integral result, and rejects a mismatched caller value | Applies only to code that uses the writer |
| Database | `CHECK (ts_conversion='exact')` and the `exact_ts` trigger reject any other marker | Does not verify that the value was derived from the event |
| Conformance test | Checks that supported application write paths use the writer | Architectural evidence, not a security boundary |

SQLite provides no per-table privileges. A direct `INSERT` supplying an
arbitrary integer and `ts_conversion='exact'` cannot be distinguished by the
database. Direct writes are therefore **not** technically prevented in the
current deployment.

### 5.2 Operational mitigation (not a boundary)

The database file is intended to be reachable only by the application process
and its operators, and any direct write is to be recorded as an exception. This
is an access assumption, not a technical guarantee of exclusive writer use.

### 5.3 Implementation handoff checks

When implementation is authorized, verify:

1. **Access inventory** — enumerate every process and operator identity that
   can read or write the database file.
2. **Write-capable tooling** — inspect backup, maintenance, migration and
   recovery tooling for direct writes.
3. **Exception evidence** — confirm that direct-write exceptions are logged
   with actor, time and reason sufficient to reconstruct what happened.

### 5.4 Closure condition

R-01 closes only when a server database with role separation is adopted, or an
equivalent technical restriction is verified. Until then it is a residual
limitation.

---

## 6. Outstanding blockers

Statuses are preserved exactly as recorded at freeze.

| Item | Status |
|---|---|
| IMPL-01 — mission authority | **OPEN** |
| IMPL-02 — acceptance authority chain | **OPEN** |
| IMPL-03 — approval durability | **OPEN — PROPOSED** |
| IMPL-04 — acceptance atomicity | **OPEN — PROPOSED** |
| IMPL-05 — evidence envelope | **OPEN — PROPOSED** |
| D-FND-01…04 | **OPEN** — founder decisions |
| D-ENG-06 | **OPEN — blocks migration `0003`** |
| U-01…U-08 | **UNRESOLVED EVIDENCE** |
| U-08 | **blocks `trust_status='VERIFIED'` and `SHIPPED`** |
| G2 | **SPECIFIED ONLY** — not implemented |
| B-GATE | **SPECIFIED ONLY** — not implemented |
| Mission acceptance | **PROPOSED** |
| R-01 | **OPEN RESIDUAL LIMITATION** |

---

## 7. Governance boundaries

- The specification is **frozen at v2.2**.
- Freeze does **not** authorize implementation.
- No migration, schema change, test implementation, workflow change,
  permission change, commit, merge, deployment, or production acceptance is
  authorized by this record or by the freeze.
- The frozen document must not be edited as part of any task that references
  this record.
- R-01 is **not** closed.
- No specified control may be represented as an operating control without
  implementation evidence and the required acceptance.
- Founder and engineering decisions remain unmade until explicitly supplied.
- D-ENG-06 continues to block migration `0003`.
- U-08 continues to block `trust_status='VERIFIED'` and `SHIPPED`.

---

## 8. Future-agent resumption protocol

Any agent or session continuing this work must:

1. Read this record **and** the frozen specification before proposing further
   work.
2. Verify the actual repository state (HEAD, file hash, tree status) rather
   than trusting historical snapshots in this record.
3. Reconcile the outstanding decisions and blockers against the current
   governance documents.
4. Preserve closed findings unless new contradictory evidence appears; a
   reopened finding requires the new evidence to be stated.
5. Obtain explicit authorization for any implementation or repository mutation
   beyond authoring a companion record.
6. Never infer implementation, merge, deployment, or acceptance authority from
   design approval.

---

## 9. Mutation audit at freeze

Before this record was authored:

| Item | Value |
|---|---|
| Files modified | 0 |
| Files staged | 0 |
| Files untracked | 1 (`docs/ARK-PRODUCT-INTEGRATION-005.md`) |
| Commits ahead of `origin/main` | 0 |
| HEAD | `5d60092ab235e49fe59600d9c121b6f2a62c2eba` |

After this record is authored, the expected state is two untracked documents
(the frozen specification and this record), with HEAD unchanged and nothing
staged, committed, pushed, merged, or deployed.

---

## 10. Verification commands

```bash
git rev-parse HEAD
sha256sum docs/ARK-PRODUCT-INTEGRATION-005.md
git status --porcelain=v1 --untracked-files=all
```

Expected hash: `ff1a5fac003051664f221f67a33c2180cb5c5685d66ecd7a1c54763e6bb0d01f`.

A different hash means the freeze is broken. Report it; do not update the
expected value.

---

## 11. Stop conditions

Stop and report if:

- the frozen specification is missing or its hash differs;
- an equivalent freeze record already exists and requires reconciliation;
- the appropriate repository location cannot be established;
- any action would require changing the frozen specification or another
  governance-controlled artifact.

Do not resolve blockers, implement controls, close R-01, authorize migration
`0003`, or initiate downstream engineering work under this record.

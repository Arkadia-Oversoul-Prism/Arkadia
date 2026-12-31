# Platform adapter runbook

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Applies to:** `/api/platform/v1` (Arkadia One) and the product adapters that call it
**Owner:** unassigned in the programme register — see §9
**Contract:** `docs/architecture/ARKADIA-PRODUCT-INTEGRATION-CONTRACTS-02.md` (CONTRACT-02),
**unratified**; this runbook describes what the service does today, not what the contract will
require.

This document is the operational half of acceptance gate **G8** (deployment, recovery, permissions,
operations and support procedures). It is not a claim that G8 is closed: §10 lists what is still
missing, and no procedure here has been exercised against a deployed origin.

## 0. How this runbook is kept true

Prose drifts from code. Two bindings prevent that:

1. **Every recovery procedure is executed.** `scripts/platform_recovery_drill.py` runs each
   `R-n` below against a composed `/api/platform/v1` application over a disposable store and
   reports `PASS`/`FAIL`/`BLOCKED`. A procedure that stops describing the service turns that
   drill red rather than staying quietly wrong.
2. **Every route named here must exist.** `tests/test_platform_recovery_drill.py` extracts each
   `/api/platform/v1/...` path from this file and fails when the live route table does not publish
   it, and fails when this file and the drill disagree about which procedures exist.

Run the drill before relying on any procedure in an incident:

```bash
python scripts/platform_recovery_drill.py              # human-readable
python scripts/platform_recovery_drill.py --json       # machine-readable, exit 0 = all passed
python scripts/platform_recovery_drill.py --only R-6   # one procedure
```

Exit `0` means every procedure passed. Exit `1` means one failed and the assertion names what it
observed. Exit `2` means the platform could not be composed at all — **unproven, never a pass**.

## 1. Scope

Covered: registering a product, mapping an organisation and its workspace, mapping identity,
enforcing permission, discovering the integration read-only, revoking it, and recovering from the
seven failure modes in §6.

**Not covered, and not authorised by this document:** deploying the platform, deploying a product,
migrating or mutating production data, rotating credentials, or accepting a deliverable. Those
remain human decisions under GOV-03/GOV-04 and are outside the sandbox's authority.

## 2. The published surface

The router publishes under the prefix `/api/platform/v1` and every response carries
`contract_version`. The canonical list is the route table, not this page:

```bash
python - <<'PY'
from solspire.platform_workspace_router import router
for route in router.routes:
    for method in sorted(route.methods):
        print(method, route.path)
PY
```

Operations an operator needs by name:

| Operation | Method and path |
| --- | --- |
| Caller identity | `GET /api/platform/v1/me` |
| Caller's workspaces | `GET /api/platform/v1/me/workspaces` |
| Create organisation workspace | `POST /api/platform/v1/organisation-workspaces` |
| Read one workspace | `GET /api/platform/v1/organisation-workspaces/{workspace_id}` |
| Rename workspace | `PATCH /api/platform/v1/organisation-workspaces/{workspace_id}` |
| Suspend workspace | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/suspend` |
| Restore workspace | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/restore` |
| List members | `GET /api/platform/v1/organisation-workspaces/{workspace_id}/members` |
| Invite | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/invitations` |
| Accept invitation | `POST /api/platform/v1/invitations/{invitation_id}/accept` |
| Suspend member | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/members/{membership_id}/suspend` |
| Revoke member | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/members/{membership_id}/revoke` |
| Transfer ownership | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/ownership-transfer` |
| Product catalogue | `GET /api/platform/v1/products` |
| Install product | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations` |
| List installations | `GET /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations` |
| Read one installation | `GET /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{product_id}` |
| Suspend installation | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/suspend` |
| Resume installation | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/resume` |
| Revoke installation | `POST /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{installation_id}/revoke` |

Two different identifiers appear in those paths and confusing them is the most common operator
error:

* `{product_id}` is the **product** (`church-media-os`, `rhema-farm-os`) and is used only by the
  read operation, because an adapter asks "is product P installed for this workspace and me".
* `{installation_id}` is the **installation row** and is used only by the transitions
  (suspend, resume, revoke).

## 3. Registering a product and mapping an organisation

1. **Confirm the product is declared.** `GET /api/platform/v1/products` returns the catalogue. A
   product missing from it cannot be installed, and its absence is a registry change, not an
   operator action.
2. **Create or locate the organisation workspace.** `POST /api/platform/v1/organisation-workspaces`
   with `{"display_name": "..."}` returns the workspace and the creator's `OWNER` membership. The
   caller's **personal** workspace is untouched and is never migrated into an organisation
   workspace; `GET /api/platform/v1/me/workspaces` lists both, distinguished by `workspace_type`.
3. **Record the mapping.** The organisation's platform `workspace_id` is the value the product
   adapter must be configured with. The product keeps its own organisation record authoritative
   for its domain; the platform holds identity, membership and installation only.
4. **Install the product** into that workspace as an `OWNER` or `ADMIN`. Installation is audited
   (`PRODUCT_INSTALLED`) and is a *visibility* fact — it is not entitlement and not integration.

## 4. Mapping identity

The platform authenticates a caller and derives one canonical subject reference from it
(`GET /api/platform/v1/me` returns it as `subject.subject_ref`). Membership, role and entitlement
are read from the platform's own store on every request; **no role or entitlement is ever taken
from a token claim or a profile**.

Today there is exactly one caller class: **a human using a product, whose identity is forwarded**.
An adapter has no credential of its own. CONTRACT-02 §4.2 defers machine identity to the owner, so:

* an adapter may act **only** while a human is present to supply the forwarded identity;
* an unattended adapter (a scheduler, a nightly sync, a webhook fan-out) **cannot** be built on
  this surface yet. It is `BLOCKED` on a decision, not on code.

Do not work around this by sharing one operator's credential between products: that would collapse
tenant isolation into a single principal and defeat the concealment properties in §7.

## 5. Enforcing permission

| Role | Read workspace | Read members | Invite | Suspend/revoke a member | Install/suspend/resume/revoke a product | Rename | Suspend/restore workspace | Transfer ownership |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `OWNER` | yes | yes | yes | yes, including an `ADMIN` | yes | yes | yes | yes (initiate and accept) |
| `ADMIN` | yes | yes | yes | yes, except an `ADMIN` or the `OWNER` | yes | yes | no | no |
| `MEMBER` | yes | yes | no | no | no | no | no | no |
| `GUEST` | yes | yes | no | no | no | no | no | no |

Two rules that catch operators out:

* **The owner cannot be removed.** Suspending or revoking the `OWNER` membership is refused; the
  path is `POST /api/platform/v1/organisation-workspaces/{workspace_id}/ownership-transfer`
  followed by acceptance by the recipient.
* **A `SUSPENDED` or `REVOKED` membership is concealed, not refused.** The caller receives the same
  `404` a stranger receives, so an operator must not read a `404` as "the workspace is gone".

## 6. Recovery procedures

Each procedure below is executed by `scripts/platform_recovery_drill.py` under the same
identifier. A procedure that no longer matches the service fails that drill.

### R-1 — Workspace suspended by mistake

Symptom: every member, including the owner, receives `404` for a workspace they know exists.

Cause: an `OWNER` called `POST .../suspend`, or the workspace was suspended as containment.

Recovery:

1. The **`OWNER`** calls `POST /api/platform/v1/organisation-workspaces/{workspace_id}/restore`.
   The owner membership stays `ACTIVE` while the workspace is suspended, which is why the owner can
   still reach the restore operation.
2. Confirm `GET /api/platform/v1/organisation-workspaces/{workspace_id}` answers `200` with
   `lifecycle: "ACTIVE"`.

There is no self-service path: an `ADMIN` or `MEMBER` is refused (`403` when the caller is a known
member of a suspended workspace, `404` otherwise). If the only `OWNER` has left the organisation,
this procedure cannot be completed through the API — see §8.

### R-2 — Product integration taken out of service

Symptom: the product stops serving for the workspace; the adapter's calls are refused, but the
installation has not been destroyed.

Cause: `POST .../product-installations/{installation_id}/suspend`.

Recovery:

1. Read `GET /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations/{product_id}`.
   A suspended installation **remains discoverable** and reports `state: "SUSPENDED"` — that is
   deliberate, so an operator can see why a product stopped serving.
2. `POST .../product-installations/{installation_id}/resume`.
3. Confirm the same `installation_id` now reports `ENABLED`. Resume does not create a new row.

### R-3 — Product integration revoked

Symptom: `GET .../product-installations/{product_id}` answers `404` with
`error.code = "PRODUCT_INSTALLATION_NOT_FOUND"`, and the installation list is empty for that
product.

Cause: revocation. **Revocation is terminal** — it is not a suspension and cannot be undone.

Recovery: install again with
`POST /api/platform/v1/organisation-workspaces/{workspace_id}/product-installations`. This creates a
**new** installation row with a new identifier, audited as a new `PRODUCT_INSTALLED`. Any
configuration the product stored against the old installation id must be re-established by the
product; the platform does not resurrect it.

### R-4 — Mutation retried after a timeout

Symptom: the caller never received a response and does not know whether the write landed.

Recovery: replay the identical request with the **same** `Idempotency-Key` header.

* Same key and same request digest: the original result is returned with
  `X-Idempotency-Replay: true`, and nothing is written a second time.
* Same key, different digest: `409` with `error.code = "idempotency_key_conflict"`. The key belongs
  to a different request; use a new key.
* The original attempt is still running: `409` with `error.code = "idempotency_in_progress"`. Wait
  and replay again.

Requests without the header are not deduplicated, so a keyless retry after a timeout can duplicate
a write.

### R-5 — Mutation rejected, then corrected

Symptom: a mutation was refused (for example `422` for an empty name) and the operator wants to
retry it.

Recovery: fix the request and replay it with the **same** `Idempotency-Key`. A failed attempt
releases its key, so the corrected retry is accepted rather than conflicting with the failure. If
the retry instead answers `409 idempotency_key_conflict`, the earlier attempt did not fail — re-read
the resource before writing again.

### R-6 — Write refused because the version moved

Symptom: `409` with `error.code = "WORKSPACE_CONFLICT"` and a `request_id`.

Cause: `PATCH` requires `If-Match` with the workspace's current `version`, and every workspace
mutation (rename, membership change, suspension, installation change) advances that version. A
stale value conflicts.

Recovery:

1. Read `GET /api/platform/v1/organisation-workspaces/{workspace_id}` and take `version`.
2. Retry the `PATCH` with `If-Match: <that version>`.

Retrying the same stale version is not a recovery — it conflicts again, which the drill asserts
explicitly so the distinction cannot rot. Keep the `request_id` from the conflict: it is the only
correlation between the refused write and the audit trail.

### R-7 — Member suspended by mistake

Symptom: a person who should have access receives `404` for the workspace.

Cause: `POST .../members/{membership_id}/suspend`.

Recovery: restore the same membership.

1. Find the membership id. A suspended row is no longer in the default listing, so read
   `GET /api/platform/v1/organisation-workspaces/{workspace_id}/members?status=SUSPENDED` (the
   default is `ACTIVE`; `ALL` lists every state). The listing is administrator-only.
2. Call `POST /api/platform/v1/organisation-workspaces/{workspace_id}/members/{membership_id}/restore`
   as an `OWNER` or `ADMIN`. The response is the restored membership, carrying the advanced
   `version`.

The restore keeps the membership **id**, so the audit trail, the product-side references and the
person's history stay attached to one row. Only an `OWNER` may restore an `ADMIN`; an `ADMIN`
attempting it is refused with `403`.

A **revoked** membership cannot be restored (`409`). Revocation withdraws access deliberately, and
reviving it would make the act meaningless; recovery is re-invitation, which yields a **new**
membership row and re-establishes anything attached to the old id.

If the workspace itself is suspended the restore is refused with `404`, because every membership
transition requires an `ACTIVE` workspace. Restore the workspace first (§6 R-1), then the member.

## 7. Concealment rules an operator must not misread

The platform answers `404` — never `403` — for a resource the caller is not a member of, so a
stranger cannot probe for existence. The same `404` covers: a nonexistent workspace, a workspace
the caller does not belong to, a suspended or revoked membership, a suspended workspace, and a
revoked or never-installed product. Consequently:

* a `404` means "not visible to this caller", **not** "does not exist";
* a `403` means the caller is a known active member and lacks the authority for that operation;
* `403` is therefore the signal to check the role table in §5, and `404` is the signal to check
  membership state (§6 R-1, R-7) and installation state (§6 R-3).

## 8. Known limitations — state them to a caller, do not improvise

1. **A revoked membership cannot be restored.** Suspension is reversible (§6 R-7) and keeps the
   membership id; revocation is terminal, and recovery is re-invitation, which yields a new
   membership.
2. **No machine identity.** An unattended adapter cannot call the platform (§4).
3. **The audit trail is readable, not exportable.** `GET .../{workspace_id}/audit` pages the
   records and `GET .../{workspace_id}/audit/verification` proves the chain, both for a workspace
   administrator only. There is no bulk export and no cross-workspace read.
4. **No entitlement source.** Any workspace `OWNER`/`ADMIN` may install any registered product; the
   catalogue is not an entitlement model.
5. **No rate limiting.** `429` is a reserved code in the error contract with no policy behind it.
6. **Orphaned workspace.** If the sole `OWNER` membership is lost, there is no API path to a new
   owner. Treat this as an escalation (§9), not as a procedure.

## 9. Support and escalation

Escalate to the programme owner, with the failing `request_id` and the exact method and path, when:

* a recovery procedure in §6 does not produce its documented outcome;
* the drill reports `FAIL` or `BLOCKED`;
* a workspace has no reachable `OWNER` (§8 item 6);
* an operation is refused with a `code` not listed in this document.

Nothing in this runbook authorises a merge, a deployment, a production data mutation, a credential
change or an acceptance. Those are human decisions and are recorded in the programme register.

## 10. What is still missing for G8

* No procedure here has been exercised against a **deployed** origin. The drill composes the real
  router in-process; the deployed leg is `BLOCKED` on deployment authority.
* No on-call rotation, alert routing or runbook owner exists — the register records G8 as having no
  owner.
* Backup, restore and disaster recovery for the platform store are **not** documented here. The
  drill covers logical recovery (state transitions), not data recovery.
* CONTRACT-02 is unratified, so these procedures may change when it is ratified or amended.

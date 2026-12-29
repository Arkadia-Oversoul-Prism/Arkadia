# Arkadia One — Execution Authority threat model (Phase 3a)

Scope: the protocol in `ARKADIA_EXECUTION_AUTHORITY_SPEC.md`, applied to the boundaries catalogued in
`ARKADIA_MUTATION_SURFACE_INVENTORY.md`. Status: design review artefact; nothing here is deployed.

## 1. Assets

| Asset | Why it matters | Current protection |
|---|---|---|
| Model-provider API keys | Billing, data egress, availability | **None** on the HTTP write path (F-1) |
| Knowledge store contents | Organisational memory, client material | Bearer auth on some routes; none at the DB gateway |
| GitHub write capability | Code, releases, CI | Installation token + human authorization row |
| Deployment authority | What runs in production | Operator credentials only |
| The authorization record itself | Deciding *who allowed what* | None — it is a row |
| Audit log | Reconstructing what happened | None (application logs only) |

## 2. Adversaries

| id | adversary | Capability | Goal |
|---|---|---|---|
| A1 | Unauthenticated network caller | Can reach the HTTP port | Write provider keys, mutate data (proved possible today) |
| A2 | Authenticated low-privilege user | Valid bearer token | Escalate to sovereign operations |
| A3 | Holder of a stolen signing key | Key material, no device | Sign arbitrary operations until revoked |
| A4 | Compromised CI / automation identity | CI secrets, repo write | Push code, alter deploy |
| A5 | Compromised API process | Runs inside the trust boundary | Skip the gate, mint effects directly |
| A6 | Malicious or confused agent/tool | Tool-call access | Perform operations nobody authorized |
| A7 | Insider with DB access | Can write rows and the audit table | Forge authorizations, rewrite history |
| A8 | Replayer | Captured a valid envelope | Reuse it later |

## 3. Trust boundaries

```
   ┌─────────────┐        ┌──────────────────────────────────────────────┐
   │  Client /   │  TLS   │  Arkadia One API process                     │
   │  Console    │───────▶│                                              │
   └─────────────┘        │  ① transport auth (bearer token)  ── existing │
        │                 │  ② execution-authority gate       ── new     │
        │                 │        │                                     │
        │                 │        ├── key registry (public keys only)   │
        │                 │        ├── consumption store (jti, atomic)   │
        │                 │        └── audit chain (append-only, hash)   │
        │                 │        │                                     │
        │                 │        ▼                                     │
        │                 │  ③ mutation boundary (handler / job / tool)  │
        │                 └───────────┬──────────────────────────────────┘
        │                             │
   ┌────▼──────────┐        ┌─────────▼─────────┐      ┌──────────────────┐
   │ Human signer  │        │ PostgreSQL / file │      │ GitHub, providers│
   │ (private key  │        │ stores            │      │ (external)       │
   │  off-box)     │        └───────────────────┘      └──────────────────┘
   └───────────────┘
```

Boundaries that matter:

- **B1 client→API**: untrusted input, including the whole envelope. Nothing in the envelope is
  trusted until verified, and `tenant` is compared against the server's own resolution.
- **B2 API→registry**: the registry is trusted *as read at verification time*. If an attacker can
  edit it, they can register their own key — so registry writes are themselves a sovereign,
  human-authorized operation and must be covered like any other.
- **B3 API→consumption store**: atomicity is the security property. A store that silently
  upserts instead of conflicting removes replay protection entirely.
- **B4 API→external services**: the effect may not be transactional with the reservation. This is why
  the consumption state machine exists and why retries require a new signature.
- **B5 human→signer**: out of scope for code. If the human's device is compromised, the protocol
  records the misuse but cannot prevent it.

## 4. STRIDE over the protocol

| Threat | Vector | Control | Residual |
|---|---|---|---|
| **S**poofing | Forged envelope, wrong `kid`, registry entry pointing at attacker key | Ed25519 verify against registry; registry writes are themselves gated | Attacker with registry write access |
| **T**ampering | Alter body after signing | `body_sha256` over received bytes; canonical JSON for the envelope | None known |
| | Alter `op`/`res`/`tenant`/`env` after signing | All fields inside the signed message; verifier compares to its own required values | None known |
| **R**epudiation | Signer denies the action | Signature + audit record with `kid`, `jti`, envelope hash | Log tampering by A7 → ship log off-box |
| **I**nformation disclosure | Envelope leaks operation metadata | Envelope carries no secrets; `body_sha256` only | Metadata visible to a TLS-terminating proxy |
| **D**enial of service | Flood invalid envelopes | Refusal is cheap; rate limiting already exists | Registry lookups could be amplified → cache with short TTL |
| **E**levation of privilege | Replay; cross-tenant use; wrong operation; expired envelope | `jti` primary-key consumption; tenant/op/res binding; expiry; key `operations`/`tenants` scope | A key with overly broad registry scope |
| | Bypass: call the boundary without the gate | Coverage script + CI gate; gate call inside the boundary, not in a middleware that can be skipped | A5 (compromised process) can always skip |

## 5. Attack → control → test

Each row is an executable negative test in `tests/test_execution_authority.py`.

| # | Attack | Expected | Control |
|---|---|---|---|
| 1 | Valid envelope, correct everything | accept, consume once | baseline |
| 2 | Forged signature (random 64 bytes) | `BAD_SIGNATURE` | Ed25519 verify |
| 3 | Signature from a *different* valid key | `BAD_SIGNATURE` | key resolution + verify |
| 4 | Body altered after signing | `BODY_MISMATCH` | `body_sha256` |
| 5 | `op` altered after signing | `BAD_SIGNATURE` | op inside signed message |
| 6 | Envelope for a different operation presented to this boundary | `OPERATION_MISMATCH` | binding step |
| 7 | Envelope for a different resource id | `RESOURCE_MISMATCH` | binding step |
| 8 | Envelope for a different tenant | `TENANT_MISMATCH` | server-resolved tenant |
| 9 | Envelope for a different environment | `ENVIRONMENT_MISMATCH` | configured env |
| 10 | Expired envelope | `EXPIRED` | `exp > now` |
| 11 | Lifetime > 300 s | `LIFETIME_TOO_LONG` | window bound |
| 12 | `iat` in the future beyond skew | `NOT_YET_VALID` | skew bound |
| 13 | Replay of an accepted envelope | `REPLAY` | `jti` primary key |
| 14 | Revoked key | `KEY_REVOKED` | registry status |
| 15 | Retired key | `KEY_RETIRED` | registry status |
| 16 | Key not permitted for this operation | `KEY_NOT_PERMITTED` | registry `operations` |
| 17 | Key not permitted for this tenant | `KEY_TENANT_MISMATCH` | registry `tenants` |
| 18 | Unknown `kid` | `UNKNOWN_KEY` | registry lookup |
| 19 | Unknown/extra envelope field | `MALFORMED` | strict structure |
| 20 | Registry unreadable | `REGISTRY_UNAVAILABLE` (fail closed) | fail-closed read |
| 21 | Consumption store unreadable | `STORE_UNAVAILABLE` (fail closed) | fail-closed write |
| 22 | Bypass: call the boundary with no envelope, enforcement on | `ENVELOPE_REQUIRED` | gate in the boundary |
| 23 | Bypass: call the boundary with no envelope, observe mode | allowed, **audited as observe** | documented rollout mode |
| 24 | Canonicalization: key order / whitespace changed in the envelope JSON | signature still verifies (canonical form) | canonical JSON |
| 25 | Canonicalization: float or duplicate key smuggled in | `MALFORMED` | strict canonicalization |

## 6. Failure modes

| Failure | Behaviour | Why |
|---|---|---|
| Registry file missing or corrupt | refuse everything | fail closed |
| Consumption store locked | refuse (`STORE_UNAVAILABLE`) | cannot guarantee single use |
| Crash between reserve and apply | row stays `pending`; reconciliation report; **no** auto-apply | cannot prove effect did not happen |
| Crash after apply before confirm | row `pending` with an effect; operator reconciles | same |
| Clock skew between signer and server | ±60 s tolerance on `iat`, strict on `exp` | bounded, documented |
| Key rotated mid-flight | ≤300 s overlap; envelopes signed by the retired key refused after overlap | rotation must be observable |
| Two workers verify the same envelope concurrently | exactly one insert wins; the other gets `REPLAY` | database primary key |
| Audit log write fails | **refuse** the operation | an unauditable mutation is not authorized |
| Envelope replay after key revocation | `REPLAY` or `KEY_REVOKED`, both refuse | defence in depth |

## 7. What this design does not defend against

- **A5, a compromised API process.** It can skip the gate or call the store directly. The protocol
  makes this *detectable* (audit gaps, coverage script) rather than impossible. Process integrity is a
  separate problem (image signing, least-privilege DB roles).
- **A7, an insider who can rewrite both the consumption store and the audit chain.** Ship the audit
  log off-box and anchor its head hash elsewhere; that is a deployment control, not a code control.
- **A compromised human device.** The signature is genuine; the human is not.
- **Availability.** The protocol is designed to refuse, not to stay up.

## 8. Acceptance criteria for "covered"

A boundary counts as covered only when all of the following hold, each with evidence:

1. Its operation is in `execution_authority/operations.py`.
2. The boundary calls the gate in `enforce` mode for that operation.
3. The coverage script reports it as covered (no exemption).
4. An acceptance test and a refusal test exist and pass.
5. The audit record for both outcomes is present and chain-valid.

Until then, the honest statement is: "one boundary is enforced and tested; the rest are inventoried."

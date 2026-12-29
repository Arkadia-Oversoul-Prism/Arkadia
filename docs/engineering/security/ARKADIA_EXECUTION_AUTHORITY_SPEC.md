# Arkadia One — Execution Authority Protocol (Phase 2 specification)

Status: **proposed**. No part of this protocol is deployed or enforced in production. Phase 3
implements one vertical slice and tests it; coverage is not claimed.

Companion documents: `ARKADIA_MUTATION_SURFACE_INVENTORY.md` (what must be covered) and
`ARKADIA_EXECUTION_AUTHORITY_THREAT_MODEL.md` (what can go wrong).

## 1. Problem statement

Arkadia One currently answers "is this caller authenticated?" (a bearer token) and, on the
engineering path only, "did a human authorize this class of work?" (an `ew_authorizations` row).
It cannot answer, for an arbitrary mutation:

> Did a specific human, holding a specific key, authorize *this exact operation* on *this exact
> resource* in *this tenant* and *this environment*, once, and can anyone verify that later without
> trusting the service that performed it?

A bearer token answers none of that: it is replayable, unbounded in scope, and unverifiable after the
fact. A database row answers none of that either: its provenance is whatever process wrote it.

## 2. Design constraints

1. **Asymmetric only.** Verification must not require the ability to mint. Any symmetric scheme
   (HMAC) fails this: a verifier that holds the secret can forge. HMAC is not public-key
   cryptography, and a signature scheme that shares a secret between signer and verifier provides
   non-repudiation for nobody.
2. **Not a token.** The envelope authorizes one operation on one resource once. It is not a session
   credential and must not be cached for reuse.
3. **Fail closed.** Unreadable registry, unreadable consumption store, unknown key, missing tenant →
   refuse. A verifier that cannot check must not allow.
4. **Verifiable offline.** An auditor holding only the public keys and the audit log must be able to
   re-verify every past decision.
5. **No new authority source.** The protocol records and refuses; it does not invent permission. Where
   the repository already has a human-authority spine (`ew_authorizations` + revocation), the envelope
   *references* it rather than replacing it.
6. **Boring cryptography.** Ed25519 (RFC 8032) from a maintained library. No custom primitives.

Why Ed25519: deterministic signatures (no per-signature randomness to get wrong), 32-byte keys,
64-byte signatures, no malleability, fast verification, and a small well-audited surface. ECDSA would
add nonce-reuse hazards; RSA would add size and padding hazards; both buy nothing here.

### 2.1 Relationship to the existing executive broker tokens

`executive_office/broker.py` already issues Ed25519 JWT machine tokens and
`executive_office/tokens.py::verify_machine_token` already verifies them and re-reads the live delegation
record. That framework is the closest prior art and this protocol is designed to sit on top of it rather
than beside it:

| | broker token (exists) | execution authority (this spec) |
|---|---|---|
| Subject | a principal | one operation on one resource |
| Lifetime | token window | ≤ 300 s, single use |
| Replay | reusable until expiry | `jti` consumed atomically |
| Binding | audience + capabilities | op, resource, tenant, environment, body hash |
| Verifiable by a third party | yes | yes |

A broker token answers "who is calling". It cannot answer "may this exact mutation happen once". Both are
needed; neither substitutes for the other. The broker's key directory and its delegation re-read are the
natural implementations of this protocol's registry and `delegation_checker`.

## 3. Envelope

A signature over a canonical JSON object. Field names are short but fixed.

```json
{
  "v": 1,
  "alg": "Ed25519",
  "kid": "ao1.2026-12.7f3c",
  "iss": "human:person_8f21",
  "iat": 1798500000,
  "exp": 1798500300,
  "jti": "b7f1c0d2e9a44f6c8d1e5a3b2c9d0e7f",
  "op": "provider_key.write",
  "res": { "type": "provider_key", "id": "openai" },
  "tenant": "org:4d1c…",
  "env": "production",
  "body_sha256": "9f2c…",
  "delegation": { "authorization_id": "auth-…", "epoch": 3 },
  "sig": "base64url(64 bytes)"
}
```

| field | meaning | rules |
|---|---|---|
| `v` | protocol version | integer, must be `1` |
| `alg` | algorithm | literal `"Ed25519"`; anything else is refused |
| `kid` | key id | must resolve in the registry; format `ao1.<period>.<8 hex>` |
| `iss` | signer identity | `human:<subject>` or `service:<name>`; must equal the registry entry's principal |
| `iat` / `exp` | validity window | integers (Unix seconds); `exp > iat`; `exp - iat <= 300`; `iat <= now + 60`; `exp > now` |
| `jti` | nonce / idempotency key | 32–64 chars of `[A-Za-z0-9_-]`, ≥128 bits of entropy, generated per signature |
| `op` | operation name | from the operation registry; must equal the operation the boundary requires |
| `res` | resource | `{type, id}`; both must equal what the boundary is mutating |
| `tenant` | tenant | `personal:<uid>` or `org:<id>`; must equal the tenant resolved by the server, never taken from the envelope |
| `env` | environment | must equal the server's configured environment (`production`, `staging`, `development`) |
| `body_sha256` | payload hash | hex SHA-256 of the request body bytes as received (empty body → SHA-256 of `""`) |
| `delegation` | optional authority reference | when the boundary requires a human authorization record |
| `sig` | signature | base64url, unpadded, 64 bytes |

Unknown fields are **refused**, not ignored: a field the verifier does not understand is a field the
signer believed meant something.

### 3.1 Canonical serialization

`canonical_json(value)`:

- UTF-8 output, no BOM.
- Object keys sorted by code point; duplicate keys are an error, not "last wins".
- Separators exactly `,` and `:` — no whitespace.
- Strings: Unicode NFC normalised before encoding; escaped only where JSON requires it; non-ASCII
  emitted literally (`ensure_ascii=False`).
- Numbers: **integers only**. Floats are refused anywhere in the envelope. (Float formatting is the
  classic canonicalization bug; excluding floats removes the class.)
- Booleans and `null` are literal. No `NaN`/`Infinity`.

The signed message is:

```
ASCII("AO1-EXEC-AUTH-v1") || 0x0A || ASCII(base64url(canonical_json(envelope_without_sig)))
```

The domain-separation prefix prevents a signature made here from being valid in any other protocol
that signs JSON.

`body_sha256` binds the envelope to the bytes it authorizes. The server hashes the **received body
bytes**, not a re-serialized parse, so JSON key order and whitespace in the request cannot be used to
change meaning after signing.

## 4. Verification algorithm

Order matters; each step refuses on failure and writes an audit record with its code.

1. **Transport**: read the envelope from a dedicated header (`X-Arkadia-Execution-Authority`) as
   base64url JSON. Reject > 8 KiB, non-UTF-8, malformed base64.
2. **Structure**: parse; enforce field set, types, sizes, `v`/`alg`. Reject unknown fields.
3. **Key resolution**: `kid` → registry entry. Absent, malformed, `revoked`, `retired`, or
   `not_before`/`not_after` outside the window → refuse. Registry unreadable → refuse.
4. **Time**: `exp > now`, `iat <= now + 60`, `exp - iat <= 300`.
5. **Signature**: Ed25519 verify over the signed message. Any exception → refuse.
6. **Binding**: `op`, `res.type`, `res.id`, `env` must equal what the boundary requires. `tenant` must
   equal the tenant the *server* resolved from the session — the envelope's tenant is compared, never
   trusted.
7. **Payload**: `body_sha256` must equal SHA-256 of the received body bytes.
8. **Delegation** (only where required): the referenced `ew_authorizations` row must exist, belong to
   `iss`, be unexpired, be unrevoked (`assert_dispatchable`), and its scope must contain `op` and the
   resource.
9. **Consumption**: insert `jti` into the consumption store. A `PRIMARY KEY` conflict is a replay.
   The insert and the effect are ordered as described in §6.
10. **Audit**: append a record (§8) for **every** outcome, including refusals.

### 4.1 Why expiry is not replay prevention

A validity window only bounds *when* a stolen envelope can be used. Without a nonce and a consumption
record, an attacker replays it inside the window — or, if the window is long, for as long as it lasts.
Expiry limits the blast radius; the `jti` consumption record is what makes a second use impossible.
Both are required and they solve different problems.

## 5. Key registry

A JSON document (file or table) keyed by `kid`:

```json
{
  "version": 1,
  "environment": "production",
  "keys": {
    "ao1.2026-12.7f3c": {
      "principal": "human:person_8f21",
      "public_key": "base64url(32 bytes)",
      "status": "active",
      "not_before": 1798000000,
      "not_after": null,
      "operations": ["provider_key.write", "provider_key.delete"],
      "tenants": ["org:4d1c…"],
      "created_at": 1798000000,
      "rotated_from": null,
      "comment": "sovereign workstation key"
    }
  },
  "revoked": [
    { "kid": "ao1.2026-11.aa11", "at": 1798100000, "reason": "laptop lost", "by": "human:person_8f21" }
  ]
}
```

Rules:

- **Registration is out of band.** A public key is added by a human ceremony (reviewed commit or an
  operator with sovereign access), never by the caller it will authenticate.
- **Scope is in the registry, not the envelope.** `operations` and `tenants` limit what a key may
  authorize even if the envelope asks for more. A key with no `operations` list authorizes nothing.
- **Rotation**: publish the new `kid` with `status: active`, keep the old key `active` for an overlap
  no longer than one envelope lifetime (≤ 300 s), then set `retired`. Retired keys verify nothing;
  their entries and past audit records stay, so history remains verifiable.
- **Revocation**: set `status: revoked` **and** append to `revoked` with reason and actor. Revocation
  is durable and append-only. An unreadable revocation list refuses everything (fail closed).
- **Compromise**: revoke the `kid`, then enumerate the consumption store for envelopes from that key
  inside the exposure window and re-examine the effects. Rotation alone does not undo past
  signatures — only the audit trail can tell you what was done.
- Private keys never live in this repository, in CI variables, or in the API process. Human keys
  belong on the human's device (ideally hardware-backed); automation keys belong to the automation.

## 6. Consumption, idempotency and failure recovery

Consumption and effect cannot always be one transaction (an effect may be an external API call), so
the store is a small state machine keyed by `jti`:

```
        reserve                apply                 confirm
  ∅ ──────────────▶ pending ──────────▶ applied ──────────▶ applied(outcome)
        (atomic insert)          (effect performed)      (outcome recorded)
```

- **reserve**: `INSERT INTO consumed(jti, kid, op, res_id, tenant, env, body_sha256, state, at)`.
  Conflict → `409 REPLAY` (the `jti` has been seen).
- **apply**: perform the effect.
- **confirm**: update the row to `applied` with `outcome_hash`.

Recovery rules, stated plainly because this is where designs usually lie:

- A second envelope with the **same `jti`** is always refused, whether the first is `pending` or
  `applied`. It is never silently retried: the verifier cannot prove the first attempt did not take
  effect.
- A **new `jti`** over the same operation and resource is a *new decision* and must be re-signed by
  the human. Automatic retry by a client is therefore impossible by construction; a retrying client
  must obtain a fresh envelope.
- A `pending` row older than the maximum effect duration is reported by a reconciliation job and
  requires an operator to resolve it against the audit log. It is never auto-cleared into `applied`.

This is deliberately strict. The alternative — treating a repeated `jti` as an idempotent retry —
lets an attacker who captures one envelope replay it after the effect, and lets a crashed request be
silently double-applied.

## 7. Operations registry and coverage enforcement

Every mutation boundary is named by an operation string, e.g. `provider_key.write`,
`knowledge.note.create`, `github.pull_request.create`, `deploy.production`.

- `execution_authority/operations.py` holds the registry: `op → {description, resource_type,
  required_scope, delegation_required}`.
- `scripts/ao_execution_authority_coverage.py` scans the mutation surface (reusing the Phase 1
  scanner) and **fails** if a mutating route or write path is neither mapped to an operation nor
  listed in an explicit exemption table with a justification and an owner.
- Coverage is therefore a number that can be printed and a CI gate that can go red — not a claim.

A boundary is "covered" only when: it is in the registry, it calls the gate, the gate is in `enforce`
mode for its operation, and a test proves both acceptance and refusal.

## 8. Audit records

Append-only JSONL, one record per verification attempt, written even when the attempt is refused:

```json
{
  "at": 1798500001.42,
  "outcome": "accepted" | "refused",
  "code": "OK" | "REPLAY" | "EXPIRED" | …,
  "op": "provider_key.write",
  "res": {"type": "provider_key", "id": "openai"},
  "tenant": "org:4d1c…",
  "env": "production",
  "kid": "ao1.2026-12.7f3c",
  "iss": "human:person_8f21",
  "jti": "b7f1…",
  "body_sha256": "9f2c…",
  "envelope_sha256": "c41a…",
  "prev": "sha256 of previous record",
  "hash": "sha256 of this record without `hash`"
}
```

`prev`/`hash` make the log tamper-evident: deleting or editing a record breaks the chain, and an
auditor can re-verify each `sig` against the registry snapshot. The chain is evidence of *sequence*,
not of truth: an attacker with write access to the log can rewrite the whole chain, which is why the
log should also be shipped off-box.

## 9. Trust boundaries and non-goals

Trusted: the verifier's own process image, the registry contents at verification time, the
consumption store's atomicity (the database's `PRIMARY KEY`).

Not trusted: the client, the transport beyond TLS, the envelope's tenant claim, the request body
before hashing, and any log the verifier has not shipped elsewhere.

Non-goals: this protocol does not authenticate users (Firebase does), does not encrypt anything, does
not replace TLS, does not protect against a compromised server that simply stops calling the gate, and
does not make a compromised signing key harmless — it makes compromise *visible and bounded*.

## 10. Rollout

1. Phase 3 (this pulse): core module, gate, one boundary wired, observe mode by default, negative
   tests.
2. Fix F-1 independently: require authentication on the provider-key and TTS-key routes. The envelope
   is not a substitute for a bearer token; it is an additional, narrower check.
3. Enable `enforce` per operation, one boundary at a time, each with an acceptance test and a
   documented rollback (set the operation back to `observe`).
4. Extend to the engineering spine by having `ew_authorizations` carry the envelope's `jti` and
   `kid`, so the row is provably the record of a signed human decision.
5. Only after every boundary is in `enforce` **and** the coverage script passes with zero exemptions
   may anyone claim system-wide coverage.

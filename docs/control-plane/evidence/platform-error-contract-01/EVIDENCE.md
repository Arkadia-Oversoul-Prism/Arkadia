# Platform error contract (CONTRACT-02 §6) — evidence

**Programme:** Arkadia Ecosystem Integration Programme (`ARK-ECOSYSTEM-001`)
**Pulse:** 07
**Deliverable:** Arkadia One (universal foundation)
**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Branch:** `feat/platform-error-contract-01`
**Base SHA:** `a64b7a9cb90819b3ddb56b9e69004da701a7aa30` (`main`, verified at pulse start)
**Bounded move:** make every failure of `/api/platform/v1` obey the error contract that surface
publishes, so an adapter can branch on a stable machine code.

State vocabulary is unchanged: this closes a *transport contract* gap. It is not acceptance, not
delivery and not commissioning.

---

## 1. Defect — measured, not inferred

CONTRACT-02 §6 fixes one failure shape for the versioned surface:

```json
{"error": {"code": "WORKSPACE_MEMBERSHIP_REQUIRED", "message": "...", "request_id": "..."}}
```

Measured on `a64b7a9c` with the composed router (`TestClient`, isolated SQLite, one authenticated
subject substituted for `require_auth`):

| Request | Status | Body before this change |
| --- | --- | --- |
| `GET /api/platform/v1/organisation-workspaces/absent` | 404 | `{"detail": {"code": "WORKSPACE_NOT_FOUND", "message": "..."}}` |
| `PATCH …/absent` without `If-Match` | 422 | `{"detail": [{"type": "missing", "loc": ["header", "If-Match"], "input": null}]}` |
| anonymous `GET /api/platform/v1/me` | 401 | `{"detail": "Authentication required"}` |
| anonymous action on the surface | 401 | `{"detail": "Authentication required"}` |
| rate limited (shared limiter) | 429 | `{"detail": "Rate limit exceeded…", "retry_after": n}` |

Three different payload shapes, **no machine code at all for the unauthenticated case**, and no
correlation identifier on any of them. CONTRACT-02 §8 item 7 requires an adapter to
"translate platform failures without turning unavailable / forbidden into empty success", and §12
lists failure semantics (`401/403/404/409/422/429/503`) as a conformance gate. A caller cannot do
that against a bare string.

Two existing tests pinned the defect rather than the contract
(`test_platform_product_registry_router.py`, `test_platform_identity_introspection.py`, both asserting
`["detail"]["code"]`). They were re-pointed in the same change, with the superseded form named in a
comment: a pin that freezes a contract violation makes the repair look like a regression.

## 2. Change

| File | Change |
| --- | --- |
| `solspire/platform_contract.py` (new) | `STATUS_CODES` / `DEFAULT_MESSAGES`, `error_body`, `request_id_for`, `http_error_response`, `validation_error_response`, `rate_limited_response`, `is_platform_path`, and `PlatformContractRoute` |
| `solspire/platform_workspace_router.py` | `route_class=PlatformContractRoute` on the versioned router (2 inserted lines) |
| `api/rate_limit.py` | the shared limiter emits the documented envelope for platform paths only; every other path keeps its existing body |
| `tests/test_platform_error_contract.py` (new) | 14 nodes |
| `tests/test_platform_product_registry_router.py`, `tests/test_platform_identity_introspection.py` | re-pointed at `error.code`; the cross-tenant indistinguishability assertion now compares the fields that can carry tenant information |

`api/main.py` is **untouched** (still 2600 lines, `py_compile` clean).

### Why a route class rather than an application exception handler

An `app.add_exception_handler(StarletteHTTPException, …)` would be application-wide and would have
to reproduce FastAPI's default behaviour for every other surface — the same "two sources of truth"
risk this programme keeps recording. `APIRouter(route_class=…)` wraps only this router's handlers,
so non-platform surfaces cannot change shape by construction. The 401 from the shared `require_auth`
dependency and the pydantic 422 both pass through the route handler, which is why the envelope
covers them without a second auth implementation.

## 3. Tests

```
PYTHONPATH=$PWD python -m pytest tests/test_platform_error_contract.py -q
   14 passed

PYTHONPATH=$PWD python -m pytest tests/test_platform_error_contract.py \
  tests/test_platform_product_registry_router.py tests/test_platform_identity_introspection.py \
  tests/test_platform_workspace_router.py tests/test_platform_product_registry.py -q
   45 passed

PYTHONPATH=$PWD python -m pytest tests/architecture tests/test_gov04_platform_preconditions.py \
  tests/test_openapi_security_production_contract.py tests/test_openapi_boundary_determinism.py \
  tests/test_boot_syntax_boundary.py tests/test_ci_gate_trigger_coverage.py \
  tests/test_gate_filter_selection.py -q
   313 passed
```

Composed-application probe (the real `api.main:app`, not the test fixture):

```
GET /api/platform/v1/me -> 401
{"error": {"code": "IDENTITY_REQUIRED", "message": "Authentication required",
           "request_id": "REQ-725117a86bd44f1c"}}
GET /health -> 200 {"status": "radiant", "path": "/health"}
```

### Negative controls

1. **The envelope is produced by the wiring, not by the domain layer.** Removing
   `route_class=PlatformContractRoute` from the real router reddens **8** of the 14 nodes
   (`test_unauthenticated_request_carries_a_machine_code`,
   `test_hidden_workspace_keeps_its_domain_code`,
   `test_non_administrator_mutation_is_403_in_the_envelope`,
   `test_stale_if_match_is_409_in_the_envelope`,
   `test_validation_failure_publishes_the_field_but_never_the_payload`,
   `test_caller_request_id_is_echoed_so_logs_correlate`,
   `test_generated_request_ids_are_unique_per_exchange`,
   `test_every_platform_route_uses_the_contract_route_class`) and restoring the file byte-identically
   returns **14 passed**. The restore was verified by `git diff --stat` (exactly 2 insertions).
2. **Scope does not leak.** `test_negative_control_default_route_class_keeps_the_fastapi_shape` and
   `test_negative_control_non_platform_surface_keeps_its_default_shape` assert FastAPI's default
   `{"detail": …}` on a platform-prefixed route built without the class and on a non-platform route
   in an app that includes the real router.
3. **The limiter is scoped by path.** `test_platform_rate_limit_uses_the_envelope_and_other_paths_do_not`
   drives `RateLimitMiddleware` with two one-request limits and asserts the platform path gets
   `error.code == "RATE_LIMITED"` + `Retry-After` + `X-Request-Id`, while `/elsewhere/limited` keeps
   `{"detail", "retry_after"}`.

### Payload protection

`validation_error_response` publishes only `field` and `message`. Pydantic's `input` and `ctx` are
dropped, and the test submits a secret-shaped rejected value (`TENANT-SECRET-VALUE-9f3a`) and
asserts it appears nowhere in the response body — CONTRACT-02 §4.3 forbids reflecting token
material, and a rejected value can be credential-shaped.

## 4. Deliberate limitations (recorded, not papered over)

- **405 is not enveloped.** A method mismatch is decided by Starlette's router before any route
  handler is selected, so it never reaches `PlatformContractRoute`. Closing it needs an
  application-level handler, which is the wide-blast-radius change this pulse avoided. Recorded as
  follow-on work; the practical impact is small (a wrong verb, not a wrong decision).
- **5xx from an unhandled exception is not enveloped** for the same reason (Starlette's
  `ServerErrorMiddleware` sits outside the route). Adapters must treat a non-JSON 5xx as
  `UNAVAILABLE`, which is what §8 item 7 asks for anyway.
- **The new suite is SQLite-parameterised here and not added to
  `.github/workflows/solspire-postgres-persistence.yml`**, because the open idempotency branch
  (#813) already edits that workflow; adding a second editor of the same file would manufacture a
  conflict for no gain. The suite reuses the fixture of
  `test_platform_product_registry_router.py`, which *is* executed there under PostgreSQL, so the
  dialect exposure is already covered by a file that ships with this repo.

## 5. Composition notes

- **#813 (idempotency, open)** edits `solspire/platform_workspace_router.py` at its import block and
  adds `@idempotent` to each mutation. This pulse adds one import line adjacent to that region and
  two lines on the `APIRouter(...)` call. Expect a small textual conflict on the import block when
  either is rebased; the changes are semantically independent (a replayed request answered from the
  idempotency store will now carry the §6 envelope, which is what both changes want).
- **#816 / #817 (register, open)** and this pulse all update
  `docs/programme/ARK-ECOSYSTEM-001-REGISTER.md`. This pulse's register update is built **on #817's
  register state** (which itself carries pulse 05), so merging this PR delivers pulse 05, 06 and 07
  records in one file and #816/#817 become redundant. That is stated in the PR body so the owner can
  choose: merge this and close the other two, or merge them first and this rebases.

## 6. Gates

- **G1 Architecture:** unchanged in direction — no new authority, no second store, one router-owned
  serialization. `tests/architecture` 11/11 green.
- **G3 Security:** improved. Uniform machine codes, correlation ids usable in audit trails, and
  rejected payloads are no longer reflected. Still open: no pen-test, no machine identity, no
  documented rate-limit policy per platform operation.
- **G4 Testing:** +14 nodes with three classes of negative control.
- **G2 Implementation:** the §6 failure contract is now implemented for domain errors, validation,
  authentication and rate limiting on `/api/platform/v1`.
- **G5 CI:** to be read on the submitted head; not claimed here.
- **Not moved:** G6, G7, G9, G10. M5/M6 remain BLOCKED on contract ratification and the authorised
  tenant mapping (human authority).

# Pulse 36 evidence — F-1 credential-route authorization

**Repository:** `Arkadia-Oversoul-Prism/Arkadia`
**Base:** `769242cba4acaa8ab8fbb9c3db3710dfea5da18a` (`origin/main`)
**Repair commit:** `efa39a49`
**Branch:** `security/credential-route-authorization-01`
**Record:** [`../pulses/PULSE-36.md`](../pulses/PULSE-36.md)

## Files

| Artefact | What it is |
| --- | --- |
| `mutation_auth_probe_after_f1.json` | The **same** probe script that produced the pre-repair evidence (`docs/engineering/evidence/mutation_auth_probe.json`, pulse `AO-EXEC-AUTH-01`), re-run on the repaired tree. `unauthenticated_mutations_accepted: []`; the `POST /api/goals` control still 401. |

The pre-repair file is **not** overwritten. Before/after are two artefacts from one script, so the
contrast cannot be an artefact of changing the instrument.

## Reproduce

```bash
pip install -r requirements.txt
export PYTHONPATH=$PWD/archive/legacy_python

# after-repair probe (writes only to a temp SOLSPIRE_DATA_DIR)
python scripts/ao_mutation_auth_probe.py

# the boundary
python -m pytest tests/test_credential_route_authorization.py -q -rEf          # 24 passed
python -m pytest tests/test_execution_authority.py tests/test_openapi_boundary_determinism.py -q
python -m pytest tests/architecture -q                                          # 11 passed
python -m pytest tests/ -q -rEf --continue-on-collection-errors                 # 12-node set, see record
```

## Measured classification change

Read from the live `app.openapi()`; the fixture diff in the repair commit is the same set.

| Operation | Before | After |
| --- | --- | --- |
| `POST /api/provider-keys` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `DELETE /api/provider-keys/{provider}` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `PATCH /api/provider-keys/{provider}/reset-quota` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `POST /api/tts/keys` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `DELETE /api/tts/keys/{key_id}` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `PATCH /api/tts/keys/{key_id}/activate` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `PATCH /api/tts/keys/{key_id}/reset-quota` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `POST /api/keys/pool/reset` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `PATCH /api/keys/{key_id}/reset-quota` | `anonymous_no_auth_guard` | `firebase_bearer_sovereign` |
| `POST /api/keys` | `optional_firebase_bearer` | `firebase_bearer` |
| `DELETE /api/keys/{key_id}` | `optional_firebase_bearer` | `firebase_bearer` |
| `PATCH /api/keys/{key_id}/activate` | `optional_firebase_bearer` | `firebase_bearer` |

Unchanged and **still anonymous**: `GET /api/provider-keys`, `GET /api/tts/keys`,
`GET /api/keys/pool`, and the anonymous branch of `GET /api/keys` — recorded as **F-1b**, not fixed.

## Not claimed

No merge, no deployment, no production data, no credential rotation, no acceptance. The sovereign
gate was exercised against the **local** node registry; whether the deployed operator holds
`access_level >= 3` was not observed.

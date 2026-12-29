"""
API key management endpoints — extracted from api/main.py (Phase 2
decomposition).

  /api/keys            — per-user multi-key Gemini store
  /api/provider-keys   — one key per provider (gemini/openai/claude/deepseek)
  /api/keys/pool       — distributed Gemini pool status / reset
  /api/tts/keys        — multi-key TTS / ElevenLabs store

Authorization follows the ownership of the store being written:

  * A *per-user* store (`api.user_key_store`) holds rows the caller owns, so its
    writes require an authenticated identity (`require_auth`).
  * A *process-global* store (`api.key_manager`, `api.key_pool`,
    `api.provider_key_store`, `api.tts_key_manager`) holds the credentials this
    deployment spends on behalf of every caller. Overwriting or deleting them is
    a deployment-operator action, so those writes require `require_sovereign`.

Both guards are FastAPI dependencies rather than inline calls so the OpenAPI
auth-boundary oracle (`api.openapi_security`) can classify them from the route's
dependency tree instead of guessing from handler text.

The anonymous branches these guards replace were reachable with no credential at
all: an unauthenticated caller could store, replace and delete the provider and
TTS credentials the system itself uses. `scripts/ao_mutation_auth_probe.py`
records the pre-repair behaviour; `tests/test_credential_route_authorization.py`
holds the repaired boundary.

Reads follow the same ownership rule, because a masked credential is still a
disclosure: it carries a prefix, a suffix and the presence of every provider.
`GET /api/keys` served the *process-global* store to an anonymous caller and is
now the caller's own rows; the three global reads
(`/api/provider-keys`, `/api/tts/keys`, `/api/keys/pool`) require `require_sovereign`.
The reads were left anonymous in the write repair deliberately, so that change
could be reviewed on its own; `tests/test_credential_read_authorization.py` holds
this one.
"""
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request

logger = logging.getLogger("arkadia")

try:
    from api.auth import require_auth as _require_auth
    from api.auth import require_sovereign as _require_sovereign
except Exception:  # pragma: no cover - api.auth is a core module; fail closed
    async def _require_auth(request):  # type: ignore
        raise HTTPException(status_code=401, detail="Authentication required")

    async def _require_sovereign(request):  # type: ignore
        raise HTTPException(status_code=401, detail="Authentication required")

router = APIRouter()


def _require_execution_authority(request: Request, *, operation: str, resource_id: str,
                                 body: bytes) -> None:
    """Consult the execution-authority gate (no-op unless a mode is configured)."""
    from api.execution_authority import require_authority

    require_authority(
        request=request, operation=operation, resource_id=resource_id, body=body
    )


@router.get("/api/keys")
async def api_list_keys(user: dict = Depends(_require_auth)):
    """List the authenticated caller's own keys.

    This read used to fall through to the process-global store for an anonymous
    caller, which disclosed that deployment's masked Gemini keys.
    """
    from api.user_key_store import get_user_keys
    return {"keys": get_user_keys(user["uid"])}


@router.post("/api/keys")
async def api_add_key(request: Request, user: dict = Depends(_require_auth)):
    """Add a new API key for the authenticated user."""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    key = (body.get("key") or "").strip()
    label = (body.get("label") or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="'key' is required")
    from api.user_key_store import add_user_key
    try:
        return add_user_key(user["uid"], key, label)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.delete("/api/keys/{key_id}")
async def api_remove_key(key_id: str, user: dict = Depends(_require_auth)):
    """Remove an API key belonging to the authenticated user."""
    from api.user_key_store import remove_user_key
    ok = remove_user_key(user["uid"], key_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"deleted": key_id}


@router.patch("/api/keys/{key_id}/activate")
async def api_activate_key(key_id: str, user: dict = Depends(_require_auth)):
    """Set the active API key for the authenticated user."""
    from api.user_key_store import set_active_user_key
    ok = set_active_user_key(user["uid"], key_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"active": key_id}


@router.patch("/api/keys/{key_id}/reset-quota")
async def api_reset_quota(key_id: str, _operator: dict = Depends(_require_sovereign)):
    """Reset quota for a key in the process-global Gemini store."""
    from api.key_manager import reset_quota
    ok = reset_quota(key_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"reset": key_id}


@router.get("/api/provider-keys")
async def api_list_provider_keys(_: dict = Depends(_require_sovereign)):
    """List one key entry per provider (masked), including env-var sources.

    The masked value carries a prefix, a suffix and provider presence, so this is
    deployment configuration and belongs to the operator, not to any caller.
    """
    from api.provider_key_store import list_keys
    return {"keys": list_keys()}


@router.post("/api/provider-keys")
async def api_set_provider_key(request: Request, _operator: dict = Depends(_require_sovereign)):
    """Store or replace the key for a given provider."""
    raw = await request.body()
    try:
        body = json.loads(raw) if raw else {}
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    provider = (body.get("provider") or "").strip().lower()
    key = (body.get("key") or "").strip()
    label = (body.get("label") or "").strip()
    if not provider or not key:
        raise HTTPException(status_code=400, detail="'provider' and 'key' are required")
    _require_execution_authority(
        request, operation="provider_key.write", resource_id=provider, body=raw
    )
    from api.provider_key_store import set_key
    try:
        result = set_key(provider, key, label)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    logger.info("[provider-keys] stored key for %s", provider)
    return result


@router.delete("/api/provider-keys/{provider}")
async def api_remove_provider_key(provider: str, request: Request,
                                  _operator: dict = Depends(_require_sovereign)):
    _require_execution_authority(
        request, operation="provider_key.delete", resource_id=provider.lower(), body=await request.body()
    )
    from api.provider_key_store import remove_key
    ok = remove_key(provider)
    if not ok:
        raise HTTPException(status_code=404, detail="No stored key for this provider")
    return {"removed": provider}


@router.patch("/api/provider-keys/{provider}/reset-quota")
async def api_reset_provider_quota(provider: str, request: Request,
                                   _operator: dict = Depends(_require_sovereign)):
    _require_execution_authority(
        request, operation="provider_key.quota_reset", resource_id=provider.lower(),
        body=await request.body(),
    )
    from api.provider_key_store import reset_quota
    ok = reset_quota(provider)
    if not ok:
        raise HTTPException(status_code=404, detail="No stored key for this provider")
    return {"provider": provider, "quota_reset": True}


@router.get("/api/keys/pool")
async def api_key_pool_status(_: dict = Depends(_require_sovereign)):
    """Report the live Gemini key pool: total / available / cooled keys."""
    from api.key_pool import pool_snapshot
    snap = pool_snapshot()
    return {"size": snap["size"], "available": snap["available"], "cooled": snap["cooled"], "strategy": "round-robin (load-balanced) — concurrent callers spread across the pool"}


@router.post("/api/keys/pool/reset")
async def api_key_pool_reset(_operator: dict = Depends(_require_sovereign)):
    """Clear all Gemini key cooldowns in the process-global pool."""
    from api.key_pool import reset_all
    reset_all()
    return {"reset": True}


@router.get("/api/tts/keys")
async def api_list_tts_keys(_: dict = Depends(_require_sovereign)):
    from api.tts_key_manager import list_keys
    return {"keys": list_keys()}


@router.post("/api/tts/keys")
async def api_add_tts_key(request: Request, _operator: dict = Depends(_require_sovereign)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")
    key = (body.get("key") or "").strip()
    label = (body.get("label") or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="'key' is required")
    try:
        from api.tts_key_manager import add_key
        return add_key(key, label)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.delete("/api/tts/keys/{key_id}")
async def api_remove_tts_key(key_id: str, _operator: dict = Depends(_require_sovereign)):
    from api.tts_key_manager import remove_key
    ok = remove_key(key_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"deleted": key_id}


@router.patch("/api/tts/keys/{key_id}/activate")
async def api_activate_tts_key(key_id: str, _operator: dict = Depends(_require_sovereign)):
    from api.tts_key_manager import set_active
    ok = set_active(key_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"active": key_id}


@router.patch("/api/tts/keys/{key_id}/reset-quota")
async def api_reset_tts_quota(key_id: str, _operator: dict = Depends(_require_sovereign)):
    from api.tts_key_manager import reset_quota
    ok = reset_quota(key_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"reset": key_id}


# Source connections are mounted through this already-mounted router so the
# composition root does not need a second API registration path.
try:
    from api.source_routes import router as _source_router
    router.include_router(_source_router)
except Exception as _source_err:
    logger.warning("[SOURCES] Source connection router skipped: %s", _source_err)

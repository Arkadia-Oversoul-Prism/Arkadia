"""Idempotency keys for platform mutations (CONTRACT-02 section 7).

The guarantee is deliberately narrow and true. When a caller supplies an
``Idempotency-Key`` on a mutating platform request, the server binds that key to
the authenticated subject, the operation and a canonical digest of the request:

* replay with the same digest returns the original result;
* replay with a different digest returns ``409 idempotency_key_conflict``;
* a replay that arrives while the first attempt is still running returns
  ``409 idempotency_in_progress``.

Requests that omit the header are not deduplicated. Section 7 says every
mutating request *accepts* a key, not that one is required; a hard requirement
would break every existing client and test, which the backward-compatibility
gate forbids.

The unique row is ``(subject_ref, operation, idem_key)``. Because the subject is
part of the scope, one tenant can never replay another tenant's result — that
cross-tenant-safety property is why the binding includes the subject rather than
the key alone.
"""
from __future__ import annotations

import functools
import hashlib
import inspect
import json
import sqlite3
import time
import typing
import uuid

from fastapi import HTTPException, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from persistence import durable
from solspire import organisation_workspace_manager as workspaces
from solspire.organisation_workspace_manager import canonical_subject_ref

_SCHEMA: tuple[str, ...] = (
    """CREATE TABLE IF NOT EXISTS platform_idempotency_keys (
        id TEXT PRIMARY KEY,
        subject_ref TEXT NOT NULL,
        operation TEXT NOT NULL,
        idem_key TEXT NOT NULL,
        request_digest TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'IN_PROGRESS',
        response_status INTEGER,
        response_body TEXT,
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL
    )""",
    """CREATE UNIQUE INDEX IF NOT EXISTS uq_platform_idempotency_scope
        ON platform_idempotency_keys(subject_ref, operation, idem_key)""",
)

#: ``begin`` outcomes.
NEW = "new"
REPLAY = "replay"
CONFLICT_DIGEST = "conflict_digest"
IN_PROGRESS = "in_progress"


class IdempotencyStore:
    """Durable record of idempotency keys, in the shared platform database."""

    def _connect(self):
        conn = durable.connect(
            workspaces._DB_PATH, _SCHEMA, key="platform_idempotency_v1"
        )
        # Concurrent writers in a test (and briefly in production) should wait for
        # the row lock instead of failing instantly with "database is locked".
        if isinstance(conn, sqlite3.Connection):
            conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def begin(self, subject_ref: str, operation: str, idem_key: str, digest: str) -> dict:
        """Claim the key, or classify an existing claim.

        The insert is authoritative: the unique scope makes exactly one caller
        the winner. Any other caller re-reads the row and is told whether the
        stored request matches (replay / in progress) or not (conflict).
        """
        now = time.time()
        conn = self._connect()
        try:
            try:
                conn.execute(
                    """INSERT INTO platform_idempotency_keys
                       (id,subject_ref,operation,idem_key,request_digest,status,
                        created_at,updated_at)
                       VALUES (?,?,?,?,?,'IN_PROGRESS',?,?)""",
                    (str(uuid.uuid4()), subject_ref, operation, idem_key, digest, now, now),
                )
                conn.commit()
                return {"state": NEW}
            except Exception as exc:  # noqa: BLE001 - classified by the re-read below
                conn.rollback()
                insert_error = exc

            row = conn.execute(
                """SELECT request_digest,status,response_status,response_body
                   FROM platform_idempotency_keys
                   WHERE subject_ref=? AND operation=? AND idem_key=?""",
                (subject_ref, operation, idem_key),
            ).fetchone()
            if row is None:
                # The insert failed for a reason other than the unique scope; surface it.
                raise insert_error
            if row["request_digest"] != digest:
                return {"state": CONFLICT_DIGEST}
            if row["status"] == "COMPLETED":
                return {
                    "state": REPLAY,
                    "response_status": row["response_status"],
                    "response_body": row["response_body"],
                }
            return {"state": IN_PROGRESS}
        finally:
            conn.close()

    def complete(self, subject_ref: str, operation: str, idem_key: str, digest: str,
                 status: int, body_json: str) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """UPDATE platform_idempotency_keys
                   SET status='COMPLETED', response_status=?, response_body=?, updated_at=?
                   WHERE subject_ref=? AND operation=? AND idem_key=? AND request_digest=?""",
                (status, body_json, time.time(), subject_ref, operation, idem_key, digest),
            )
            conn.commit()
        finally:
            conn.close()

    def abort(self, subject_ref: str, operation: str, idem_key: str) -> None:
        """Release a claim whose handler failed, so a retry can run again."""
        conn = self._connect()
        try:
            conn.execute(
                """DELETE FROM platform_idempotency_keys
                   WHERE subject_ref=? AND operation=? AND idem_key=?
                     AND status='IN_PROGRESS'""",
                (subject_ref, operation, idem_key),
            )
            conn.commit()
        finally:
            conn.close()


_STORE = IdempotencyStore()


def get_idempotency_store() -> IdempotencyStore:
    return _STORE


def _canonical_json(value: typing.Any) -> typing.Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return jsonable_encoder(value)


def _request_digest(kwargs: dict) -> str:
    """Digest of everything that distinguishes one operation invocation.

    Path parameters and the parsed body are included; ``request`` and ``user``
    are not (the subject is bound separately, and the raw request carries
    headers we deliberately ignore). Sorted keys make the digest stable across
    equivalent invocations.
    """
    payload: dict[str, typing.Any] = {}
    for name, value in kwargs.items():
        if name in ("request", "user"):
            continue
        if name == "body":
            payload["body"] = _canonical_json(value)
        else:
            payload["param:" + name] = _canonical_json(value)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _operation(request) -> str:
    route = request.scope.get("route") if request is not None else None
    path = getattr(route, "path", None) or (request.url.path if request is not None else "")
    method = getattr(request, "method", "") if request is not None else ""
    return f"{method} {path}"


def _route_status(request, default: int = 200) -> int:
    route = request.scope.get("route") if request is not None else None
    return getattr(route, "status_code", None) or default


def _evaluated_signature(fn):
    """The endpoint's signature with annotations resolved to real objects.

    FastAPI resolves string (PEP 563) annotations against ``endpoint.__globals__``.
    A ``functools.wraps`` wrapper's globals are this module's, where the router's
    body models do not exist, so leaving the annotations as strings would raise at
    import. Evaluating them against the *original* function's globals and pinning
    ``__signature__`` keeps FastAPI's introspection identical to the undecorated
    endpoint — paths, parameters, dependencies and request model are unchanged.
    """
    sig = inspect.signature(fn)
    try:
        hints = typing.get_type_hints(fn)
    except Exception:  # pragma: no cover - defensive; real endpoints resolve
        return sig
    params = [p.replace(annotation=hints.get(p.name, p.annotation)) for p in sig.parameters.values()]
    return sig.replace(parameters=params, return_annotation=hints.get("return", sig.return_annotation))


def idempotent(fn):
    """Wrap a mutating endpoint so a supplied Idempotency-Key is honoured.

    The wrapper is transparent for keyless requests and preserves the endpoint
    signature FastAPI introspects, so it can be applied uniformly to every
    mutating route without altering the published contract.
    """
    signature = _evaluated_signature(fn)

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        request = kwargs.get("request")
        user = kwargs.get("user") or {}
        raw_key = request.headers.get("idempotency-key") if request is not None else None
        key = (raw_key or "").strip()[:200]
        if not key:
            return fn(*args, **kwargs)

        subject_ref = canonical_subject_ref(user.get("uid"))
        if not subject_ref:
            raise HTTPException(
                status_code=401,
                detail={"code": "subject_unresolved",
                        "message": "Idempotency requires a resolvable authenticated subject"},
            )

        operation = _operation(request)
        digest = _request_digest(kwargs)
        store = get_idempotency_store()
        begun = store.begin(subject_ref, operation, key, digest)

        if begun["state"] == REPLAY:
            return JSONResponse(
                content=json.loads(begun["response_body"]),
                status_code=begun["response_status"],
                headers={"X-Idempotency-Replay": "true"},
            )
        if begun["state"] == CONFLICT_DIGEST:
            raise HTTPException(
                status_code=409,
                detail={"code": "idempotency_key_conflict",
                        "message": "Idempotency-Key was already used for a different request"},
            )
        if begun["state"] == IN_PROGRESS:
            raise HTTPException(
                status_code=409,
                detail={"code": "idempotency_in_progress",
                        "message": "A request with this Idempotency-Key is still in progress"},
            )

        try:
            result = fn(*args, **kwargs)
        except Exception:
            # A failed attempt must not poison the key: release it so the caller
            # can retry the same operation after fixing the cause.
            store.abort(subject_ref, operation, key)
            raise

        if isinstance(result, Response):  # these routes return dicts; kept for safety
            store.abort(subject_ref, operation, key)
            return result

        store.complete(
            subject_ref, operation, key, digest,
            _route_status(request), json.dumps(jsonable_encoder(result)),
        )
        return result

    wrapper.__signature__ = signature
    wrapper.__idempotent__ = True
    return wrapper


__all__ = ["IdempotencyStore", "get_idempotency_store", "idempotent"]

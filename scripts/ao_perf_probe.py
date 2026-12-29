#!/usr/bin/env python3
"""AO-PERFORMANCE-01 — reproducible route-latency probe for Arkadia One.

Measures a real uvicorn server over real HTTP. Nothing here is mocked: the
server is started by the operator against a disposable database and a
disposable data directory, and this script only issues requests and records
what came back.

    # seed a disposable dataset (writes only under --data-dir and the
    # hard-coded profile store, which is backed up and restored)
    python3 scripts/ao_perf_probe.py seed --data-dir /tmp/perf-data --posts 2000

    # measure
    python3 scripts/ao_perf_probe.py measure --base-url http://127.0.0.1:8000 \
        --data-dir /tmp/perf-data --json docs/engineering/evidence/perf_before.json

Latency is reported as p50/p95 over N sequential requests after a warm-up, and
`bytes` is the decoded body length, because the interesting question is often
"how much did we make the client parse" rather than "how long did the socket
hold".
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import statistics
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROFILE_DIR = REPO / "data" / "user_profiles"
PROFILE_BACKUP = Path("/tmp/ao_perf_profiles_backup")


def mint_token(subject: str = "ao-perf-probe") -> str:
    def b64(value: dict) -> str:
        raw = json.dumps(value, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    header = b64({"alg": "none", "typ": "JWT"})
    payload = b64({
        "user_id": subject,
        "sub": subject,
        "email": f"{subject}@test.invalid",
        "name": "AO Perf Probe",
        "iat": 0,
    })
    return f"{header}.{payload}.test-identity-unsigned"


def seed(data_dir: Path, posts: int, owners: int) -> dict:
    data_dir.mkdir(parents=True, exist_ok=True)
    PROFILE_BACKUP.mkdir(parents=True, exist_ok=True)
    existed = PROFILE_DIR.exists()
    if existed:
        for item in PROFILE_DIR.iterdir():
            shutil.copy2(item, PROFILE_BACKUP / item.name)
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)

    for i in range(1, owners + 1):
        uid = f"perf-u{i}"
        (PROFILE_DIR / f"{uid}.json").write_text(json.dumps({
            "display_name": f"Perf Owner {i}",
            "username": f"perfowner{i}",
            "avatar_url": f"https://example.invalid/avatars/{i}.png",
            "bio": "disposable performance fixture",
        }), encoding="utf-8")

    now = int(time.time() * 1000)
    records = []
    for i in range(posts):
        owner = f"perf-u{(i % owners) + 1}"
        records.append({
            "id": f"perf-post-{i}",
            "author": {"id": owner, "name": "seed", "avatar": "◈", "role": "Node"},
            "owner_uid": owner,
            "content": f"Disposable performance fixture post {i} " + ("lorem ipsum " * 12),
            "timestamp": now - i * 1000,
            "reactions": {"heart": i % 7, "fire": i % 5, "star": 0, "mind": 0},
            "comments": [],
            "reposts": 0,
            "resonance": 50,
        })
    (data_dir / "transmissions.json").write_text(json.dumps(records), encoding="utf-8")
    return {"posts": posts, "owners": owners, "data_dir": str(data_dir),
            "profiles_dir": str(PROFILE_DIR), "profiles_preexisting": existed}


def unseed() -> dict:
    removed = False
    if PROFILE_DIR.exists():
        shutil.rmtree(PROFILE_DIR)
        removed = True
    restored = 0
    if PROFILE_BACKUP.exists():
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        for item in PROFILE_BACKUP.iterdir():
            shutil.copy2(item, PROFILE_DIR / item.name)
            restored += 1
        shutil.rmtree(PROFILE_BACKUP)
    return {"profiles_removed": removed, "profiles_restored": restored}


ENDPOINTS = [
    ("transmissions_p50", "/api/transmissions?limit=50"),
    ("transmissions_p10", "/api/transmissions?limit=10"),
    ("transmissions_offset_deep", "/api/transmissions?limit=50&offset=1500"),
    ("me", "/api/me"),
    ("codex_categories", "/api/codex/categories"),
    ("knowledge_graph", "/api/knowledge/graph"),
    ("canvas", "/api/canvas"),
    ("approvals", "/api/approvals"),
    ("version", "/api/version"),
    ("commune_threads", "/api/commune/threads"),
    ("lab_overview", "/api/lab/engineering/overview"),
]


def one_request(url: str, token: str, timeout: float = 60.0) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            elapsed = time.perf_counter() - started
            return {"status": resp.status, "seconds": elapsed, "bytes": len(body)}
    except urllib.error.HTTPError as exc:
        body = exc.read()
        return {"status": exc.code, "seconds": time.perf_counter() - started, "bytes": len(body)}
    except Exception as exc:  # noqa: BLE001 - recorded, not swallowed
        return {"status": 0, "seconds": time.perf_counter() - started, "bytes": 0, "error": repr(exc)}


def measure(base_url: str, repetitions: int, warmup: int, json_out: str) -> int:
    token = mint_token()
    results = []
    for name, path in ENDPOINTS:
        url = base_url.rstrip("/") + path
        for _ in range(warmup):
            one_request(url, token)
        samples = [one_request(url, token) for _ in range(repetitions)]
        ok = [s for s in samples if s["status"] == 200]
        seconds = sorted(s["seconds"] for s in ok)
        entry = {
            "name": name,
            "path": path,
            "status_codes": sorted({s["status"] for s in samples}),
            "samples": len(samples),
            "successful": len(ok),
            "p50_ms": round(statistics.median(seconds) * 1000, 2) if seconds else None,
            "p95_ms": round(seconds[min(len(seconds) - 1, int(len(seconds) * 0.95))] * 1000, 2) if seconds else None,
            "bytes": ok[0]["bytes"] if ok else None,
            "errors": [s.get("error") for s in samples if s.get("error")][:3],
        }
        results.append(entry)
        print(f"{name:28} p50={entry['p50_ms']}ms p95={entry['p95_ms']}ms "
              f"bytes={entry['bytes']} status={entry['status_codes']}")

    bundle = {
        "programme": "AO-PERFORMANCE-01",
        "base_url": base_url,
        "repetitions": repetitions,
        "warmup": warmup,
        "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "results": results,
    }
    if json_out:
        target = Path(json_out)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    p_seed = sub.add_parser("seed")
    p_seed.add_argument("--data-dir", required=True)
    p_seed.add_argument("--posts", type=int, default=2000)
    p_seed.add_argument("--owners", type=int, default=50)

    sub.add_parser("unseed")

    p_meas = sub.add_parser("measure")
    p_meas.add_argument("--base-url", default="http://127.0.0.1:8000")
    p_meas.add_argument("--repetitions", type=int, default=15)
    p_meas.add_argument("--warmup", type=int, default=2)
    p_meas.add_argument("--json", default="")

    args = parser.parse_args()
    if args.command == "seed":
        print(json.dumps(seed(Path(args.data_dir), args.posts, args.owners), indent=2))
        return 0
    if args.command == "unseed":
        print(json.dumps(unseed(), indent=2))
        return 0
    return measure(args.base_url, args.repetitions, args.warmup, args.json)


if __name__ == "__main__":
    sys.exit(main())

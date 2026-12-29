#!/usr/bin/env python3
"""Count the work ``GET /api/transmissions`` does for one page.

The route is backed by a JSON file, not SQL, so "database work" here means the
I/O it performs per request: profile-store reads (one file read each) and posts
parsed out of the feed file. Both should scale with the requested page, not with
the size of the feed.

Runs in-process against a seeded temporary data directory, so the numbers are
reproducible without a server, a database or network.

    python3 scripts/ao_perf_transmissions_work.py --posts 2000 --owners 50
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--posts", type=int, default=2000)
    ap.add_argument("--owners", type=int, default=50)
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="ao-tx-work-"))
    os.environ["SOLSPIRE_DATA_DIR"] = str(tmp)
    os.environ.pop("DATABASE_URL", None)

    import api.auth as auth
    import api.transmissions as tx

    # Seed the feed and one profile per owner.
    profiles = tmp / "user_profiles"
    profiles.mkdir(parents=True, exist_ok=True)
    for i in range(args.owners):
        (profiles / f"owner-{i}.json").write_text(
            json.dumps({"username": f"owner{i}", "display_name": f"Owner {i}"}), encoding="utf-8"
        )
    posts = []
    for i in range(args.posts):
        posts.append({
            "id": f"post-{i}",
            "owner_uid": f"owner-{i % args.owners}",
            "author": {"name": f"Owner {i % args.owners}", "avatar": "◆"},
            "content": f"post {i}",
            "timestamp": 1_700_000_000_000 + i,
            "reactions": {"heart": 0, "fire": 0, "star": 0, "mind": 0},
            "comments": [],
        })
    (tmp / "transmissions.json").write_text(json.dumps(posts), encoding="utf-8")
    tx.DATA_FILE = str(tmp / "transmissions.json")

    real_loader = auth.load_user_profile_store
    calls = {"profile_reads": 0, "posts_parsed": 0}

    def counting_loader(uid):
        calls["profile_reads"] += 1
        return real_loader(uid)

    auth.load_user_profile_store = counting_loader

    real_load = tx._load

    def counting_load():
        rows = real_load()
        calls["posts_parsed"] += len(rows)
        return rows

    tx._load = counting_load

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    app = FastAPI()
    app.include_router(tx.router)
    client = TestClient(app)

    cases = [
        ("limit=10", "/api/transmissions?limit=10"),
        ("limit=50", "/api/transmissions?limit=50"),
        ("limit=10 offset=1900", "/api/transmissions?limit=10&offset=1900"),
    ]
    results = {}
    for label, url in cases:
        calls["profile_reads"] = 0
        calls["posts_parsed"] = 0
        r = client.get(url)
        body = r.json()
        results[label] = {
            "status": r.status_code,
            "returned": len(body.get("transmissions", [])),
            "total": body.get("total"),
            "profile_reads": calls["profile_reads"],
            "posts_parsed": calls["posts_parsed"],
        }

    out = {
        "feed_posts": args.posts,
        "distinct_owners": args.owners,
        "cases": results,
        "note": "profile_reads and posts_parsed are per request; a correct page-bounded "
                "implementation reads one profile per distinct owner on the page and "
                "parses the feed file once",
    }
    print(json.dumps(out, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    tx._load = real_load
    auth.load_user_profile_store = real_loader
    return 0


if __name__ == "__main__":
    sys.exit(main())

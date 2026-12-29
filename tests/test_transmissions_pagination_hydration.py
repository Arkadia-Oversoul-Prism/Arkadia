"""P1 — the public feed must hydrate only the page it returns.

``GET /api/transmissions`` used to hydrate every post before slicing, and each
hydration reads one profile file. Serving a page of 10 from a 2 000-post feed
therefore performed 2 000 profile reads (measured: 2 000 for limit=10, limit=50
and a deep offset alike) to return 10 records.

These tests pin the corrected behaviour without mocks: the profile store is a
real directory of real files, and the observation is a counting wrapper around
the real loader.
"""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import api.auth as auth
import api.transmissions as tx

PUBLIC_AUTHOR_KEYS = {"id", "username", "handle", "name", "avatar", "avatar_url", "role"}


def _write_profiles(profiles_dir, owners):
    for index, uid in enumerate(owners):
        (profiles_dir / f"{uid}.json").write_text(
            json.dumps({
                "username": f"owner{index}",
                "display_name": f"Owner {index}",
                "avatar_url": f"https://example.invalid/{uid}.png",
                "bio": "private biography",
                "email": "private@example.invalid",
            }),
            encoding="utf-8",
        )


@pytest.fixture()
def feed(tmp_path, monkeypatch):
    """A 200-post feed over four owners, with real profile files."""
    owners = [f"owner-{i}" for i in range(4)]
    profiles_dir = tmp_path / "user_profiles"
    profiles_dir.mkdir()
    _write_profiles(profiles_dir, owners)

    posts = []
    for i in range(200):
        posts.append({
            "id": f"post-{i}",
            "owner_uid": owners[i % len(owners)],
            "author": {"name": "stale", "avatar": "◆", "role": "Node"},
            "content": f"post {i}",
            "timestamp": 1_700_000_000_000 + i,
            "reactions": {"heart": 0, "fire": 0, "star": 0, "mind": 0},
            "comments": [],
        })
    data_file = tmp_path / "transmissions.json"
    data_file.write_text(json.dumps(posts), encoding="utf-8")

    monkeypatch.setattr(tx, "DATA_FILE", str(data_file))
    monkeypatch.setattr(auth, "_profiles_dir", lambda: str(profiles_dir))

    reads: list[str] = []
    real_loader = auth.load_user_profile_store

    def counting_loader(uid):
        reads.append(uid)
        return real_loader(uid)

    monkeypatch.setattr(auth, "load_user_profile_store", counting_loader)

    app = FastAPI()
    app.include_router(tx.router)
    return TestClient(app), reads, posts


def test_a_page_reads_only_the_profiles_on_that_page(feed):
    client, reads, posts = feed
    r = client.get("/api/transmissions?limit=5")
    assert r.status_code == 200
    page = r.json()["transmissions"]
    assert len(page) == 5
    owners_on_page = {p["owner_uid"] for p in page}
    assert len(reads) == len(owners_on_page), (
        f"read {len(reads)} profiles for {len(owners_on_page)} distinct owners on the page"
    )
    assert len(reads) <= 5 < len(posts)


def test_a_repeated_owner_is_read_once_per_request(feed, monkeypatch, tmp_path):
    client, reads, _ = feed
    single = [{
        "id": "p", "owner_uid": "owner-0", "author": {"name": "x"}, "content": "c",
        "timestamp": 1, "reactions": {}, "comments": [],
    } for _ in range(40)]
    data_file = tmp_path / "single.json"
    data_file.write_text(json.dumps(single), encoding="utf-8")
    monkeypatch.setattr(tx, "DATA_FILE", str(data_file))

    r = client.get("/api/transmissions?limit=40")
    assert len(r.json()["transmissions"]) == 40
    assert len(reads) == 1, f"one owner was read {len(reads)} times"


def test_page_order_total_and_offsets_are_preserved(feed):
    client, _, posts = feed
    newest_first = sorted(posts, key=lambda p: p["timestamp"], reverse=True)

    first = client.get("/api/transmissions?limit=3").json()
    assert [t["id"] for t in first["transmissions"]] == [p["id"] for p in newest_first[:3]]
    assert first["total"] == 200

    deep = client.get("/api/transmissions?limit=3&offset=197").json()
    assert [t["id"] for t in deep["transmissions"]] == [p["id"] for p in newest_first[197:200]]

    beyond = client.get("/api/transmissions?limit=3&offset=5000").json()
    assert beyond["transmissions"] == []
    assert beyond["total"] == 200


def test_limit_is_clamped_and_never_zero(feed):
    client, _, _ = feed
    assert len(client.get("/api/transmissions?limit=0").json()["transmissions"]) == 1
    assert len(client.get("/api/transmissions?limit=500").json()["transmissions"]) == 100
    assert len(client.get("/api/transmissions?limit=-5").json()["transmissions"]) == 1
    assert len(client.get("/api/transmissions?offset=-10&limit=2").json()["transmissions"]) == 2


def test_hydration_projects_only_public_identity_fields(feed):
    client, _, _ = feed
    page = client.get("/api/transmissions?limit=4").json()["transmissions"]
    for item in page:
        author = item["author"]
        assert set(author) <= PUBLIC_AUTHOR_KEYS, f"private fields leaked: {set(author) - PUBLIC_AUTHOR_KEYS}"
        assert author["username"].startswith("owner")
        assert "private@example.invalid" not in json.dumps(item)


def test_a_post_whose_owner_has_no_profile_keeps_its_stored_author(feed, monkeypatch, tmp_path):
    client, reads, _ = feed
    orphan = [{
        "id": "orphan", "owner_uid": "owner-without-profile",
        "author": {"name": "Anonymous", "avatar": "◈", "role": "Node"},
        "content": "c", "timestamp": 1, "reactions": {}, "comments": [],
    }]
    data_file = tmp_path / "orphan.json"
    data_file.write_text(json.dumps(orphan), encoding="utf-8")
    monkeypatch.setattr(tx, "DATA_FILE", str(data_file))

    page = client.get("/api/transmissions").json()["transmissions"]
    assert page[0]["author"]["name"] == "Anonymous"
    assert reads == ["owner-without-profile"], "an absent profile must still be looked up once"


def test_the_public_feed_stays_readable_without_authentication(feed):
    """Authorization: the feed is public by contract (P1-1), and hydration must
    not widen what an anonymous reader can see."""
    client, _, _ = feed
    r = client.get("/api/transmissions?limit=2")
    assert r.status_code == 200
    assert len(r.json()["transmissions"]) == 2

"""M05 — project files stay on existing corpus; rename/copy via store."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_copy_file_in_store(tmp_path, monkeypatch):
    import solspire.project_store as ps
    # isolate sqlite if path configurable
    db = tmp_path / "t.db"
    if hasattr(ps, "_DB_PATH"):
        monkeypatch.setattr(ps, "_DB_PATH", str(db))
    elif hasattr(ps, "DB_PATH"):
        monkeypatch.setattr(ps, "DB_PATH", str(db))
    # ensure tables
    if hasattr(ps, "ensure_projects_table"):
        ps.ensure_projects_table()
    # create project row if needed
    pid = "proj-m05-test"
    try:
        from solspire import project_manager as pm
        if hasattr(pm, "ensure_projects_table"):
            pm.ensure_projects_table()
    except Exception:
        pass
    # minimal insert via create_file may need project - create_file only needs project_id string
    f = ps.create_file(pid, "note.md", "hello", "text/markdown")
    assert f["name"] == "note.md"
    c = ps.copy_file(f["id"])
    assert c["name"] == "note.md (copy)"
    assert c["id"] != f["id"]
    full = ps.get_file(c["id"])
    assert full and full["content"] == "hello"
    assert full["project_id"] == pid


def test_update_file_supports_rename(tmp_path, monkeypatch):
    import solspire.project_store as ps
    db = tmp_path / "t2.db"
    if hasattr(ps, "_DB_PATH"):
        monkeypatch.setattr(ps, "_DB_PATH", str(db))
    f = ps.create_file("p2", "a.txt", "x")
    ps.update_file("p2", f["id"], "x", name="b.txt")
    got = ps.get_file(f["id"])
    assert got and got["name"] == "b.txt"
    # `update_file` is project-scoped: the wrong project id must not rename it.
    assert ps.update_file("other", f["id"], "x", name="c.txt") == {"ok": False, "error": "File not found"}
    assert ps.get_file(f["id"])["name"] == "b.txt"


def test_frontend_files_use_project_api():
    dash = (ROOT / "archive/frontend/arkadia-prism/web/public_prism/src/pages/ProjectDashboard.tsx").read_text()
    assert "/solspire/projects/${project.id}/files" in dash
    assert "renameFile" in dash
    assert "copyFile" in dash
    assert "Share ref" in dash or "shareRef" in dash
    assert "cross-project Move remains deferred" in dash


def test_copy_route_exists():
    router = (ROOT / "solspire/console_router.py").read_text()
    assert 'files/{file_id}/copy' in router


def test_no_parallel_filesystem_introduced():
    store = (ROOT / "solspire/project_store.py").read_text()
    assert "def copy_file" in store
    # still same project_files table path
    assert "project_files" in store


def test_project_get_file_rejects_cross_project_file(monkeypatch):
    import asyncio
    from fastapi import HTTPException
    from solspire import project_store, console_router

    monkeypatch.setattr(
        project_store,
        "get_file",
        lambda file_id: {
            "id": file_id,
            "project_id": "project-b",
            "name": "private.txt",
            "content": "private",
        },
    )

    with pytest.raises(HTTPException) as caught:
        asyncio.run(
            console_router.project_get_file(
                "project-a", "file-from-b", user={"uid": "owner-a"}
            )
        )
    assert caught.value.status_code == 404


def test_project_get_file_returns_file_from_requested_project(monkeypatch):
    import asyncio
    from solspire import project_store, console_router

    expected = {
        "id": "file-a",
        "project_id": "project-a",
        "name": "notes.md",
        "content": "project-a content",
    }
    monkeypatch.setattr(project_store, "get_file", lambda file_id: expected)

    result = asyncio.run(
        console_router.project_get_file(
            "project-a", "file-a", user={"uid": "owner-a"}
        )
    )
    assert result == expected


def _upload_request():
    from starlette.requests import Request

    boundary = "arkadia-test-boundary"
    body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="notes.txt"\r\n'
        "Content-Type: text/plain\r\n\r\n"
        "hello knowledge\r\n"
        f"--{boundary}--\r\n"
    ).encode()
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.request", "body": b"", "more_body": False}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/projects/project-a/files/upload",
            "headers": [(b"content-type", f"multipart/form-data; boundary={boundary}".encode())],
        },
        receive,
    )
    return request


def test_upload_reports_completed_knowledge_ingestion(monkeypatch):
    import asyncio
    from solspire import console_router, project_store
    from kernel import doc_extract
    from knowledge import pipeline

    stored = {"id": "file-a", "project_id": "project-a", "name": "notes.txt"}
    monkeypatch.setattr(doc_extract, "extract_text", lambda name, raw: ("hello knowledge", "text/plain"))
    monkeypatch.setattr(doc_extract, "make_label", lambda name: "Notes")
    monkeypatch.setattr(project_store, "create_file", lambda *args: stored)
    monkeypatch.setattr(pipeline, "ingest", lambda **kwargs: {"id": "note-a"})

    result = asyncio.run(
        console_router.project_upload_file("project-a", _upload_request(), user={"uid": "owner-a"})
    )

    assert result["ok"] is True
    assert result["file"] == stored
    assert result["knowledge_ingestion"] == {"status": "complete", "note_id": "note-a"}
    assert "ingested into Knowledge OS" in result["message"]


def test_upload_preserves_file_and_reports_ingestion_failure(monkeypatch):
    import asyncio
    from solspire import console_router, project_store
    from kernel import doc_extract
    from knowledge import pipeline

    stored = {"id": "file-a", "project_id": "project-a", "name": "notes.txt"}
    monkeypatch.setattr(doc_extract, "extract_text", lambda name, raw: ("hello knowledge", "text/plain"))
    monkeypatch.setattr(doc_extract, "make_label", lambda name: "Notes")
    monkeypatch.setattr(project_store, "create_file", lambda *args: stored)

    def fail_ingestion(**kwargs):
        raise RuntimeError("private backend detail must not be returned")

    monkeypatch.setattr(pipeline, "ingest", fail_ingestion)

    result = asyncio.run(
        console_router.project_upload_file("project-a", _upload_request(), user={"uid": "owner-a"})
    )

    assert result["ok"] is True
    assert result["file"] == stored
    assert result["knowledge_ingestion"] == {"status": "failed", "note_id": None}
    assert "ingestion failed" in result["message"]
    assert "private backend detail" not in result["message"]



def _pdf_upload_request():
    from starlette.requests import Request

    boundary = "arkadia-pdf-boundary"
    pdf_bytes = b"%PDF-1.4\n%original-pdf-bytes\n%%EOF"
    body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="sample.pdf"\r\n'
        "Content-Type: application/pdf\r\n\r\n"
    ).encode() + pdf_bytes + f"\r\n--{boundary}--\r\n".encode()
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.request", "body": b"", "more_body": False}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/projects/project-a/files/upload",
            "headers": [(b"content-type", f"multipart/form-data; boundary={boundary}".encode())],
        },
        receive,
    )


def test_pdf_upload_preserves_original_bytes_and_ingests_extracted_text(monkeypatch):
    import asyncio
    import base64
    from solspire import console_router, project_store
    from kernel import doc_extract
    from knowledge import pipeline

    captured = {}
    monkeypatch.setattr(doc_extract, "extract_text", lambda name, raw: ("Extracted PDF text", "application/pdf"))

    def save(project_id, name, content, mime_type):
        captured.update(project_id=project_id, name=name, content=content, mime_type=mime_type)
        return {"id": "pdf-a", "project_id": project_id, "name": name, "mime_type": mime_type}

    monkeypatch.setattr(project_store, "create_file", save)
    monkeypatch.setattr(pipeline, "ingest", lambda **kwargs: {"id": "note-pdf"})
    result = asyncio.run(
        console_router.project_upload_file("project-a", _pdf_upload_request(), user={"uid": "owner-a"})
    )

    assert result["ok"] is True
    assert captured["content"].startswith("ARKADIA_PDF_BASE64:")
    assert base64.b64decode(captured["content"].split(":", 1)[1]) == b"%PDF-1.4\n%original-pdf-bytes\n%%EOF"
    assert result["file"]["size"] == len(b"%PDF-1.4\n%original-pdf-bytes\n%%EOF")
    assert result["knowledge_ingestion"] == {"status": "complete", "note_id": "note-pdf"}


def test_project_delete_file_is_project_scoped(monkeypatch):
    import asyncio
    from fastapi import HTTPException
    from solspire import console_router, project_store

    calls = []
    monkeypatch.setattr(project_store, "delete_file", lambda project_id, file_id: calls.append((project_id, file_id)) or project_id == "project-a")

    result = asyncio.run(
        console_router.project_delete_file("project-a", "file-a", user={"uid": "owner-a"})
    )
    assert result == {"ok": True}
    assert calls == [("project-a", "file-a")]

    with pytest.raises(HTTPException) as caught:
        asyncio.run(
            console_router.project_delete_file("project-b", "file-a", user={"uid": "owner-b"})
        )
    assert caught.value.status_code == 404


def test_scanned_pdf_is_preserved_when_text_extraction_returns_empty(monkeypatch):
    import asyncio
    import base64
    from solspire import console_router, project_store
    from kernel import doc_extract

    captured = {}
    raw_pdf = b"%PDF-1.4\\n/scanned-image-only\\n%%EOF"
    monkeypatch.setattr(doc_extract, "extract_text", lambda name, raw: ("", "application/pdf"))

    def save(project_id, name, content, mime_type):
        captured["content"] = content
        return {"id": "scanned-pdf", "project_id": project_id, "name": name,
                "mime_type": mime_type, "size": len(raw_pdf)}

    monkeypatch.setattr(project_store, "create_file", save)
    result = asyncio.run(
        console_router.project_upload_file("project-a", _pdf_upload_request(), user={"uid": "owner-a"})
    )
    assert result["ok"] is True
    assert base64.b64decode(captured["content"].split(":", 1)[1]) != b""
    assert result["knowledge_ingestion"] == {"status": "failed", "note_id": None}

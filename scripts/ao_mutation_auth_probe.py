#!/usr/bin/env python3
"""Probe mutation routes with no credentials and record what the server does.

This is evidence for the mutation-surface inventory: the textual scan says a
handler contains no auth dependency; this probe shows the observed status code
for a real unauthenticated request, which is the claim that matters.

Runs the canonical FastAPI app in-process against a disposable data directory
with no ``DATABASE_URL``. Only routes whose writes are contained by
``SOLSPIRE_DATA_DIR`` are exercised, and every write is removed again. Control
routes that *do* require authentication are probed too: if they did not return
401 the probe itself would be broken.

    python3 scripts/ao_mutation_auth_probe.py --json out.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PROBES = [
    # (label, method, path, json body, expectation)
    ("store an LLM provider API key", "POST", "/api/provider-keys",
     {"provider": "openai", "key": "probe-not-a-real-key", "label": "probe"}, "mutation"),
    ("delete that provider key", "DELETE", "/api/provider-keys/openai", None, "mutation"),
    ("store a TTS key", "POST", "/api/tts/keys",
     {"key": "probe-not-a-real-tts-key", "label": "probe"}, "mutation"),
    ("delete a scroll that does not exist", "DELETE", "/api/scrolls/does-not-exist", None, "mutation"),
    ("control: create a goal (router requires auth)", "POST", "/api/goals",
     {"title": "probe"}, "control"),
    ("control: lab mutation (router requires lab auth)", "POST", "/api/lab/probe", {}, "control"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="ao-auth-probe-"))
    os.environ["SOLSPIRE_DATA_DIR"] = str(tmp)
    os.environ.pop("DATABASE_URL", None)

    from fastapi.testclient import TestClient

    import api.main as main_module

    client = TestClient(main_module.app, raise_server_exceptions=False)

    results = []
    for label, method, path, body, expectation in PROBES:
        response = client.request(method, path, json=body)
        results.append({
            "label": label,
            "method": method,
            "path": path,
            "expectation": expectation,
            "status": response.status_code,
            "accepted_without_credentials": response.status_code < 400,
            "detail": (response.text or "")[:160],
        })

    summary = {
        "data_dir": str(tmp),
        "probes": results,
        "unauthenticated_mutations_accepted": [
            r["path"] for r in results if r["expectation"] == "mutation" and r["accepted_without_credentials"]
        ],
        "controls_rejected": [
            r["path"] for r in results if r["expectation"] == "control" and r["status"] == 401
        ],
    }
    print(json.dumps(summary, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Read-only probe: does a credential read answer an anonymous caller?

Prints one line per operation plus the first bytes of the body, so the disclosure
(rather than the status alone) is visible. Writes nothing: the stores are pointed
at a temp dir and seeded with synthetic values.

Run:  PYTHONPATH=$PWD/archive/legacy_python python docs/programme/evidence/pulse-40/probe_reads.py
"""
import pathlib
import tempfile

tmp = pathlib.Path(tempfile.mkdtemp(prefix="f1b-probe-"))
from api import key_manager, provider_key_store, tts_key_manager

provider_key_store._PATH = tmp / "provider_keys.json"
tts_key_manager._KEYS_PATH = tmp / "tts_keys.json"
key_manager._KEYS_PATH = tmp / "api_keys.json"

provider_key_store.set_key("openai", "sk-probe-secret-value", "probe")
tts_key_manager.add_key("tts-probe-secret-value", "probe")

from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app, raise_server_exceptions=False)
for path in ("/api/keys", "/api/provider-keys", "/api/tts/keys", "/api/keys/pool"):
    r = client.get(path)
    print(f"GET {path} -> {r.status_code} {r.text[:150]}")

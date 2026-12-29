"""Cold-start probe: first-request latency per route on a freshly started server."""
import base64
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request


def b64(v):
    return base64.urlsafe_b64encode(json.dumps(v, separators=(",", ":")).encode()).decode().rstrip("=")


TOK = (
    f"{b64({'alg': 'none', 'typ': 'JWT'})}."
    f"{b64({'user_id': 'ao-perf-probe', 'sub': 'ao-perf-probe', 'email': 'p@test.invalid', 'name': 'probe', 'iat': 0})}."
    "test-identity-unsigned"
)
ROUTES = [
    "/health",
    "/api/me",
    "/api/version",
    "/api/transmissions?limit=50",
    "/api/knowledge/graph",
    "/api/canvas",
    "/api/lab/engineering/overview",
]
ENV = dict(
    os.environ,
    DATABASE_URL="postgresql://postgres:evidence@127.0.0.1:55433/perf",
    SOLSPIRE_DATA_DIR="/tmp/perf-data",
    ARKADIA_RL_API="100000/60",
    ARKADIA_RL_KNOWLEDGE="100000/60",
)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


out = {}
for route in ROUTES:
    port = free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1",
         "--port", str(port), "--log-level", "warning"],
        env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        ready = False
        for _ in range(240):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1).read()
                ready = True
                break
            except Exception:
                if proc.poll() is not None:
                    break
                time.sleep(0.25)
        if not ready:
            out[route] = {"error": "server never became ready"}
            print(route, "NOT READY", flush=True)
            continue
        t0 = time.perf_counter()
        req = urllib.request.Request(f"http://127.0.0.1:{port}{route}",
                                     headers={"Authorization": f"Bearer {TOK}"})
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                body = resp.read()
                status = resp.status
        except urllib.error.HTTPError as exc:
            body = exc.read()
            status = exc.code
        except Exception as exc:
            out[route] = {"error": repr(exc), "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}
            print(f"{route:42} ERROR {exc!r}", flush=True)
            continue
        ms = round((time.perf_counter() - t0) * 1000, 1)
        out[route] = {"first_request_ms": ms, "status": status, "bytes": len(body)}
        print(f"{route:42} {ms:9.1f} ms  status={status} bytes={len(body)}", flush=True)
    finally:
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=20)
        except Exception:
            proc.kill()
        time.sleep(0.5)

print(json.dumps(out, indent=2))

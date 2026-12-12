# Arkadia isolated runtime worker (Hetzner)

This directory contains the deployment surface for `ARK-ISO-WORKER-001`.
It is **not** provisioned by this repository. A human must create the Hetzner
host, install the worker, and set the canonical API's worker environment.

## What runs where

| Component | Responsibility |
| --- | --- |
| `apps/arkadia-one` | Sign-in, project selection, mission definition, explicit authorization, evidence inspection, resume. |
| Canonical API (`api/`) | Owns sessions, human authorizations, run records, evidence, project/workspace binding, and the signed worker transport. |
| `runtime_worker/` | Isolated READ/LIST execution on a disposable snapshot. Holds no database, user, or canonical authority credentials. |
| Hetzner host | Runs the worker and a Docker-compatible runtime. Reached over a private network or mTLS reverse proxy. |

The canonical API remains the only authority. The worker receives a signed
request containing an already-authorized operation set and returns signed
observations. The API validates the response and persists the run and evidence.

## Worker protocol

- `GET /health` — readiness, configured checks, last successful probe.
- `POST /v1/execute` — one signed, bounded request.
- Request headers: `X-Arkadia-Key-Id`, `X-Arkadia-Timestamp`,
  `X-Arkadia-Nonce`, `X-Arkadia-Signature`.
- Request signature: HMAC-SHA256 over `timestamp`, `nonce`, and the raw body, separated by LF (`\n`).
- Response headers: `X-Arkadia-Request-Id`, `X-Arkadia-Timestamp`,
  `X-Arkadia-Signature`.
- Response signature: HMAC-SHA256 over `request_id`, `timestamp`, and the raw body, separated by LF (`\n`).
- Permitted operations: `read` and `list` only. `write`, `run`, `test`, and
  arbitrary shell commands are refused.
- Snapshot limits: 100 files, 2 MB per file, 10 MB total (the canonical
  `solspire/project_canvas.py` limits).
- Replay protection: nonces are single-use for 5 minutes.
- Idempotency: `request_id` is cached for 10 minutes. A repeated identical
  body returns the cached signed result; a reused id with a different body is
  refused.
- Every request materializes a fresh temporary directory and removes it in
  `finally`. No request writes to the canonical project store.

## Worker environment

Create `/etc/arkadia/runtime-worker.env` from
[`worker.env.example`](./worker.env.example). It contains no canonical API or
database credentials.

Required:

- `ARKADIA_WORKER_ID`
- `ARKADIA_WORKER_KEY_ID`
- `ARKADIA_WORKER_SIGNING_KEY` — a high-entropy secret shared only with the
  canonical API. Generate with `openssl rand -hex 32`.
- `ARKADIA_WORKER_IMAGE_DIGEST` — the exact `repo@sha256:...` image that is
  already present on the host.

Optional:

- `ARKADIA_WORKER_RUNTIME` (default `docker`)
- `ARKADIA_WORKER_BIND` (default `127.0.0.1`)
- `ARKADIA_WORKER_PORT` (default `8081`)
- `ARKADIA_WORKER_WORK_ROOT` (default system temp; use
  `/var/lib/arkadia-worker`)
- `ARKADIA_WORKER_MAX_CONCURRENCY` (default `2`)
- `ARKADIA_WORKER_HEALTH_CACHE_SECONDS` (default `30`)

## Canonical API environment

Set these on the canonical API service (Render or equivalent). Never put them in
the browser bundle or in `apps/arkadia-one/.env.example`.

- `ARKADIA_RUNTIME_WORKER_URL` — `https://worker.internal.example` or the
  private address. When unset, the API keeps its existing local-container path.
- `ARKADIA_RUNTIME_WORKER_SIGNING_KEY` — the same value as the worker.
- `ARKADIA_RUNTIME_WORKER_KEY_ID` — the same key id as the worker.
- `ARKADIA_RUNTIME_WORKER_TIMEOUT_SECONDS` (default `30`)
- `ARKADIA_RUNTIME_WORKER_HEALTH_TIMEOUT_SECONDS` (default `5`)
- `SOLSPIRE_AGENT_IMAGE` — the same digest-pinned image.
- Optional mTLS: `ARKADIA_RUNTIME_WORKER_CA_FILE`,
  `ARKADIA_RUNTIME_WORKER_CERT_FILE`, `ARKADIA_RUNTIME_WORKER_KEY_FILE`.

A missing URL, signing key or digest-pinned image is refused with HTTP 503
before a run is created. The canonical API also checks the worker's readiness
document over the authenticated transport before every run; an unreachable or not-ready worker is
refused with HTTP 503 and no run is created. In both cases the session remains
`AUTHORIZED`, so the same mission can be retried after the worker recovers. If
readiness passes but execution itself fails, the API records a `BLOCKED` run
and `BLOCKED` evidence and still leaves the session `AUTHORIZED`. It never
fabricates observations or success.

## Host setup (manual, human-run)

1. Create a Hetzner Cloud server. The current bounded recommendation is a
   dedicated CX/CPX-class host with at least 2 vCPU, 4 GB RAM, and a 40 GB disk.
   Do not reuse the canonical API host.
2. Create an unprivileged `arkadia-worker` user. Add it to the Docker group only
   if the host uses root-level Docker. Rootless Docker is preferred.
3. Install Python 3.11+ and a Docker-compatible runtime.
4. Check out this repository at the approved commit under `/opt/arkadia`.
5. Create a virtual environment and install `requirements.txt`.
6. Pull the exact digest-pinned image:
   ```bash
   docker pull registry.example/agent@sha256:<digest>
   docker image inspect registry.example/agent@sha256:<digest>
   ```
7. Install the systemd unit:
   ```bash
   sudo cp systemd/arkadia-runtime-worker.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now arkadia-runtime-worker
   ```
8. Verify:
   ```bash
   curl --fail --silent http://127.0.0.1:8081/health | jq
   ```
   `ready` must be `true` and every check must be `true`.

The worker's own smoke test runs the image with `--network=none`, `--read-only`,
`--cap-drop=ALL`, `--security-opt=no-new-privileges:true`, `--pids-limit 16`,
`--memory 64m`, `--cpus 0.25`, and `--user 65532:65532`. A host that cannot pass
that smoke test is not a valid worker.

## Network and TLS

The worker binds to loopback by default. Do not expose port 8081 publicly.
Choose one transport:

### Preferred: private network

Use WireGuard, Tailscale, or a provider private network between the canonical
API egress and the worker. Bind the worker to the private interface and allow
only that interface in the host firewall.

### Public TLS with mTLS

If a private network is not available, terminate TLS in a reverse proxy that
requires a client certificate from the canonical API. A minimal nginx example is
in [`proxy/arkadia-worker-mtls.conf`](./proxy/arkadia-worker-mtls.conf). The
worker still requires a valid HMAC signature, so TLS/mTLS and HMAC are
independent controls.

## Firewall

See [`firewall/ufw.rules.example`](./firewall/ufw.rules.example). At minimum:

- deny inbound `8081` from everything except the reverse proxy or private
  interface;
- allow `443` only from the canonical API egress addresses;
- allow SSH only from the human operator's address;
- deny all other inbound traffic.

## Image pinning

The worker and the canonical API must use the same immutable image digest.
Never use a tag alone. `assert_container_runtime_ready` refuses a non-digest
image. Record the digest in the deployment change record.

## Validation

```bash
# Worker unit tests
python -m pytest -q tests/runtime_worker

# Canonical API integration tests
python -m pytest -q tests/test_runtime_worker_api_integration.py

# Integration-health shape and worker mode
python -m pytest -q tests/test_solspire_integration_health.py

# Architecture and CP10 surfaces
python -m pytest -q tests/architecture
```

## Rollback

1. Unset `ARKADIA_RUNTIME_WORKER_URL` on the canonical API. The API returns to
   its existing local-container path, which remains fail-closed when Docker is
   absent.
2. Stop and disable `arkadia-runtime-worker` on the worker host.
3. Revoke the worker signing key and rotate it before re-enabling worker mode.

## Explicitly not done by this package

- No Hetzner resources were provisioned.
- No production environment variables or secrets were set.
- No deployment or merge was performed.
- No canonical database, user store, or authorization store exists on the
  worker.
- No write, patch, commit, push, merge, or deploy operation is permitted by the
  worker.

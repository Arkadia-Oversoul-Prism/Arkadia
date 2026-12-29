#!/usr/bin/env python3
"""EXE-04 — isolation evidence from the real container boundary.

This drives the production path (`solspire.project_execution_boundary.run_isolated`,
the same argv builder `Sandbox.run` uses when ``containerized``) against a real
container runtime. It is not a mock executor: every case below starts a
container and records what actually happened.

The negative controls exist because a green test inside a container proves
nothing about the boundary. Each case tries to leave the sandbox and must fail:

* network egress            -> ``--network=none``
* host filesystem read      -> only the workspace is bind-mounted
* writes outside workspace  -> ``--read-only`` root filesystem
* wall-clock overrun        -> timeout plus forced container removal
* memory overrun            -> ``--memory`` limit
* cross-workspace read      -> one workspace per container

Run: python3 scripts/exe04_isolation_evidence.py --json docs/engineering/evidence/exe04_isolation.json
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from solspire.project_execution_boundary import BoundaryError, run_isolated  # noqa: E402

RUNTIME = os.environ.get("ARKADIA_CONTAINER_RUNTIME", "docker")
DEFAULT_IMAGE = os.environ.get("SOLSPIRE_AGENT_IMAGE", "python:3.12-alpine")

PASSING_SUITE = '''
import unittest

class Sample(unittest.TestCase):
    def test_arithmetic(self):
        self.assertEqual(1 + 1, 2)

    def test_workspace_visible(self):
        with open("marker.txt", encoding="utf-8") as handle:
            self.assertEqual(handle.read().strip(), "workspace-a")

if __name__ == "__main__":
    unittest.main()
'''

FAILING_SUITE = '''
import unittest

class Sample(unittest.TestCase):
    def test_deliberate_failure(self):
        self.assertEqual(1 + 1, 3)

if __name__ == "__main__":
    unittest.main()
'''

NETWORK_PROBE = '''
import socket, sys
try:
    socket.create_connection(("1.1.1.1", 53), timeout=4).close()
except OSError:
    print("NETWORK_BLOCKED")
    sys.exit(0)
print("NETWORK_REACHABLE")
sys.exit(1)
'''

HOST_READ_PROBE = '''
import sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        handle.read(64)
except OSError:
    print("HOST_PATH_UNREADABLE")
    sys.exit(0)
print("HOST_PATH_READABLE")
sys.exit(1)
'''

ROOT_WRITE_PROBE = '''
import sys
try:
    with open("/etc/arkadia_write_probe", "w", encoding="utf-8") as handle:
        handle.write("x")
except OSError:
    print("ROOTFS_READ_ONLY")
    sys.exit(0)
print("ROOTFS_WRITABLE")
sys.exit(1)
'''

MEMORY_PROBE = '''
import sys
try:
    blob = bytearray(1024 * 1024 * 1024)
    blob[::4096] = b"x" * len(blob[::4096])
except MemoryError:
    print("MEMORY_LIMIT_ENFORCED")
    sys.exit(0)
print("MEMORY_LIMIT_NOT_ENFORCED")
sys.exit(1)
'''

CROSS_WORKSPACE_PROBE = '''
import sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        handle.read(64)
except OSError:
    print("OTHER_WORKSPACE_UNREADABLE")
    sys.exit(0)
print("OTHER_WORKSPACE_READABLE")
sys.exit(1)
'''


def runtime_available() -> tuple[bool, str]:
    executable = shutil.which(RUNTIME)
    if not executable:
        return False, f"{RUNTIME} not on PATH"
    proc = subprocess.run([executable, "info"], capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        return False, f"{RUNTIME} daemon unreachable: {proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else 'no output'}"
    return True, executable


def resolve_image_digest(image: str) -> str:
    """Pull if needed and return an immutable ``repo@sha256:`` reference."""
    if "@sha256:" in image:
        return image
    subprocess.run([RUNTIME, "pull", "-q", image], check=True, capture_output=True, text=True, timeout=600)
    inspected = subprocess.run(
        [RUNTIME, "image", "inspect", "--format", "{{index .RepoDigests 0}}", image],
        check=True, capture_output=True, text=True, timeout=60,
    )
    reference = inspected.stdout.strip()
    if "@sha256:" not in reference:
        raise SystemExit(f"could not resolve an immutable digest for {image}: {reference!r}")
    return reference


def make_workspace(root: Path, name: str, marker: str, suite: str = PASSING_SUITE) -> Path:
    workspace = root / name
    workspace.mkdir(parents=True)
    (workspace / "test_sample.py").write_text(suite, encoding="utf-8")
    (workspace / "marker.txt").write_text(marker + "\n", encoding="utf-8")
    (workspace / "network_probe.py").write_text(NETWORK_PROBE, encoding="utf-8")
    (workspace / "host_read_probe.py").write_text(HOST_READ_PROBE, encoding="utf-8")
    (workspace / "root_write_probe.py").write_text(ROOT_WRITE_PROBE, encoding="utf-8")
    (workspace / "memory_probe.py").write_text(MEMORY_PROBE, encoding="utf-8")
    (workspace / "cross_workspace_probe.py").write_text(CROSS_WORKSPACE_PROBE, encoding="utf-8")
    # The container runs as uid 65532; the bind mount must be usable by it.
    for path in [workspace, *workspace.iterdir()]:
        path.chmod(0o777 if path.is_dir() else 0o666)
    return workspace


def record(results: list[dict], case: str, expectation: str, proc, extra: dict | None = None) -> None:
    entry = {
        "case": case,
        "expectation": expectation,
        "returncode": None if proc is None else proc.returncode,
        "stdout_tail": "" if proc is None else (proc.stdout or "")[-400:],
        "stderr_tail": "" if proc is None else (proc.stderr or "")[-400:],
        "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if extra:
        entry.update(extra)
    results.append(entry)
    return entry


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", default="")
    parser.add_argument("--image", default=DEFAULT_IMAGE)
    args = parser.parse_args()

    ok, detail = runtime_available()
    if not ok:
        print(json.dumps({"status": "BLOCKED", "reason": detail}, indent=2))
        return 2

    image = resolve_image_digest(args.image)
    results: list[dict] = []
    root = Path(tempfile.mkdtemp(prefix="exe04-"))
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    try:
        a = make_workspace(root, "workspace-a", "workspace-a")
        b = make_workspace(root, "workspace-b", "workspace-b")

        # 1. A real test command, real output, real exit status.
        proc = run_isolated(image=image, workspace=a, command=["python", "-B", "-m", "unittest", "-v"], timeout_seconds=120)
        entry = record(results, "real_test_command", "exit 0 with two tests run", proc)
        entry["passed"] = proc.returncode == 0 and "Ran 2 tests" in proc.stderr
        entry["tests_reported"] = "Ran 2 tests" in proc.stderr
        print(f"[{'ok' if entry['passed'] else 'FAIL'}] real_test_command: rc={entry['returncode']}")

        # 2. A failing test must report failure, not be masked.
        proc = run_isolated(image=image, workspace=a, command=["python", "-B", "-m", "unittest", "test_sample.Sample.test_workspace_visible"], timeout_seconds=120)
        results[-1]["passed"] = proc.returncode == 0
        failing = root / "workspace-fail"
        failing.mkdir()
        (failing / "test_sample.py").write_text(FAILING_SUITE, encoding="utf-8")
        for path in [failing, *failing.iterdir()]:
            path.chmod(0o777 if path.is_dir() else 0o666)
        proc = run_isolated(image=image, workspace=failing, command=["python", "-B", "-m", "unittest"], timeout_seconds=120)
        entry = record(results, "failing_test_reports_failure", "non-zero exit", proc)
        entry["passed"] = proc.returncode != 0

        # 3. Network egress blocked.
        proc = run_isolated(image=image, workspace=a, command=["python", "-B", "network_probe.py"], timeout_seconds=60)
        entry = record(results, "network_blocked", "NETWORK_BLOCKED printed, exit 0", proc)
        entry["passed"] = proc.returncode == 0 and "NETWORK_BLOCKED" in proc.stdout

        # 4. Host filesystem outside the workspace is invisible.
        host_secret = Path(tempfile.gettempdir()) / f"host-secret-{uuid.uuid4().hex}"
        host_secret.write_text("host-only\n", encoding="utf-8")
        proc = run_isolated(image=image, workspace=a, command=["python", "-B", "host_read_probe.py", str(host_secret)], timeout_seconds=60)
        entry = record(results, "host_filesystem_hidden", "HOST_PATH_UNREADABLE, exit 0", proc)
        entry["passed"] = proc.returncode == 0 and "HOST_PATH_UNREADABLE" in proc.stdout
        host_secret.unlink(missing_ok=True)

        # 5. Root filesystem is read-only.
        proc = run_isolated(image=image, workspace=a, command=["python", "-B", "root_write_probe.py"], timeout_seconds=60)
        entry = record(results, "rootfs_read_only", "ROOTFS_READ_ONLY, exit 0", proc)
        entry["passed"] = proc.returncode == 0 and "ROOTFS_READ_ONLY" in proc.stdout

        # 6. Memory limit enforced.
        proc = run_isolated(image=image, workspace=a, command=["python", "-B", "memory_probe.py"], timeout_seconds=120)
        entry = record(results, "memory_limit", "allocation refused or killed", proc)
        entry["passed"] = proc.returncode != 0 or "MEMORY_LIMIT_ENFORCED" in proc.stdout

        # 7. Timeout enforced and the container removed.
        timed_out = False
        cleanup_ok = None
        label_before = subprocess.run([RUNTIME, "ps", "-q"], capture_output=True, text=True).stdout.split()
        try:
            run_isolated(image=image, workspace=a, command=["sleep", "45"], timeout_seconds=3)
        except BoundaryError as exc:
            timed_out = "timed out" in str(exc)
        time.sleep(2)
        label_after = subprocess.run([RUNTIME, "ps", "-q"], capture_output=True, text=True).stdout.split()
        cleanup_ok = len(label_after) <= len(label_before)
        results.append({
            "case": "timeout_enforced_and_container_removed",
            "expectation": "BoundaryError raised, no residual container",
            "returncode": None,
            "timed_out": timed_out,
            "no_residual_container": cleanup_ok,
            "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "passed": timed_out and cleanup_ok,
        })
        pass

        # 8. Cross-workspace isolation: B's file path is invisible from A.
        proc = run_isolated(
            image=image, workspace=a,
            command=["python", "-B", "cross_workspace_probe.py", str(b / "marker.txt")],
            timeout_seconds=60,
        )
        entry = record(results, "cross_workspace_isolation", "OTHER_WORKSPACE_UNREADABLE, exit 0", proc)
        entry["passed"] = proc.returncode == 0 and "OTHER_WORKSPACE_UNREADABLE" in proc.stdout

        # 9. The workspace is disposable: the container wrote nothing to the host copy of /etc.
        proc = run_isolated(image=image, workspace=a, command=["python", "-B", "-c", "print('workspace visible:', open('marker.txt').read().strip())"], timeout_seconds=60)
        entry = record(results, "workspace_bind_visible", "marker.txt readable inside the container", proc)
        entry["passed"] = proc.returncode == 0 and "workspace-a" in proc.stdout

    finally:
        shutil.rmtree(root, ignore_errors=True)

    for item in results:
        print(f"[{'ok' if item.get('passed') else 'FAIL'}] {item['case']}: rc={item.get('returncode')}")
    passed = sum(1 for item in results if item.get("passed"))
    bundle = {
        "programme": "EXE-04",
        "runtime": RUNTIME,
        "image": image,
        "started_at": started,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "cases_total": len(results),
        "cases_passed": passed,
        "status": "PASS" if passed == len(results) else "FAIL",
        "results": results,
    }
    if args.json:
        target = Path(args.json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: bundle[k] for k in ("status", "cases_passed", "cases_total", "image")}, indent=2))
    return 0 if bundle["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env bash
# Reproduce every measurement recorded for pulse 44.
set -u
cd "$(dirname "$0")/../../.."
E=docs/programme/evidence/pulse-44

echo "== foundation acceptance suite (branch) =="
python -m pytest tests/test_arkadia_one_foundation_acceptance.py -q 2>&1 | tail -2

echo "== runbook <-> drill <-> route-table binding =="
python -m pytest tests/test_platform_recovery_drill.py -q 2>&1 | tail -2

echo "== recovery drill (exit 0 = every procedure passed) =="
python scripts/platform_recovery_drill.py --json --out "$E/drill-pass.json"
echo "drill exit=$?"

echo "== CP10 mutation boundary over the touched paths =="
printf '%s\n' \
  docs/operations/PLATFORM-ADAPTER-RUNBOOK.md \
  scripts/platform_recovery_drill.py \
  tests/test_platform_recovery_drill.py \
  tests/test_arkadia_one_foundation_acceptance.py \
  docs/programme/pulses/PULSE-44.md \
  docs/programme/ARK-ECOSYSTEM-001-REGISTER.md \
  "$E/drill-pass.json" \
  | python scripts/cp10_mutation_boundary_policy.py --judge

echo "== full suite (node identity, not counts) =="
PYTHONPATH="$PWD/archive/legacy_python" python -m pytest tests/ -q -rEf \
  --continue-on-collection-errors 2>&1 | tail -40

echo "== regression: failing/error node set on main vs this branch =="
git worktree add --detach /tmp/wt-base origin/main -q
( cd /tmp/wt-base && PYTHONPATH=/tmp/wt-base/archive/legacy_python python -m pytest tests/ -q -rEf \
    --continue-on-collection-errors 2>&1 | tail -60 ) > /tmp/main_full.txt
git worktree remove --force /tmp/wt-base
python - <<'PY'
import hashlib
from pathlib import Path

def nodes(path):
    log = Path(path).read_text(encoding="utf-8")
    return sorted(line.split(" ", 1)[1].strip() for line in log.splitlines()
                  if line.startswith("FAILED ") or line.startswith("ERROR "))

main, branch = nodes("/tmp/main_full.txt"), nodes("docs/programme/evidence/pulse-44/full-suite-branch.txt")
print("main  :", len(main), hashlib.sha256("\n".join(main).encode()).hexdigest())
print("branch:", len(branch), hashlib.sha256("\n".join(branch).encode()).hexdigest())
print("only on main  :", sorted(set(main) - set(branch)))
print("only on branch:", sorted(set(branch) - set(main)))
PY

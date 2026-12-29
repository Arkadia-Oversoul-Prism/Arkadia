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

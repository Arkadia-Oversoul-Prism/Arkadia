#!/usr/bin/env bash
# Pulse 35 evidence capture: proves the repair is load-bearing.
# Runs the live negative control on the real workflow file, then restores it
# byte-identically and records both hashes.
set -u
cd "$(dirname "$0")/../../../.." || exit 1
E=docs/programme/evidence/pulse-35
WF=.github/workflows/solspire-route-composition.yml

git diff -- "$WF" > "$E/workflow-diff.txt"

cp "$WF" /tmp/wf.fixed
SHA_A=$(sha256sum "$WF" | cut -d' ' -f1)

python - "$WF" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
t = p.read_text()
p.write_text(t.replace('      - "tests/test_platform_workspace_payload_contract.py"\n', ''))
PY

{
  echo "### NC-1 — the two added paths entries removed from the real workflow"
  echo "### command: python -m pytest tests/test_gate_filter_selection.py -q -rEf"
  PYTHONPATH=.:$PWD/archive/legacy_python python -m pytest tests/test_gate_filter_selection.py \
    -q -rEf -p no:cacheprovider 2>&1 | tail -6
} > "$E/negative-control.txt"

cp /tmp/wf.fixed "$WF"
SHA_B=$(sha256sum "$WF" | cut -d' ' -f1)

{
  echo "### NC-1 restore — the file was restored from the pre-edit copy"
  echo "sha before control: $SHA_A"
  echo "sha after  restore: $SHA_B"
  if [ "$SHA_A" = "$SHA_B" ]; then echo "byte_identical=YES"; else echo "byte_identical=NO"; fi
  echo
  echo "### control suite after restore"
  PYTHONPATH=.:$PWD/archive/legacy_python python -m pytest tests/test_gate_filter_selection.py \
    -q -rEf -p no:cacheprovider 2>&1 | tail -3
} > "$E/negative-control-restore.txt"

{
  echo "### PC-1 — positive control: does the repaired filter select what the gate executes?"
  PYTHONPATH=.:$PWD/archive/legacy_python python - <<'PY'
import importlib.util
spec = importlib.util.spec_from_file_location("gfs", "tests/test_gate_filter_selection.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
wf = m._load(m.WORKFLOWS / "solspire-route-composition.yml")
trig = m._trigger_block(wf)
tracked = m._tracked_test_paths()
executed = m._executed_named_tests(wf, tracked)
print("executed test files:", sorted(executed))
for ev in ("pull_request", "push"):
    paths = m._path_filter(trig, ev)
    print(ev,
          "selects tests/test_platform_workspace_payload_contract.py:",
          m._selects_path(paths, "tests/test_platform_workspace_payload_contract.py"),
          "| omissions:",
          sorted(g for g in executed if not m._selects_path(paths, g)))
PY
} > "$E/positive-control.txt"

cat "$E/negative-control.txt" "$E/negative-control-restore.txt" "$E/positive-control.txt"

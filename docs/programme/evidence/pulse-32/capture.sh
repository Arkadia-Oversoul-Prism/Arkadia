#!/usr/bin/env bash
# Capture pulse-32 evidence. Read-only apart from writing the evidence directory
# and temporarily planting/restoring one defect per negative control.
set -u
cd "$(dirname "$0")/../../../.."
EV=docs/programme/evidence/pulse-32
mkdir -p "$EV"

{
  echo "# Oracle verdicts after regenerating the Media manifest (pulse 32)"
  echo
  echo "Measured $(date -u +%Y-%m-%dT%H:%M:%SZ)."
  echo
  echo '$ python scripts/arkadia_adapter_conformance.py'
  python scripts/arkadia_adapter_conformance.py 2>&1 | grep -v '^\[AUTH\]'
  echo
  echo "Before this pulse the same command reported BOTH manifests NON-CONFORMANT on"
  echo "ERROR_ENVELOPE_PATH_UNRESOLVED, because both fixtures recorded [\"detail\",\"code\"]."
  echo "Media now declares the CONTRACT-02 section 6 envelope, derived from its source."
} > "$EV/oracle-verdicts.txt"

{
  echo "# Negative controls - the derivation oracle was proved able to fail"
  echo
  echo "Measured $(date -u +%Y-%m-%dT%H:%M:%SZ). Each defect was planted in the real"
  echo "artifact, the affected suite run, and the artifact restored byte-identically."
} > "$EV/negative-controls.txt"

# NC-1: the committed Media manifest reverted to the pre-envelope path.
cp tests/fixtures/adapter_conformance/church-media-os.json /tmp/media.bak
python - <<'PY'
import json
from pathlib import Path
p = Path("tests/fixtures/adapter_conformance/church-media-os.json")
d = json.loads(p.read_text())
d["error_envelope_path"] = ["detail", "code"]
p.write_text(json.dumps(d, indent=2) + "\n")
PY
{
  echo
  echo "## NC-1 - the committed Media manifest reverted to [\"detail\",\"code\"]"
  echo '$ python -m pytest -q tests/test_platform_adapter_conformance.py'
} >> "$EV/negative-controls.txt"
python -m pytest -q tests/test_platform_adapter_conformance.py 2>&1 | tail -4 >> "$EV/negative-controls.txt"
cp /tmp/media.bak tests/fixtures/adapter_conformance/church-media-os.json
{
  echo "restored byte-identically: $(cmp -s /tmp/media.bak tests/fixtures/adapter_conformance/church-media-os.json && echo yes || echo no)"
  echo "restored suite: $(python -m pytest -q tests/test_platform_adapter_conformance.py 2>&1 | tail -1)"
} >> "$EV/negative-controls.txt"

# NC-2: the tool guesses a value instead of reporting a gap.
cp scripts/derive_adapter_manifest.py /tmp/tool.bak
python - <<'PY'
from pathlib import Path
p = Path("scripts/derive_adapter_manifest.py")
s = p.read_text()
s = s.replace(
    '''            gaps.append(
                {
                    "code": code,''',
    '''            constants[name] = ["detail", "code"]
            return constants[name]
            gaps.append(
                {
                    "code": code,''',
)
p.write_text(s)
PY
{
  echo
  echo "## NC-2 - the derivation tool invents a value for an undeclared fact"
  echo '$ python -m pytest -q tests/test_derive_adapter_manifest.py'
} >> "$EV/negative-controls.txt"
python -m pytest -q tests/test_derive_adapter_manifest.py 2>&1 | tail -5 >> "$EV/negative-controls.txt"
cp /tmp/tool.bak scripts/derive_adapter_manifest.py
{
  echo "restored byte-identically: $(cmp -s /tmp/tool.bak scripts/derive_adapter_manifest.py && echo yes || echo no)"
  echo "restored suite: $(python -m pytest -q tests/test_derive_adapter_manifest.py 2>&1 | tail -1)"
} >> "$EV/negative-controls.txt"

# NC-3: the gate stops selecting and executing its derivation inputs.
cp .github/workflows/platform-adapter-conformance.yml /tmp/wf.bak
python - <<'PY'
from pathlib import Path
p = Path(".github/workflows/platform-adapter-conformance.yml")
s = p.read_text()
s = s.replace('      - "scripts/derive_adapter_manifest.py"\n', "")
s = s.replace('      - "tests/test_derive_adapter_manifest.py"\n', "")
s = s.replace(
    "      - name: Execute the manifest derivation suite\n"
    "        run: python -m pytest -q tests/test_derive_adapter_manifest.py\n",
    "",
)
p.write_text(s)
PY
{
  echo
  echo "## NC-3 - the gate stops selecting and executing its derivation inputs"
  echo '$ python -m pytest -q tests/test_platform_adapter_conformance_ci_wiring.py'
} >> "$EV/negative-controls.txt"
python -m pytest -q tests/test_platform_adapter_conformance_ci_wiring.py 2>&1 | tail -6 >> "$EV/negative-controls.txt"
cp /tmp/wf.bak .github/workflows/platform-adapter-conformance.yml
{
  echo "restored byte-identically: $(cmp -s /tmp/wf.bak .github/workflows/platform-adapter-conformance.yml && echo yes || echo no)"
  echo "restored suite: $(python -m pytest -q tests/test_platform_adapter_conformance_ci_wiring.py 2>&1 | tail -1)"
} >> "$EV/negative-controls.txt"

{
  echo "# Test runs (pulse 32)"
  echo
  echo "Measured $(date -u +%Y-%m-%dT%H:%M:%SZ)."
  echo
  echo "## The three suites this pulse touches"
  echo '$ python -m pytest -q tests/test_derive_adapter_manifest.py tests/test_platform_adapter_conformance.py tests/test_platform_adapter_conformance_ci_wiring.py'
  python -m pytest -q tests/test_derive_adapter_manifest.py \
    tests/test_platform_adapter_conformance.py \
    tests/test_platform_adapter_conformance_ci_wiring.py 2>&1 | tail -1
  echo
  echo "## Collected nodes, attributed per file (--collect-only, same environment)"
  for f in tests/test_platform_adapter_conformance.py tests/test_platform_adapter_conformance_ci_wiring.py tests/test_derive_adapter_manifest.py; do
    echo "branch $f: $(python -m pytest --collect-only -q "$f" 2>/dev/null | tail -1)"
  done
  echo
  echo "## Full suite, branch vs main (identical command, same environment)"
  echo "branch: $(tail -1 /tmp/branch.log)"
  echo "main:   $(tail -1 /tmp/main.log)"
  echo
  echo '$ python scripts/baseline_fingerprint.py /tmp/branch.log --json'
  python scripts/baseline_fingerprint.py /tmp/branch.log --json
  echo '$ python scripts/baseline_fingerprint.py /tmp/main.log --json'
  python scripts/baseline_fingerprint.py /tmp/main.log --json
  echo
  echo '$ diff of the sorted FAILED/ERROR node sets'
  python - <<'PY'
import re
from pathlib import Path
rx = re.compile(r"^(FAILED|ERROR)\s+(\S+)", re.M)
def nodes(p):
    return sorted({m.group(2) for m in rx.finditer(Path(p).read_text())})
a, b = nodes("/tmp/main.log"), nodes("/tmp/branch.log")
print("main nodes:", len(a), "branch nodes:", len(b))
print("only in main:  ", sorted(set(a) - set(b)))
print("only in branch:", sorted(set(b) - set(a)))
PY
} > "$EV/test-runs.txt"

echo "wrote $EV/{oracle-verdicts,negative-controls,test-runs}.txt"

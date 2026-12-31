#!/usr/bin/env bash
# Re-run the three negative controls of pulse 49 and record their transcripts.
# Each control mutates the real file, runs the judge, then restores the file
# byte-identically and proves the restore.
set -u
E=docs/programme/evidence/pulse-49
mkdir -p "$E"

cp .github/workflows/solspire-route-composition.yml /tmp/c1.bak
cp solspire/platform_organisation_entity.py /tmp/c2.bak
cp solspire/organisation_workspace_manager.py /tmp/c3.bak

{
  echo "# Control C1 — the organisation step is deleted from the real gate"
  echo "# mutation: remove 'run: python -m pytest tests/test_platform_organisation_entity.py -q'"
  echo "#           from .github/workflows/solspire-route-composition.yml"
  python - <<'PY'
from pathlib import Path
p = Path(".github/workflows/solspire-route-composition.yml")
p.write_text(p.read_text().replace(
    "        run: python -m pytest tests/test_platform_organisation_entity.py -q\n", ""))
PY
  python -m pytest tests/test_platform_entity_envelope_ci_wiring.py -q -rEf 2>&1 | tail -5
  cp /tmp/c1.bak .github/workflows/solspire-route-composition.yml
  echo "--- restored. diff vs the pulse's own change (19 insertions expected):"
  git diff --stat .github/workflows/solspire-route-composition.yml
  echo "--- restored run:"
  python -m pytest tests/test_platform_entity_envelope_ci_wiring.py -q 2>&1 | tail -2
} > "$E/control-01-gate-step-deleted.txt" 2>&1

{
  echo "# Control C2 — the envelope revision is invented instead of read"
  echo "# mutation: 'revision=payload.get(\"version\")' -> 'revision=1' in"
  echo "#           solspire/platform_organisation_entity.py"
  sed -i 's/        revision=payload.get("version"),/        revision=1,/' \
    solspire/platform_organisation_entity.py
  grep -n "revision=1," solspire/platform_organisation_entity.py
  python -m pytest tests/test_platform_organisation_entity.py -q -rEf 2>&1 | tail -5
  cp /tmp/c2.bak solspire/platform_organisation_entity.py
  echo "--- restored. diff vs the pulse's own file:"
  git diff --stat solspire/platform_organisation_entity.py
  echo "--- restored run:"
  python -m pytest tests/test_platform_organisation_entity.py -q 2>&1 | tail -2
} > "$E/control-02-revision-invented.txt" 2>&1

{
  echo "# Control C3 — tenant scoping is dropped from the organisation read"
  echo "# mutation: remove 'm.subject_ref=?' from OrganisationWorkspaceManager.get_for_subject"
  echo "#           (and the matching bind parameter) in"
  echo "#           solspire/organisation_workspace_manager.py"
  python - <<'PY'
from pathlib import Path
p = Path("solspire/organisation_workspace_manager.py")
t = p.read_text()
old = """                   WHERE w.id=? AND m.subject_ref=? AND m.status='ACTIVE' AND w.lifecycle='ACTIVE'\"\"\",
                (workspace_id, canonical_subject_ref(subject)),"""
new = """                   WHERE w.id=? AND m.status='ACTIVE' AND w.lifecycle='ACTIVE'\"\"\",
                (workspace_id,),"""
assert old in t, "anchor not found"
p.write_text(t.replace(old, new))
print("subject filter removed")
PY
  python -m pytest tests/test_platform_organisation_entity.py -q -rEf 2>&1 | tail -5
  cp /tmp/c3.bak solspire/organisation_workspace_manager.py
  echo "--- restored. diff on a file this pulse never intends to change (must be empty):"
  git diff --stat solspire/organisation_workspace_manager.py
  echo "--- restored run:"
  python -m pytest tests/test_platform_organisation_entity.py -q 2>&1 | tail -2
} > "$E/control-03-tenant-scoping-dropped.txt" 2>&1

echo "controls recorded:"
tail -n 2 "$E"/control-0*.txt

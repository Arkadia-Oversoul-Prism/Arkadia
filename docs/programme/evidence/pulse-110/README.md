# Pulse 110 evidence

| File | What it records |
| --- | --- |
| `main-does-not-import.txt` | `main` `c49f6e6d`: `import api.main` and `py_compile` both raise `SyntaxError` at `platform_workspace_router.py:1554` |
| `circular-dependency.txt` | #928's `adapter-conformance` needs #931's `integration-proof` job; #931's proof job needs #928's router fix |
| `composed-gates.txt` | `206 passed` across ten gate files on the composed tree |
| `node-set-delta.txt` | stack 28 nodes → composed 24; the four repaired nodes named, zero added |

Every number here was produced in this sandbox against the revisions named. Nothing is carried from an
earlier pulse's checkpoint.

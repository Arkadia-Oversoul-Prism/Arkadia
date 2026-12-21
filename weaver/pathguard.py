"""Filesystem containment for governed writes.

Every path that reaches the applier is a claim by a producer, and the producer is
often a model. String-prefix matching is not containment — ``src/../../x`` starts
with ``src/`` — so containment here is decided by resolving the real path, and
symlinks are resolved too.

Three properties, each enforced where it is decided:

* :func:`normalize` refuses a path that is absolute, traversing, or not a
  repository-relative POSIX path, so an escaping path cannot even be *bound*.
* :func:`resolve_within` resolves a path against the real checkout root and
  refuses anything that lands outside it, so an escape cannot be *written*.
* :func:`is_within` is the read-side predicate, so verification cannot follow a
  path out of the checkout either.
"""

from __future__ import annotations

import os


class PathEscape(ValueError):
    """A path that cannot be contained within a checkout."""


def normalize(path: object) -> str:
    """Return *path* as a clean repository-relative POSIX path, or refuse it."""
    raw = str(path or "").strip()
    if not raw:
        raise PathEscape("an empty path names nothing")
    if "\x00" in raw:
        raise PathEscape("a path may not contain NUL")
    if "\\" in raw:
        raise PathEscape(f"{raw!r} uses backslashes; repository paths are POSIX")
    if raw.startswith("/") or os.path.isabs(raw):
        raise PathEscape(f"{raw!r} is absolute; a governed write is repository-relative")
    if len(raw) > 1 and raw[1] == ":":
        raise PathEscape(f"{raw!r} carries a drive letter; a governed write is repository-relative")

    parts: list[str] = []
    for part in raw.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise PathEscape(f"{raw!r} traverses upward; containment is not negotiable")
        parts.append(part)
    if not parts:
        raise PathEscape(f"{raw!r} names no file")
    return "/".join(parts)


def resolve_within(root: str, path: object) -> str:
    """Resolve *path* inside *root*, or raise :class:`PathEscape`.

    ``realpath`` is what makes this a containment check rather than a string
    comparison: it resolves ``..`` and every symlink in the path, so a symlink
    inside the checkout that points outside it is refused like any other escape.
    """
    rel = normalize(path)
    real_root = os.path.realpath(root)
    target = os.path.realpath(os.path.join(real_root, rel))
    if target != real_root and not target.startswith(real_root + os.sep):
        raise PathEscape(f"{str(path)!r} resolves outside the checkout ({target})")
    return target


def is_within(root: str, path: object) -> bool:
    """True when *path* is contained in *root*; never raises."""
    try:
        resolve_within(root, path)
    except PathEscape:
        return False
    return True

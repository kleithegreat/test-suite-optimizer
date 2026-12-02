"""Changed functions between two git revisions.

``git diff --unified=0`` lists, per hunk, the removed line range of the old
file and the added range of the new file.  Removed lines are mapped to
functions of the *old* file, added lines to functions of the *new* file (so
edits, insertions, deletions, renamed-inside-file and deleted functions are
all reported).  Pure deletions inside a function in the new file are also
attributed to the function surrounding the deletion point.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .line_index import MODULE, LineIndex, format_function_id

_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _run_git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


def _read_file_revision(root: Path, rev: str | None, path: str) -> str | None:

    if rev is None:
        p = root / path

        return p.read_text() if p.exists() else None
    try:

        return _run_git(root, "show", f"{rev}:./{path}")
    except subprocess.CalledProcessError:

        return None


def parse_diff_hunks(diff: str) -> dict[tuple[str | None, str | None], list[tuple[int, int, int, int]]]:
    """Return {(old_path, new_path): [(old_start, old_len, new_start, new_len), ...]}."""
    out: dict = {}
    old = new = None
    key = None

    for line in diff.splitlines():

        if line.startswith("diff --git"):
            old = new = key = None
        elif line.startswith("--- "):
            old = None if line[4:] == "/dev/null" else line[4:].removeprefix("a/")
        elif line.startswith("+++ "):
            new = None if line[4:] == "/dev/null" else line[4:].removeprefix("b/")
            key = (old, new)
            out.setdefault(key, [])
        else:
            m = _HUNK.match(line)

            if m and key is not None:
                a, b, c, d = m.groups()
                out[key].append((int(a), 1 if b is None else int(b), int(c), 1 if d is None else int(d)))

    return out


def find_changed_functions(
    root: str | Path, base: str = "HEAD", head: str | None = None, *, include_module: bool = False
) -> list[str]:
    """Function ids changed from ``base`` to ``head`` (``None`` = working tree).

    Paths are relative to ``root`` (git's ``--relative``), matching the ids
    produced by the coverage collector when run with the same root.
    """
    root = Path(root).resolve()
    revs = [base] if head is None else [base, head]
    diff = _run_git(root, "diff", "--unified=0", "--no-color", "--no-ext-diff", "--relative", *revs, "--", "*.py")
    changed: set[str] = set()

    for (old_path, new_path), hunks in parse_diff_hunks(diff).items():
        old_src = _read_file_revision(root, base, old_path) if old_path else None
        new_src = _read_file_revision(root, head, new_path) if new_path else None
        old_idx = _try_index_source(old_src)
        new_idx = _try_index_source(new_src)

        for a, b, c, d in hunks:

            if old_idx is not None and b > 0:

                for ln in range(a, a + b):
                    changed.add(format_function_id(old_path, old_idx.function_for_changed_line(ln)))

            if new_idx is not None:

                if d > 0:

                    for ln in range(c, c + d):
                        changed.add(format_function_id(new_path, new_idx.function_for_changed_line(ln)))
                else:  # pure deletion: lines removed after new line c
                    owners = {new_idx.function_for_changed_line(c), new_idx.function_for_changed_line(c + 1)}

                    if len(owners) == 1:
                        changed.add(format_function_id(new_path, owners.pop()))

    if not include_module:
        changed = {f for f in changed if not f.endswith("::" + MODULE)}

    return sorted(changed)


def _try_index_source(src: str | None) -> LineIndex | None:

    if src is None:

        return None
    try:

        return LineIndex(src)
    except SyntaxError:

        return None

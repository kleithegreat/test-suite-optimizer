"""Map source lines to the Python function that owns them (via ``ast``).

Function identifiers are ``"<relative/path.py>::<Qualified.name>"``, e.g.
``"pkg/geometry.py::Polygon.area"``; nested functions use
``outer.<locals>.inner`` like ``__qualname__``.  Lines outside every function
belong to ``"<path>::<module>"``.

Two views are needed:

* ``body_owner`` (for coverage): a ``def`` header and its decorators execute
  when the *enclosing* scope runs (e.g. at import), so only the body lines of
  a function count as "the function was executed".
* ``change_owner`` (for diffs): editing a header or decorator changes the
  function, so the whole span from the first decorator to ``end_lineno``
  belongs to it.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass

MODULE = "<module>"


@dataclass(frozen=True)
class FunctionSpan:
    qualname: str
    start: int  # first decorator line (or def line)
    body_start: int
    end: int


def function_spans(source: str) -> list[FunctionSpan]:
    tree = ast.parse(source)
    spans: list[FunctionSpan] = []

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = f"{prefix}{child.name}"
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                spans.append(FunctionSpan(q, start, child.body[0].lineno, child.end_lineno or child.lineno))
                visit(child, f"{q}.<locals>.")
            elif isinstance(child, ast.ClassDef):
                visit(child, f"{prefix}{child.name}.")
            else:
                visit(child, prefix)

    visit(tree, "")
    return spans


class LineIndex:
    """Per-file line -> owning function lookups."""

    def __init__(self, source: str):
        n = source.count("\n") + 2
        self.spans = function_spans(source)
        self.body_owner: list[str] = [MODULE] * (n + 1)
        self.change_owner: list[str] = [MODULE] * (n + 1)
        # Outer functions first so nested ones overwrite their own ranges.
        for s in sorted(self.spans, key=lambda s: (s.start, -s.end)):
            for ln in range(s.start, min(s.end, n) + 1):
                self.change_owner[ln] = s.qualname
            for ln in range(s.body_start, min(s.end, n) + 1):
                self.body_owner[ln] = s.qualname

    def executed(self, line: int) -> str:
        return self.body_owner[line] if 0 <= line < len(self.body_owner) else MODULE

    def changed(self, line: int) -> str:
        return self.change_owner[line] if 0 <= line < len(self.change_owner) else MODULE


def function_id(relpath: str, qualname: str) -> str:
    return f"{relpath}::{qualname}"

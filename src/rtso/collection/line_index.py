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

from .function_span import parse_function_spans

MODULE = "<module>"


class LineIndex:
    """Per-file line -> owning function lookups."""

    def __init__(self, source: str):
        n = source.count("\n") + 2
        self.spans = parse_function_spans(source)
        self.body_owner: list[str] = [MODULE] * (n + 1)
        self.change_owner: list[str] = [MODULE] * (n + 1)
        # Outer functions first so nested ones overwrite their own ranges.

        for s in sorted(self.spans, key=lambda s: (s.start, -s.end)):

            for ln in range(s.start, min(s.end, n) + 1):
                self.change_owner[ln] = s.qualname

            for ln in range(s.body_start, min(s.end, n) + 1):
                self.body_owner[ln] = s.qualname

    def function_for_executed_line(self, line: int) -> str:
        return self.body_owner[line] if 0 <= line < len(self.body_owner) else MODULE

    def function_for_changed_line(self, line: int) -> str:
        return self.change_owner[line] if 0 <= line < len(self.change_owner) else MODULE


def format_function_id(relpath: str, qualname: str) -> str:
    return f"{relpath}::{qualname}"

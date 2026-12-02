"""Convert coverage.py line contexts into the functions covered by each test."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from coverage import CoverageData

from .line_index import MODULE, LineIndex, format_function_id


def map_tests_to_functions(data: CoverageData, root: Path, tests: Iterable[str]) -> dict[str, set[str]]:
    """Keep every executed test, including tests with no recorded function coverage."""
    covers: dict[str, set[str]] = {t: set() for t in tests}

    for filename in data.measured_files():
        path = Path(filename)
        try:
            rel = path.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = path.as_posix()
        try:
            index = LineIndex(path.read_text())
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        by_line = data.contexts_by_lineno(filename)

        for line, contexts in by_line.items():
            fn = index.function_for_executed_line(line)

            if fn == MODULE:
                continue
            fid = format_function_id(rel, fn)

            for ctx in contexts:

                if ctx in covers:
                    covers[ctx].add(fid)
    return covers

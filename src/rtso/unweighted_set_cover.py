"""Unweighted set cover: prefer the test covering the most remaining targets."""

from collections.abc import Iterable

from .coverage_table import CoverageTable
from .selection_result import SelectionResult


def select_unweighted_set_cover(table: CoverageTable, targets: Iterable[str]) -> SelectionResult:
    """Ignore runtimes and break equal-coverage ties by test ID."""
    remaining = set(targets)
    selected = []

    while remaining:
        best_index = None
        best_key = None

        for index, (test, coverage) in enumerate(zip(table.tests, table.coverage)):
            gain = len(coverage & remaining)

            if gain == 0:
                continue
            key = (-gain, test)

            if best_key is None or key < best_key:
                best_index = index
                best_key = key

        if best_index is None:
            break
        selected.append(table.tests[best_index])
        remaining.difference_update(table.coverage[best_index])

    return SelectionResult(tuple(selected), frozenset(remaining))

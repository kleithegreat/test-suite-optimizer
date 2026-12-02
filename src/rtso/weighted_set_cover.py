"""Select tests by newly covered target functions per second of runtime."""

from collections.abc import Iterable

from .coverage_table import CoverageTable
from .selection_result import SelectionResult


def select_weighted_set_cover(table: CoverageTable, targets: Iterable[str]) -> SelectionResult:
    """Prefer zero-cost tests, then coverage per second; break ties by test ID."""
    remaining = set(targets)
    selected = []

    while remaining:
        best_index = None
        best_key = None

        for index, (test, cost, coverage) in enumerate(zip(table.tests, table.costs, table.coverage)):
            gain = len(coverage & remaining)

            if gain == 0:
                continue
            score = float("inf") if cost == 0 else gain / cost
            key = (-score, -gain, cost, test)

            if best_key is None or key < best_key:
                best_index = index
                best_key = key

        if best_index is None:
            break
        selected.append(table.tests[best_index])
        remaining.difference_update(table.coverage[best_index])

    return SelectionResult(tuple(selected), frozenset(remaining))

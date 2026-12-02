"""Remove expensive redundant tests while preserving target coverage."""

from collections import Counter
from collections.abc import Iterable

from .coverage_table import CoverageTable
from .selection_result import SelectionResult


def select_reverse_delete(table: CoverageTable, targets: Iterable[str]) -> SelectionResult:
    """Process decreasing cost, then test ID; retain tests with a unique target."""
    targets = frozenset(targets)
    coverage = [functions & targets for functions in table.coverage]
    counts = Counter(function for functions in coverage for function in functions)
    selected = {index for index, functions in enumerate(coverage) if functions}
    order = sorted(selected, key=lambda index: (-table.costs[index], table.tests[index]))

    for index in order:
        functions = coverage[index]

        if all(counts[function] > 1 for function in functions):
            selected.remove(index)
            counts.subtract(functions)

    return SelectionResult(
        tuple(test for index, test in enumerate(table.tests) if index in selected),
        frozenset(targets - counts.keys()),
    )

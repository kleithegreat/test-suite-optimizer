"""Keep every test with recorded coverage of at least one target function."""

from collections.abc import Iterable

from .coverage_table import CoverageTable
from .selection_result import SelectionResult


def select_all_affected_tests(table: CoverageTable, targets: Iterable[str]) -> SelectionResult:
    targets = frozenset(targets)
    selected = tuple(test for test, coverage in zip(table.tests, table.coverage) if coverage & targets)

    return SelectionResult(selected, targets - table.functions)

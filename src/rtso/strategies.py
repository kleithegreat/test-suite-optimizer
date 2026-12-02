"""Register test selectors here to include them in every benchmark."""

from collections.abc import Callable, Iterable

from .all_affected import select_all_affected_tests
from .coverage_table import CoverageTable
from .exact_dp import select_exact_dp
from .reverse_delete import select_reverse_delete
from .selection_result import SelectionResult
from .unweighted_set_cover import select_unweighted_set_cover
from .weighted_set_cover import select_weighted_set_cover

Selector = Callable[[CoverageTable, Iterable[str]], SelectionResult]


def select_all_tests(table: CoverageTable, targets: Iterable[str]) -> SelectionResult:
    """Naive baseline: always select every test, even when there are no targets."""
    return SelectionResult(table.tests, frozenset(targets) - table.functions)


STRATEGIES: dict[str, Selector] = {
    "run_all": select_all_tests,
    "weighted_set_cover": select_weighted_set_cover,
    "unweighted_set_cover": select_unweighted_set_cover,
    "all_affected": select_all_affected_tests,
    "reverse_delete": select_reverse_delete,
    "exact_dp": select_exact_dp,
}

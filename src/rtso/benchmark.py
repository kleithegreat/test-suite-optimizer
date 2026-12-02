"""Compare registered test-selection strategies using recorded runtimes."""

from collections.abc import Iterable
from statistics import median
from time import perf_counter

from .coverage_table import CoverageTable
from .exact_dp import ExactTargetLimit
from .strategies import STRATEGIES


def benchmark_selection(
    table: CoverageTable, targets: Iterable[str], repeat: int = 10, strategy: str = "weighted_set_cover"
) -> dict:
    """Measure selector overhead; test runtimes are estimates, not fresh executions."""

    if repeat < 1:
        raise ValueError("repeat must be at least 1")
    selector = STRATEGIES[strategy]
    targets = frozenset(targets)
    durations = []

    for _ in range(repeat):
        start = perf_counter()
        try:
            result = selector(table, targets)
        except ExactTargetLimit as error:
            return {
                "algorithm": strategy, "status": "skipped", "skip_reason": str(error),
                "runtime_basis": "recorded_per_test_times", "repeat": repeat,
                "full_test_count": len(table.tests), "target_function_count": len(targets),
                "full_recorded_time": table.total_cost,
                **dict.fromkeys([
                    "selected_test_count", "selected_tests", "covered_target_count", "uncovered_functions",
                    "complete", "selected_recorded_time", "recorded_time_saved", "recorded_time_saved_percent",
                    "selection_time_median", "estimated_selected_time_with_overhead",
                ]),
            }
        durations.append(perf_counter() - start)
    selected = set(result.selected_tests)

    if len(selected) != len(result.selected_tests):
        raise ValueError(f"Strategy {strategy!r} returned duplicate test IDs")
    unknown = selected - set(table.tests)

    if unknown:
        raise ValueError(f"Strategy {strategy!r} returned unknown test IDs: {sorted(unknown)}")
    covered = set().union(*(coverage for test, coverage in zip(table.tests, table.coverage) if test in selected))
    uncovered = targets - covered
    selected_time = sum(cost for test, cost in zip(table.tests, table.costs) if test in selected)
    full_time = table.total_cost
    overhead = median(durations)

    return {
        "algorithm": strategy,
        "status": "completed",
        "skip_reason": None,
        "runtime_basis": "recorded_per_test_times",
        "repeat": repeat,
        "full_test_count": len(table.tests),
        "selected_test_count": len(selected),
        "selected_tests": list(result.selected_tests),
        "target_function_count": len(targets),
        "covered_target_count": len(targets - uncovered),
        "uncovered_functions": sorted(uncovered),
        "complete": not uncovered,
        "full_recorded_time": full_time,
        "selected_recorded_time": selected_time,
        "recorded_time_saved": full_time - selected_time,
        "recorded_time_saved_percent": 100 * (full_time - selected_time) / full_time if full_time else None,
        "selection_time_median": overhead,
        "estimated_selected_time_with_overhead": selected_time + overhead,
    }


def benchmark_strategies(table: CoverageTable, targets: Iterable[str], repeat: int = 10) -> dict:
    """Run every registered selector against the same immutable target set."""

    if repeat < 1:
        raise ValueError("repeat must be at least 1")
    targets = frozenset(targets)
    results = [benchmark_selection(table, targets, repeat, name) for name in STRATEGIES]

    return {
        "runtime_basis": "recorded_per_test_times",
        "repeat": repeat,
        "full_test_count": len(table.tests),
        "full_recorded_time": table.total_cost,
        "target_function_count": len(targets),
        "complete": all(result["complete"] for result in results if result["status"] == "completed"),
        "results": results,
    }

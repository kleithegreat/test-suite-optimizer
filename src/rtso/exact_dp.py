"""Minimum-runtime set cover using memoized remaining-target subsets."""

from collections.abc import Iterable
from functools import cache

from .coverage_table import CoverageTable
from .selection_result import SelectionResult

MAX_TARGETS = 16


class ExactTargetLimit(ValueError):
    """The requested exact problem exceeds the supported state-space limit."""


def select_exact_dp(table: CoverageTable, targets: Iterable[str]) -> SelectionResult:
    """Return a minimum-cost cover of coverable targets and report missing ones."""
    targets = frozenset(targets)

    if len(targets) > MAX_TARGETS:
        raise ExactTargetLimit(f'exact_dp supports at most {MAX_TARGETS} requested targets; received {len(targets)}')
    available = table.functions
    uncovered = targets - available
    functions = sorted(targets & available)
    positions = {function: index for index, function in enumerate(functions)}
    masks = [sum(1 << positions[function] for function in coverage if function in positions)
             for coverage in table.coverage]
    order = sorted(range(len(table.tests)), key=lambda index: table.tests[index])
    choices = [[index for index in order if masks[index] & (1 << bit)] for bit in range(len(functions))]
    decisions = {}

    @cache
    def solve(remaining: int) -> float:

        if remaining == 0:
            return 0.0
        first = (remaining & -remaining).bit_length() - 1
        best = min(choices[first], key=lambda index: table.costs[index] + solve(remaining & ~masks[index]))
        decisions[remaining] = best

        return table.costs[best] + solve(remaining & ~masks[best])

    remaining = (1 << len(functions)) - 1
    solve(remaining)
    selected = []

    while remaining:
        index = decisions[remaining]
        selected.append(table.tests[index])
        remaining &= ~masks[index]

    return SelectionResult(tuple(selected), uncovered)

"""Exact subset-state solver for small evaluation instances, not a CLI strategy."""

from collections.abc import Iterable
from functools import cache
from math import inf

from rtso.coverage_table import CoverageTable


def minimum_cover_cost(table: CoverageTable, targets: Iterable[str], *, count_tests: bool = False) -> float:
    """Return the optimum cost (or count); cap targets to keep exponential work explicit."""
    targets = sorted(set(targets))

    if len(targets) > 16:
        raise ValueError('Exact evaluation is limited to 16 target functions')

    if not set(targets) <= table.functions:
        return inf
    positions = {target: index for index, target in enumerate(targets)}
    masks = [sum(1 << positions[function] for function in coverage if function in positions)
             for coverage in table.coverage]
    costs = [1.0] * len(table.tests) if count_tests else table.costs
    choices = [[index for index, mask in enumerate(masks) if mask & (1 << bit)] for bit in range(len(targets))]

    @cache
    def solve(remaining: int) -> float:

        if remaining == 0:
            return 0.0
        first = (remaining & -remaining).bit_length() - 1

        return min(costs[index] + solve(remaining & ~masks[index]) for index in choices[first])

    return solve((1 << len(targets)) - 1)

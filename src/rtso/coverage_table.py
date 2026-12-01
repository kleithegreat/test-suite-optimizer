"""Recorded test IDs, execution times in seconds, and covered function names.

This is input data only. Test-selection algorithms have not been implemented.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class CoverageTable:
    """Test-to-function coverage table with per-test execution times."""

    tests: tuple[str, ...]
    costs: tuple[float, ...]
    coverage: tuple[frozenset[str], ...]

    def __post_init__(self) -> None:

        if not (len(self.tests) == len(self.costs) == len(self.coverage)):
            raise ValueError("tests, costs and coverage must have equal length")

        if len(set(self.tests)) != len(self.tests):
            raise ValueError("test names must be unique")

        for name, c in zip(self.tests, self.costs):

            if not isfinite(c) or c < 0:
                raise ValueError(f"test {name!r} has invalid cost {c!r}")

    @classmethod
    def from_mapping(cls, coverage: Mapping[str, Iterable[str]], costs: Mapping[str, float]) -> CoverageTable:
        names = tuple(sorted(coverage))
        missing = [t for t in names if t not in costs]

        if missing:
            raise ValueError(f"missing execution time for tests: {missing[:5]}")

        return cls(
            tests=names,
            costs=tuple(float(costs[t]) for t in names),
            coverage=tuple(frozenset(coverage[t]) for t in names),
        )

    @property
    def functions(self) -> frozenset[str]:
        out: set[str] = set()

        for cov in self.coverage:
            out |= cov

        return frozenset(out)

    @property
    def total_cost(self) -> float:
        return float(sum(self.costs))

"""Core data model.

Two layers:

* :class:`CoverageTable` -- the user-facing input: named tests, their
  execution times, and which (named) functions each test covers.
* :class:`SetCoverInstance` -- the algorithmic object obtained by restricting
  the table to a set of *changed* functions.  Elements (changed functions that
  at least one test covers) are numbered ``0..k-1`` and every test's coverage
  is stored as a Python ``int`` used as a bitset, so set operations
  (union, difference, subset tests, popcount) are word-parallel.

Every algorithm in :mod:`rtso.algorithms` consumes a ``SetCoverInstance`` and
returns a :class:`Solution` (a set of test indices, plus metadata).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field


def bits(mask: int) -> Iterable[int]:
    """Yield the indices of the set bits of ``mask`` in increasing order."""
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def popcount(mask: int) -> int:
    return mask.bit_count()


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
            if not (c >= 0):  # also rejects NaN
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

    def restrict(self, changed: Iterable[str]) -> SetCoverInstance:
        """Build the weighted set-cover instance for a set of changed functions.

        Changed functions no test covers are recorded in ``uncoverable``; the
        universe of the instance is exactly the coverable changed functions.
        Tests are kept in the same order (index ``i`` is ``self.tests[i]``) so
        that solutions map straight back to names, even for tests that cover
        no changed function (their mask is simply 0).
        """
        changed_set = set(changed)
        covered_anywhere = self.functions
        elements = tuple(sorted(changed_set & covered_anywhere))
        uncoverable = tuple(sorted(changed_set - covered_anywhere))
        index = {f: i for i, f in enumerate(elements)}
        masks = []
        for cov in self.coverage:
            m = 0
            for f in cov:
                j = index.get(f)
                if j is not None:
                    m |= 1 << j
            masks.append(m)
        return SetCoverInstance(
            costs=self.costs,
            masks=tuple(masks),
            n_elements=len(elements),
            test_names=self.tests,
            element_names=elements,
            uncoverable=uncoverable,
        )


@dataclass(frozen=True)
class SetCoverInstance:
    """Weighted set cover: choose tests (sets) covering all elements cheaply.

    ``masks[i]`` is the bitset of elements covered by test ``i`` and
    ``costs[i] >= 0`` its execution time.  By construction every element is
    covered by at least one test (see :meth:`CoverageTable.restrict`), so a
    feasible cover always exists.
    """

    costs: tuple[float, ...]
    masks: tuple[int, ...]
    n_elements: int
    test_names: tuple[str, ...] = ()
    element_names: tuple[str, ...] = ()
    uncoverable: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if len(self.costs) != len(self.masks):
            raise ValueError("costs and masks must have equal length")
        if any(not (c >= 0) for c in self.costs):
            raise ValueError("costs must be non-negative")
        union = 0
        for m in self.masks:
            union |= m
        if union != self.universe:
            raise ValueError("every element must be covered by at least one test")

    # ------------------------------------------------------------------ basics
    @classmethod
    def from_sets(
        cls, sets: Sequence[Iterable[int]], costs: Sequence[float], n_elements: int | None = None
    ) -> SetCoverInstance:
        """Convenience constructor from explicit element-index sets."""
        masks = []
        for s in sets:
            m = 0
            for e in s:
                m |= 1 << e
            masks.append(m)
        if n_elements is None:
            union = 0
            for m in masks:
                union |= m
            n_elements = union.bit_length()
        return cls(costs=tuple(float(c) for c in costs), masks=tuple(masks), n_elements=n_elements)

    @property
    def m(self) -> int:
        """Number of tests (sets)."""
        return len(self.masks)

    @property
    def k(self) -> int:
        """Number of elements (coverable changed functions)."""
        return self.n_elements

    @property
    def universe(self) -> int:
        return (1 << self.n_elements) - 1

    def name(self, i: int) -> str:
        return self.test_names[i] if self.test_names else f"t{i}"

    def element_name(self, e: int) -> str:
        return self.element_names[e] if self.element_names else f"f{e}"

    def covering(self) -> list[list[int]]:
        """``covering()[e]`` = indices of tests covering element ``e``."""
        out: list[list[int]] = [[] for _ in range(self.n_elements)]
        for i, m in enumerate(self.masks):
            for e in bits(m):
                out[e].append(i)
        return out

    def frequency(self) -> int:
        """``f`` = max number of tests covering a single element."""
        cov = self.covering()
        return max((len(c) for c in cov), default=0)

    def max_set_size(self) -> int:
        """``d`` = max number of elements covered by a single test."""
        return max((popcount(m) for m in self.masks), default=0)

    def nnz(self) -> int:
        """Size of the incidence matrix (sum of |S_i|)."""
        return sum(popcount(m) for m in self.masks)

    # -------------------------------------------------------------- solutions
    def cost_of(self, selected: Iterable[int]) -> float:
        return float(sum(self.costs[i] for i in set(selected)))

    def covered_by(self, selected: Iterable[int]) -> int:
        m = 0
        for i in selected:
            m |= self.masks[i]
        return m

    def is_cover(self, selected: Iterable[int]) -> bool:
        return self.covered_by(selected) == self.universe

    def subinstance(self, tests: Sequence[int], elements: Sequence[int]) -> tuple[SetCoverInstance, list[int]]:
        """Instance induced by a subset of tests and elements.

        Returns the new instance and the map ``new test index -> old index``.
        Element indices are renumbered densely in the given order.
        """
        remap = {e: j for j, e in enumerate(elements)}
        masks = []
        for i in tests:
            nm = 0
            for e in bits(self.masks[i]):
                j = remap.get(e)
                if j is not None:
                    nm |= 1 << j
            masks.append(nm)
        sub = SetCoverInstance(
            costs=tuple(self.costs[i] for i in tests),
            masks=tuple(masks),
            n_elements=len(elements),
            test_names=tuple(self.name(i) for i in tests),
            element_names=tuple(self.element_name(e) for e in elements),
        )
        return sub, list(tests)


@dataclass
class Solution:
    """A selection of tests together with provenance and quality metadata."""

    selected: frozenset[int]
    cost: float
    algorithm: str
    runtime_s: float = 0.0
    lower_bound: float | None = None  # certified lower bound on OPT, if known
    optimal: bool = False  # True iff proven optimal
    info: dict = field(default_factory=dict)

    @property
    def gap(self) -> float | None:
        """Certified ratio ``cost / lower_bound`` (>= cost / OPT)."""
        if self.lower_bound is None:
            return None
        if self.lower_bound <= 0:
            return 1.0 if self.cost <= 1e-12 else float("inf")
        return self.cost / self.lower_bound


def make_solution(inst: SetCoverInstance, selected: Iterable[int], algorithm: str, **kwargs) -> Solution:
    sel = frozenset(selected)
    return Solution(selected=sel, cost=inst.cost_of(sel), algorithm=algorithm, **kwargs)


def harmonic(n: int) -> float:
    """H(n) = 1 + 1/2 + ... + 1/n (H(0) = 0)."""
    return sum(1.0 / i for i in range(1, n + 1))

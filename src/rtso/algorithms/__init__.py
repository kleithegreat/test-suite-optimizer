"""Algorithm registry.

Every entry maps a CLI/benchmark name to ``solver(inst, **options) -> Solution``
together with the guarantee it provides (documented in ``docs/algorithms.md``).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..model import SetCoverInstance, Solution
from .baselines import random_cover, retest_all, safe
from .exact import ExactLimitExceeded, astar, branch_and_bound
from .greedy import cheapest_first, greedy, greedy_unweighted
from .local_search import local_search
from .lp import ilp, lp_bound, lp_randomized, lp_round, solve_lp
from .primal_dual import primal_dual
from .redundancy import prune, reverse_delete, with_prune


@dataclass(frozen=True)
class AlgorithmSpec:
    name: str
    fn: Callable[..., Solution]
    kind: str  # "baseline" | "heuristic" | "approximation" | "exact"
    guarantee: str


ALGORITHMS: dict[str, AlgorithmSpec] = {
    spec.name: spec
    for spec in [
        AlgorithmSpec("retest-all", retest_all, "baseline", "feasible; cost = whole suite"),
        AlgorithmSpec("safe", safe, "baseline", "feasible; every test touching a change"),
        AlgorithmSpec("random", random_cover, "baseline", "feasible, minimal"),
        AlgorithmSpec("cheapest-first", cheapest_first, "heuristic", "feasible; no bound"),
        AlgorithmSpec("greedy-unweighted", greedy_unweighted, "heuristic", "feasible; no bound with costs"),
        AlgorithmSpec("reverse-delete", reverse_delete, "heuristic", "feasible, minimal; no constant bound"),
        AlgorithmSpec("greedy", greedy, "approximation", "H(d) <= ln d + 1"),
        AlgorithmSpec("greedy+prune", with_prune(greedy), "approximation", "H(d), minimal"),
        AlgorithmSpec("primal-dual", primal_dual, "approximation", "f"),
        AlgorithmSpec("primal-dual+prune", with_prune(primal_dual), "approximation", "f, minimal"),
        AlgorithmSpec("lp-round", lp_round, "approximation", "f"),
        AlgorithmSpec("lp-randomized", lp_randomized, "approximation", "O(log k) in expectation"),
        AlgorithmSpec("local-search", local_search, "approximation", "H(d) (starts from greedy), local optimum"),
        AlgorithmSpec("astar", astar, "exact", "optimal; O(2^k f) states"),
        AlgorithmSpec("bnb", branch_and_bound, "exact", "optimal unless time limit hit"),
        AlgorithmSpec("ilp", ilp, "exact", "optimal unless time limit hit (HiGHS)"),
    ]
}


def get(name: str) -> AlgorithmSpec:
    try:
        return ALGORITHMS[name]
    except KeyError:
        raise KeyError(f"unknown algorithm {name!r}; choose from {sorted(ALGORITHMS)}") from None


def run(name: str, inst: SetCoverInstance, **options) -> Solution:
    return get(name).fn(inst, **options)


__all__ = [
    "ALGORITHMS",
    "AlgorithmSpec",
    "ExactLimitExceeded",
    "astar",
    "branch_and_bound",
    "cheapest_first",
    "get",
    "greedy",
    "greedy_unweighted",
    "ilp",
    "local_search",
    "lp_bound",
    "lp_randomized",
    "lp_round",
    "primal_dual",
    "prune",
    "random_cover",
    "retest_all",
    "reverse_delete",
    "run",
    "safe",
    "solve_lp",
]

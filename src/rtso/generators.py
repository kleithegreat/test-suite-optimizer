"""Synthetic instance generators for the empirical evaluation.

Families
* ``uniform``     -- each (test, element) pair present with probability p.
* ``frequency``   -- every element covered by exactly ~f random tests
                     (controls overlap directly).
* ``codebase``    -- a structured model of a real project: functions grouped in
                     modules with a random call graph; cheap *unit* tests cover
                     a function and its callees, expensive *integration* tests
                     cover whole call trees across modules, end-to-end tests
                     cover a lot and cost the most.  Returns a CoverageTable.
* adversarial     -- ``greedy_trap`` (greedy pays H(n) * OPT),
                     ``primal_dual_trap`` (pricing pays f * OPT),
                     ``reverse_delete_trap`` (reverse delete pays ~n/2 * OPT).

Cost models (``costs=``): 'unit', 'uniform', 'lognormal' (heavy tail),
'size' (cost grows with coverage, as for integration tests).
"""

from __future__ import annotations

import math
import random

from .model import CoverageTable, SetCoverInstance


def _costs(rng: random.Random, sizes: list[int], model: str, sigma: float = 1.0) -> list[float]:
    if model == "unit":
        return [1.0] * len(sizes)
    if model == "uniform":
        return [round(rng.uniform(1, 10), 3) for _ in sizes]
    if model == "lognormal":
        return [round(rng.lognormvariate(0, sigma), 4) + 0.001 for _ in sizes]
    if model == "size":
        return [round(0.2 + s**1.2 * rng.uniform(0.5, 1.5), 3) for s in sizes]
    raise ValueError(f"unknown cost model {model!r}")


def _ensure_covered(rng: random.Random, sets: list[set[int]], k: int) -> None:
    covered = set().union(*sets) if sets else set()
    for e in range(k):
        if e not in covered:
            rng.choice(sets).add(e)


def uniform(m: int, k: int, p: float, *, costs: str = "uniform", seed: int = 0, sigma: float = 1.0) -> SetCoverInstance:
    rng = random.Random(seed)
    sets = [{e for e in range(k) if rng.random() < p} for _ in range(m)]
    _ensure_covered(rng, sets, k)
    return SetCoverInstance.from_sets(sets, _costs(rng, [len(s) for s in sets], costs, sigma), k)


def frequency(m: int, k: int, f: int, *, costs: str = "uniform", seed: int = 0, sigma: float = 1.0) -> SetCoverInstance:
    rng = random.Random(seed)
    sets: list[set[int]] = [set() for _ in range(m)]
    for e in range(k):
        for i in rng.sample(range(m), min(f, m)):
            sets[i].add(e)
    return SetCoverInstance.from_sets(sets, _costs(rng, [len(s) for s in sets], costs, sigma), k)


def codebase(
    *,
    n_modules: int = 20,
    funcs_per_module: int = 25,
    n_unit: int = 400,
    n_integration: int = 80,
    n_e2e: int = 10,
    call_fanout: float = 2.0,
    cross_module: float = 0.15,
    seed: int = 0,
) -> CoverageTable:
    """Generate a realistic-looking coverage table for a synthetic project."""
    rng = random.Random(seed)
    funcs = [f"mod{m:02d}.py::f{j:03d}" for m in range(n_modules) for j in range(funcs_per_module)]
    module_of = [i // funcs_per_module for i in range(len(funcs))]
    # random DAG call graph: a function calls later functions (mostly same module)
    calls: list[list[int]] = [[] for _ in funcs]
    for i in range(len(funcs)):
        n_calls = int(rng.expovariate(1 / call_fanout))
        for _ in range(n_calls):
            if rng.random() < cross_module:
                j = rng.randrange(len(funcs))
            else:
                base = module_of[i] * funcs_per_module
                j = base + rng.randrange(funcs_per_module)
            if j > i:
                calls[i].append(j)

    def reach(starts: list[int], limit: int) -> set[int]:
        seen, stack = set(), list(starts)
        while stack and len(seen) < limit:
            u = stack.pop()
            if u in seen:
                continue
            seen.add(u)
            stack.extend(calls[u])
        return seen

    cov: dict[str, set[str]] = {}
    times: dict[str, float] = {}
    for t in range(n_unit):
        entry = rng.randrange(len(funcs))
        s = reach([entry], limit=8)
        name = f"tests/unit/test_{module_of[entry]:02d}.py::test_{t:04d}"
        cov[name] = {funcs[i] for i in s}
        times[name] = round(rng.lognormvariate(math.log(0.05), 0.8), 4)
    for t in range(n_integration):
        mods = rng.sample(range(n_modules), k=min(n_modules, rng.randint(2, 4)))
        entries = [m * funcs_per_module + rng.randrange(funcs_per_module) for m in mods for _ in range(3)]
        s = reach(entries, limit=80)
        name = f"tests/integration/test_flow.py::test_{t:03d}"
        cov[name] = {funcs[i] for i in s}
        times[name] = round(rng.lognormvariate(math.log(2.0), 0.6), 3)
    for t in range(n_e2e):
        entries = rng.sample(range(len(funcs)), k=min(len(funcs), 40))
        s = reach(entries, limit=400)
        name = f"tests/e2e/test_e2e.py::test_{t:02d}"
        cov[name] = {funcs[i] for i in s}
        times[name] = round(rng.lognormvariate(math.log(30.0), 0.4), 2)
    return CoverageTable.from_mapping(cov, times)


def codebase_change(table: CoverageTable, n_changed: int, *, localized: bool = True, seed: int = 0) -> list[str]:
    """A plausible commit: changed functions clustered in 1-3 modules."""
    rng = random.Random(seed)
    funcs = sorted(table.functions)
    if not localized:
        return rng.sample(funcs, min(n_changed, len(funcs)))
    modules = sorted({f.split("::")[0] for f in funcs})
    chosen_mods = rng.sample(modules, min(len(modules), rng.randint(1, 3)))
    pool = [f for f in funcs if f.split("::")[0] in chosen_mods]
    return rng.sample(pool, min(n_changed, len(pool)))


# ---------------------------------------------------------------- adversarial
def greedy_trap(n: int, eps: float = 1e-3) -> SetCoverInstance:
    """Singletons {i} with cost 1/(i+1) vs one test covering all for 1 + eps.

    Greedy always prefers the singleton of the largest remaining index
    (ratio 1/(r) < (1+eps)/r when r elements remain), paying H(n);
    OPT = 1 + eps.
    """
    sets = [{i} for i in range(n)] + [set(range(n))]
    costs = [1.0 / (n - i) for i in range(n)] + [1.0 + eps]
    return SetCoverInstance.from_sets(sets, costs, n)


def primal_dual_trap(n: int, f: int = 2) -> SetCoverInstance:
    """f-partite 'hypergraph vertex cover': parts of n tests, one element per
    f-tuple (one test from each part), unit costs.  OPT = n (one whole part).
    Elements are ordered so the 'diagonal' tuples (i, i, ..., i) come first;
    pricing makes all f*n tests tight -> cost f*n = f * OPT."""
    import itertools

    tuples = sorted(itertools.product(range(n), repeat=f), key=lambda t: (len(set(t)) != 1, t))
    sets: list[set[int]] = [set() for _ in range(n * f)]
    for e, tup in enumerate(tuples):
        for part, v in enumerate(tup):
            sets[part * n + v].add(e)
    return SetCoverInstance.from_sets(sets, [1.0] * (n * f), len(tuples))


def reverse_delete_trap(n: int) -> SetCoverInstance:
    """n unit-cost singletons plus one test covering everything at cost 2.
    Reverse delete removes the expensive test first (it is redundant) and
    ends with cost n; OPT = 2."""
    sets = [{i} for i in range(n)] + [set(range(n))]
    return SetCoverInstance.from_sets(sets, [1.0] * n + [2.0], n)

"""Set multicover: every changed function must be exercised by at least ``r``
distinct selected tests (or by all of its tests when fewer than ``r`` exist).

Motivation: covering a changed function once does not mean a regression in it
is detected (the one test may not check the changed behaviour).  Requiring
redundancy trades time for detection probability; ``bench/mutation_study.py``
measures that trade-off.

Demand of element e: ``r_e = min(r, f_e)`` with f_e = #tests covering e, so the
instance is always feasible.

``greedy_multicover`` -- pick the test minimising cost / (residual demand it
    satisfies), where a test reduces the residual demand of each of its elements
    by 1.  H(d)-approximation for (unweighted-demand) set multicover
    (Dobson 1982; Rajagopalan & Vazirani 1993).
``ilp_multicover``    -- exact: min c.x  s.t.  A x >= r_e, x in {0,1}.
"""

from __future__ import annotations

import time

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from ..model import SetCoverInstance, Solution, bits, make_solution
from .lp import incidence_matrix


def demands(inst: SetCoverInstance, r: int) -> list[int]:
    return [min(r, len(c)) for c in inst.covering()]


def is_multicover(inst: SetCoverInstance, selected, r: int) -> bool:
    need = demands(inst, r)
    have = [0] * inst.k
    for i in set(selected):
        for e in bits(inst.masks[i]):
            have[e] += 1
    return all(h >= n for h, n in zip(have, need))


def greedy_multicover(inst: SetCoverInstance, r: int = 2) -> Solution:
    t0 = time.perf_counter()
    residual = demands(inst, r)
    remaining = {i for i in range(inst.m) if inst.masks[i]}
    selected: list[int] = []
    while any(residual):
        best, best_key = None, None
        for i in remaining:
            gain = sum(1 for e in bits(inst.masks[i]) if residual[e] > 0)
            if gain == 0:
                continue
            key = (inst.costs[i] / gain, -gain, i)
            if best_key is None or key < best_key:
                best, best_key = i, key
        assert best is not None
        selected.append(best)
        remaining.discard(best)
        for e in bits(inst.masks[best]):
            if residual[e] > 0:
                residual[e] -= 1
    # prune: drop tests (most expensive first) whose removal keeps demands met
    have = [0] * inst.k
    for i in selected:
        for e in bits(inst.masks[i]):
            have[e] += 1
    need = demands(inst, r)
    keep = []
    for i in sorted(selected, key=lambda j: -inst.costs[j]):
        if all(have[e] > need[e] for e in bits(inst.masks[i])):
            for e in bits(inst.masks[i]):
                have[e] -= 1
        else:
            keep.append(i)
    return make_solution(inst, keep, f"greedy-multicover(r={r})", runtime_s=time.perf_counter() - t0)


def ilp_multicover(inst: SetCoverInstance, r: int = 2, *, time_limit: float = 60.0) -> Solution:
    t0 = time.perf_counter()
    if inst.k == 0:
        return make_solution(inst, [], f"ilp-multicover(r={r})", optimal=True, lower_bound=0.0)
    A = incidence_matrix(inst)
    res = milp(
        np.asarray(inst.costs, dtype=float),
        constraints=LinearConstraint(A, lb=np.asarray(demands(inst, r), dtype=float), ub=np.inf),
        integrality=np.ones(inst.m),
        bounds=Bounds(0, 1),
        options={"disp": False, "time_limit": time_limit},
    )
    if res.x is None:
        raise RuntimeError(res.message)
    sel = [i for i in range(inst.m) if res.x[i] > 0.5]
    return make_solution(
        inst,
        sel,
        f"ilp-multicover(r={r})",
        runtime_s=time.perf_counter() - t0,
        optimal=res.status == 0,
        lower_bound=float(res.fun) if res.status == 0 else None,
    )

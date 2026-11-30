"""LP relaxation, LP rounding and the exact ILP.

LP relaxation (P):   min  sum_i c_i x_i
                     s.t. sum_{i ∋ e} x_i >= 1   for every element e
                          0 <= x_i <= 1
Its optimum LP* satisfies LP* <= OPT, so it certifies solution quality.

``lp_round``      -- deterministic rounding: take every test with
                     x_i >= 1/f.  Each constraint has at most f variables
                     summing to >= 1, so one of them is >= 1/f: feasible.
                     Cost <= f * LP* <= f * OPT.
``lp_randomized`` -- randomized rounding: ceil(ln k) + 2 independent rounds,
                     each taking test i with probability x_i; any element
                     still uncovered is repaired greedily, then the cover is
                     pruned.  Expected cost O(log k) * LP*.
``ilp``           -- exact 0/1 program solved with HiGHS branch-and-cut
                     (``scipy.optimize.milp``); used as the reference optimum.
"""

from __future__ import annotations

import math
import time

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import csr_matrix

from ..model import SetCoverInstance, Solution, bits, make_solution, popcount
from .redundancy import prune


def incidence_matrix(inst: SetCoverInstance) -> csr_matrix:
    """k x m 0/1 matrix A with A[e, i] = 1 iff test i covers element e."""
    rows, cols = [], []
    for i, m in enumerate(inst.masks):
        for e in bits(m):
            rows.append(e)
            cols.append(i)
    data = np.ones(len(rows))
    return csr_matrix((data, (rows, cols)), shape=(inst.k, inst.m))


def solve_lp(inst: SetCoverInstance) -> tuple[float, np.ndarray, np.ndarray]:
    """Return (LP*, x*, y*) where y* are optimal dual prices of the cover rows."""
    if inst.k == 0:
        return 0.0, np.zeros(inst.m), np.zeros(0)
    A = incidence_matrix(inst)
    c = np.asarray(inst.costs, dtype=float)
    res = linprog(
        c,
        A_ub=-A,
        b_ub=-np.ones(inst.k),
        bounds=(0, 1),
        method="highs",
    )
    if res.status != 0:
        raise RuntimeError(f"LP solver failed: {res.message}")
    duals = -np.asarray(res.ineqlin.marginals)
    return float(res.fun), np.asarray(res.x), duals


def lp_bound(inst: SetCoverInstance) -> float:
    return solve_lp(inst)[0]


def lp_round(inst: SetCoverInstance) -> Solution:
    t0 = time.perf_counter()
    val, x, _ = solve_lp(inst)
    f = inst.frequency()
    thr = 1.0 / f - 1e-9 if f else 1.0
    sel = [i for i in range(inst.m) if x[i] >= thr and inst.masks[i]]
    assert inst.is_cover(sel), "threshold rounding must be feasible"
    return make_solution(
        inst,
        sel,
        "lp-round",
        runtime_s=time.perf_counter() - t0,
        lower_bound=val,
        info={"lp": val, "guarantee": float(f), "fractional": int(np.sum((x > 1e-9) & (x < 1 - 1e-9)))},
    )


def lp_randomized(inst: SetCoverInstance, *, seed: int = 0) -> Solution:
    t0 = time.perf_counter()
    val, x, _ = solve_lp(inst)
    rng = np.random.default_rng(seed)
    rounds = math.ceil(math.log(max(inst.k, 1))) + 2
    chosen = np.zeros(inst.m, dtype=bool)
    for _ in range(rounds):
        chosen |= rng.random(inst.m) < x
    sel = [i for i in range(inst.m) if chosen[i] and inst.masks[i]]
    covered = inst.covered_by(sel)
    repaired = 0
    while covered != inst.universe:  # greedy repair of the (rare) leftovers
        best = min(
            (i for i in range(inst.m) if inst.masks[i] & ~covered),
            key=lambda i: (inst.costs[i] / popcount(inst.masks[i] & ~covered), i),
        )
        sel.append(best)
        covered |= inst.masks[best]
        repaired += 1
    sel = prune(inst, sel)
    return make_solution(
        inst,
        sel,
        "lp-randomized",
        runtime_s=time.perf_counter() - t0,
        lower_bound=val,
        info={"lp": val, "rounds": rounds, "repaired": repaired},
    )


def ilp(inst: SetCoverInstance, *, time_limit: float | None = 60.0) -> Solution:
    t0 = time.perf_counter()
    if inst.k == 0:
        return make_solution(inst, [], "ilp", runtime_s=0.0, lower_bound=0.0, optimal=True)
    A = incidence_matrix(inst)
    c = np.asarray(inst.costs, dtype=float)
    opts = {"disp": False}
    if time_limit is not None:
        opts["time_limit"] = float(time_limit)
    res = milp(
        c,
        constraints=LinearConstraint(A, lb=np.ones(inst.k), ub=np.inf),
        integrality=np.ones(inst.m),
        bounds=Bounds(0, 1),
        options=opts,
    )
    if res.x is None:
        raise RuntimeError(f"MILP solver failed: {res.message}")
    sel = [i for i in range(inst.m) if res.x[i] > 0.5]
    optimal = res.status == 0
    lb = getattr(res, "mip_dual_bound", None)
    if optimal:
        lb = float(res.fun)
    return make_solution(
        inst,
        sel,
        "ilp",
        runtime_s=time.perf_counter() - t0,
        lower_bound=None if lb is None or not math.isfinite(lb) else float(lb),
        optimal=optimal,
        info={"status": int(res.status), "message": res.message, "mip_gap": getattr(res, "mip_gap", None)},
    )

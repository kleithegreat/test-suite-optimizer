"""Budgeted maximum coverage: "I have B seconds of CI -- cover as many
changed functions as possible."

This is the natural dual question to set cover and lets us draw the full
time/coverage trade-off curve.

``budget_greedy``   -- cost-effectiveness greedy restricted to tests that still
                       fit in the budget, returning the better of that and the
                       best single affordable test.  (1 - 1/e)/2 ~ 0.316
                       approximation (Khuller, Moss & Naor 1999; Krause &
                       Guestrin 2005).
``budget_enum``     -- partial enumeration: try every seed of <= ``seed_size``
                       tests and complete each greedily.  With seed_size = 3
                       this is a (1 - 1/e) ~ 0.632 approximation (KMN 1999 /
                       Sviridenko 2004) in O(m^3 * greedy) time.
``budget_ilp``      -- exact MILP: max sum y_e s.t. y_e <= sum_{i ∋ e} x_i,
                       sum c_i x_i <= B, x, y binary.
``pareto_frontier`` -- exact (time, coverage) frontier by solving budget_ilp
                       at each breakpoint, or the greedy curve.
"""

from __future__ import annotations

import time
from itertools import combinations

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import bmat, csr_matrix, identity

from ..model import SetCoverInstance, Solution, make_solution, popcount
from .lp import incidence_matrix


def _greedy_complete(inst: SetCoverInstance, budget: float, seed: tuple[int, ...]) -> list[int]:
    sel = list(seed)
    spent = sum(inst.costs[i] for i in seed)
    covered = inst.covered_by(seed)
    cand = set(i for i in range(inst.m) if inst.masks[i]) - set(seed)
    while True:
        best, best_key = None, None
        for i in cand:
            if spent + inst.costs[i] > budget + 1e-12:
                continue
            gain = popcount(inst.masks[i] & ~covered)
            if gain == 0:
                continue
            key = (gain / inst.costs[i]) if inst.costs[i] > 0 else float("inf")
            if best_key is None or (key, gain, -i) > best_key:
                best, best_key = i, (key, gain, -i)
        if best is None:
            return sel
        sel.append(best)
        spent += inst.costs[best]
        covered |= inst.masks[best]
        cand.discard(best)


def _cov(inst: SetCoverInstance, sel) -> int:
    return popcount(inst.covered_by(sel))


def budget_greedy(inst: SetCoverInstance, budget: float) -> Solution:
    t0 = time.perf_counter()
    g = _greedy_complete(inst, budget, ())
    singles = [i for i in range(inst.m) if inst.costs[i] <= budget and inst.masks[i]]
    best_single = max(singles, key=lambda i: (popcount(inst.masks[i]), -inst.costs[i]), default=None)
    sel = g
    if best_single is not None and popcount(inst.masks[best_single]) > _cov(inst, g):
        sel = [best_single]
    return make_solution(
        inst,
        sel,
        "budget-greedy",
        runtime_s=time.perf_counter() - t0,
        info={"budget": budget, "covered": _cov(inst, sel)},
    )


def budget_enum(inst: SetCoverInstance, budget: float, *, seed_size: int = 3) -> Solution:
    t0 = time.perf_counter()
    relevant = [i for i in range(inst.m) if inst.masks[i] and inst.costs[i] <= budget]
    best, best_val = [], (-1, 0.0)
    for r in range(1, seed_size + 1):
        for seed in combinations(relevant, r):
            if sum(inst.costs[i] for i in seed) > budget + 1e-12:
                continue
            sel = seed if r < seed_size else _greedy_complete(inst, budget, seed)
            val = (_cov(inst, sel), -inst.cost_of(sel))
            if val > best_val:
                best, best_val = list(sel), val
    return make_solution(
        inst,
        best,
        "budget-enum",
        runtime_s=time.perf_counter() - t0,
        info={"budget": budget, "covered": _cov(inst, best), "seed_size": seed_size},
    )


def budget_ilp(inst: SetCoverInstance, budget: float, *, time_limit: float = 60.0) -> Solution:
    """Exact budgeted max coverage; ties broken toward lower cost."""
    t0 = time.perf_counter()
    m, k = inst.m, inst.k
    A = incidence_matrix(inst)  # k x m
    c = np.asarray(inst.costs, dtype=float)
    # variables: [x_0..x_{m-1}, y_0..y_{k-1}]
    # maximize sum y - tiny * cost  -> minimize -sum y + eps * c.x
    eps = 1e-6 / (1.0 + float(c.sum()))
    obj = np.concatenate([eps * c, -np.ones(k)])
    cover = bmat([[-A, identity(k, format="csr")]])  # y_e - sum x <= 0
    budget_row = csr_matrix(np.concatenate([c, np.zeros(k)])[None, :])
    # HiGHS accepts constraint violations up to its feasibility tolerance
    # (~1e-7), so a selection may exceed the budget by a hair.  Enforce the
    # budget exactly by re-solving with a slightly tighter right-hand side.
    rhs = budget
    for _ in range(4):
        cons = [
            LinearConstraint(cover, -np.inf, np.zeros(k)),
            LinearConstraint(budget_row, -np.inf, rhs),
        ]
        res = milp(
            obj,
            constraints=cons,
            integrality=np.ones(m + k),
            bounds=Bounds(0, 1),
            options={"disp": False, "time_limit": time_limit},
        )
        if res.x is None:
            raise RuntimeError(res.message)
        sel = [i for i in range(m) if res.x[i] > 0.5]
        if inst.cost_of(sel) <= budget + 1e-12:
            break
        rhs -= 1e-6 * max(1.0, budget)
    else:
        sel = []  # pragma: no cover - empty selection always fits
    return make_solution(
        inst,
        sel,
        "budget-ilp",
        runtime_s=time.perf_counter() - t0,
        optimal=res.status == 0,
        info={"budget": budget, "covered": _cov(inst, sel)},
    )


def greedy_curve(inst: SetCoverInstance) -> list[tuple[float, int]]:
    """(cumulative time, #covered) after each step of the set-cover greedy."""
    from .greedy import greedy

    order = greedy(inst).info["order"]
    pts, spent, covered = [(0.0, 0)], 0.0, 0
    for i in order:
        spent += inst.costs[i]
        covered |= inst.masks[i]
        pts.append((spent, popcount(covered)))
    return pts


def pareto_frontier(inst: SetCoverInstance, budgets, method: str = "ilp") -> list[tuple[float, int, float]]:
    """For each budget return (budget, #covered, time used)."""
    fn = {"ilp": budget_ilp, "greedy": budget_greedy, "enum": budget_enum}[method]
    out = []
    for b in budgets:
        s = fn(inst, b)
        out.append((float(b), s.info["covered"], s.cost))
    return out

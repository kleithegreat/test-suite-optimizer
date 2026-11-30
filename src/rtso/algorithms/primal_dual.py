"""Pricing (primal-dual) method -- Kleinberg & Tardos, Section 11.4.

Each element ``e`` (changed function) pays a price ``p_e >= 0``.  Prices are
*fair*: for every test ``i``, ``sum_{e in S_i} p_e <= c_i``.  A test is
*tight* when equality holds.

Algorithm: process elements in order; for each still-uncovered element ``e``
raise ``p_e`` by ``delta = min_{i ∋ e} (c_i - paid_i)``, which makes at least
one test containing ``e`` tight; select every newly tight test.

Guarantees
* Feasibility: when ``e`` is processed it becomes covered (some test containing
  it turns tight and is selected), so the output is a cover.
* Lower bound: fair prices are a feasible solution of the LP dual
  ``max sum p_e  s.t. sum_{e in S_i} p_e <= c_i``, hence ``sum p_e <= OPT``.
* f-approximation: each selected test is tight, so
  ``cost(C) = sum_{i in C} sum_{e in S_i} p_e <= f * sum_e p_e <= f * OPT``,
  where ``f`` is the maximum number of tests covering one element.

Runtime O(nnz): each element is raised at most once and touches each of its
tests once.
"""

from __future__ import annotations

import time

from ..model import SetCoverInstance, Solution, make_solution

_EPS = 1e-12


def primal_dual(inst: SetCoverInstance, *, order: str = "index") -> Solution:
    """``order``: 'index' (input order) or 'rare' (fewest covering tests first)."""
    t0 = time.perf_counter()
    covering = inst.covering()
    elems = list(range(inst.k))
    if order == "rare":
        elems.sort(key=lambda e: (len(covering[e]), e))
    elif order != "index":
        raise ValueError(f"unknown order {order!r}")

    paid = [0.0] * inst.m
    prices = [0.0] * inst.k
    covered = 0
    selected: list[int] = []
    in_sel = [False] * inst.m
    for e in elems:
        if covered >> e & 1:
            continue
        delta = min(inst.costs[i] - paid[i] for i in covering[e])
        delta = max(delta, 0.0)
        prices[e] = delta
        for i in covering[e]:
            paid[i] += delta
            if not in_sel[i] and paid[i] >= inst.costs[i] - _EPS * max(1.0, inst.costs[i]):
                in_sel[i] = True
                selected.append(i)
                covered |= inst.masks[i]
    lb = sum(prices)
    return make_solution(
        inst,
        selected,
        "primal-dual",
        runtime_s=time.perf_counter() - t0,
        lower_bound=lb,
        info={"prices": prices, "guarantee": float(max((len(c) for c in covering), default=0))},
    )

"""Local search improvement for an existing cover.

Moves (first-improvement, repeated until none applies):

* **drop**   -- remove a redundant test (all its elements covered twice).
* **swap**   -- replace selected ``s`` by an unselected ``t`` with
                ``c_t < c_s`` that covers every element *privately* covered
                by ``s`` (covered by no other selected test).
* **2-for-1** -- replace selected ``s1, s2`` by one unselected ``t`` with
                ``c_t < c_s1 + c_s2`` covering the elements private to
                ``{s1, s2}``.

Each move keeps the selection a cover and strictly decreases its cost, so the
procedure terminates at a local optimum and never returns anything worse than
its input -- it inherits the input's approximation guarantee but adds none.
"""

from __future__ import annotations

import time
from itertools import combinations

from ..model import SetCoverInstance, Solution, bits, make_solution
from .redundancy import prune


def _private(inst: SetCoverInstance, sel: set[int], count: list[int], group: tuple[int, ...]) -> int:
    """Elements covered by ``group`` and by no other selected test."""
    gmask = 0
    for s in group:
        gmask |= inst.masks[s]
    priv = 0
    for e in bits(gmask):
        inside = sum(1 for s in group if inst.masks[s] >> e & 1)
        if count[e] == inside:
            priv |= 1 << e
    return priv


def improve(
    inst: SetCoverInstance, selected, *, two_for_one: bool = True, max_rounds: int = 10_000
) -> tuple[list[int], dict]:
    sel = set(prune(inst, selected))
    count = [0] * inst.k
    for s in sel:
        for e in bits(inst.masks[s]):
            count[e] += 1
    stats = {"swap": 0, "2for1": 0, "drop": 0}
    eps = 1e-12
    relevant = [i for i in range(inst.m) if inst.masks[i]]

    def apply(remove: tuple[int, ...], add: int | None) -> None:
        for s in remove:
            sel.discard(s)
            for e in bits(inst.masks[s]):
                count[e] -= 1
        if add is not None:
            sel.add(add)
            for e in bits(inst.masks[add]):
                count[e] += 1

    for _ in range(max_rounds):
        moved = False
        # swap moves: most expensive selected tests first
        for s in sorted(sel, key=lambda i: -inst.costs[i]):
            priv = _private(inst, sel, count, (s,))
            if priv == 0:
                apply((s,), None)
                stats["drop"] += 1
                moved = True
                break
            best = None
            for t in relevant:
                if t not in sel and inst.costs[t] < inst.costs[s] - eps and inst.masks[t] & priv == priv:
                    if best is None or inst.costs[t] < inst.costs[best]:
                        best = t
            if best is not None:
                apply((s,), best)
                stats["swap"] += 1
                moved = True
                break
        if not moved and two_for_one:
            for s1, s2 in combinations(sorted(sel), 2):
                priv = _private(inst, sel, count, (s1, s2))
                budget = inst.costs[s1] + inst.costs[s2] - eps
                best = None
                for t in relevant:
                    if t not in sel and inst.costs[t] < budget and inst.masks[t] & priv == priv:
                        if best is None or inst.costs[t] < inst.costs[best]:
                            best = t
                if best is not None:
                    apply((s1, s2), best)
                    stats["2for1"] += 1
                    moved = True
                    break
        if not moved:
            break
        # a swap can make other tests redundant
        pruned = set(prune(inst, sel))
        if pruned != sel:
            stats["drop"] += len(sel) - len(pruned)
            apply(tuple(sel - pruned), None)
    assert inst.is_cover(sel)
    return sorted(sel), stats


def local_search(inst: SetCoverInstance, *, start: Solution | None = None) -> Solution:
    t0 = time.perf_counter()
    if start is None:
        from .greedy import greedy

        start = greedy(inst)
    sel, stats = improve(inst, start.selected)
    return make_solution(
        inst,
        sel,
        "local-search",
        runtime_s=start.runtime_s + time.perf_counter() - t0,
        lower_bound=start.lower_bound,
        info={"start": start.algorithm, "start_cost": start.cost, **stats},
    )

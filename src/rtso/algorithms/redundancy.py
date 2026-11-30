"""Redundancy elimination.

``prune``          -- turn any cover into a *minimal* cover (no test can be
                      dropped) by trying to remove tests, most expensive first.
                      Never increases cost, so it preserves every
                      approximation guarantee of the cover it starts from.
``reverse_delete`` -- the "remove expensive redundant tests from the full
                      suite" approach: ``prune`` applied to every test that
                      touches a changed function.  Always feasible and
                      minimal, but has no constant approximation guarantee
                      (see ``rtso.generators.reverse_delete_trap``).

A test ``t`` in a cover ``C`` is redundant iff every element of ``S_t`` is
covered at least twice by ``C``.  Keeping a per-element counter makes each
check O(|S_t|), for O(nnz + |C| log |C|) total.
"""

from __future__ import annotations

import time
from collections.abc import Iterable

from ..model import SetCoverInstance, Solution, bits, make_solution


def prune(inst: SetCoverInstance, selected: Iterable[int]) -> list[int]:
    sel = sorted(set(selected), key=lambda i: (-inst.costs[i], i))
    count = [0] * inst.k
    for i in sel:
        for e in bits(inst.masks[i]):
            count[e] += 1
    keep = []
    for i in sel:
        elems = list(bits(inst.masks[i]))
        if all(count[e] >= 2 for e in elems):
            for e in elems:
                count[e] -= 1
        else:
            keep.append(i)
    return keep


def reverse_delete(inst: SetCoverInstance) -> Solution:
    t0 = time.perf_counter()
    relevant = [i for i, m in enumerate(inst.masks) if m]
    sel = prune(inst, relevant)
    return make_solution(inst, sel, "reverse-delete", runtime_s=time.perf_counter() - t0)


def with_prune(base):
    """Decorate a solver so its output is post-processed by :func:`prune`."""

    def solver(inst: SetCoverInstance, **kw) -> Solution:
        sol = base(inst, **kw)
        t0 = time.perf_counter()
        sel = prune(inst, sol.selected)
        out = make_solution(
            inst,
            sel,
            sol.algorithm + "+prune",
            runtime_s=sol.runtime_s + time.perf_counter() - t0,
            lower_bound=sol.lower_bound,
            optimal=sol.optimal,
            info={**sol.info, "pruned": len(sol.selected) - len(sel)},
        )
        return out

    solver.__name__ = base.__name__ + "_prune"
    solver.__doc__ = f"{base.__name__} followed by redundancy pruning."
    return solver

"""Exact algorithms for small instances.

The universe in regression test selection is the set of *changed* functions,
which is usually small (a commit touches a handful of functions) even when the
suite has thousands of tests.  That makes algorithms exponential only in ``k``
practical.

``astar``  -- shortest path over coverage states ("subset DP").
              State = bitmask of covered elements; from state ``M`` let ``e``
              be the lowest uncovered element; edges go to ``M | S_t`` with
              weight ``c_t`` for every test ``t`` covering ``e``.
              *Correctness*: any path 0 -> U selects tests whose union is U,
              so dist(U) >= OPT; conversely, following an optimal cover C and
              always taking the test of C that covers the lowest uncovered
              element gives a path of cost <= c(C) = OPT.  Hence dist(U) = OPT.
              Branching only on the lowest uncovered element (instead of all
              tests) keeps the out-degree at f_e and is what makes this
              O(2^k * f) rather than O(2^k * m).
              Elements are renumbered rarest-first so the branching factor is
              smallest near the root.  The heuristic
              h(M) = max_{e uncovered} min_{t ∋ e} c_t is consistent (adding
              test t only removes elements whose min-cost is <= c_t), so A*
              never re-expands a state and dist is exact when U is popped.

``branch_and_bound`` -- DFS that branches on the uncovered element with the
              fewest available tests; the j-th child selects the j-th
              cheapest such test and *forbids* the first j-1 (a partition of
              the search space, so no cover is enumerated twice).  Nodes are
              pruned with a fair-price (primal-dual) lower bound of the
              residual instance, computed in O(nnz).
"""

from __future__ import annotations

import heapq
import time

from ..model import SetCoverInstance, Solution, bits, make_solution
from .redundancy import prune


class ExactLimitExceeded(RuntimeError):
    pass


def astar(inst: SetCoverInstance, *, max_states: int = 2_000_000, heuristic: bool = True) -> Solution:
    t0 = time.perf_counter()
    k = inst.k
    if k == 0:
        return make_solution(inst, [], "astar", lower_bound=0.0, optimal=True)
    covering = inst.covering()
    # Renumber elements rarest-first.
    order = sorted(range(k), key=lambda e: (len(covering[e]), e))
    pos = {e: j for j, e in enumerate(order)}
    masks = []
    for m in inst.masks:
        nm = 0
        for e in bits(m):
            nm |= 1 << pos[e]
        masks.append(nm)
    cov = [sorted(covering[e], key=lambda i: inst.costs[i]) for e in order]
    minc = [inst.costs[c[0]] for c in cov]
    full = (1 << k) - 1
    costs = inst.costs

    def h(mask: int) -> float:
        if not heuristic:
            return 0.0
        best = 0.0
        rem = full & ~mask
        while rem:
            low = rem & -rem
            v = minc[low.bit_length() - 1]
            best = max(best, v)
            rem ^= low
        return best

    dist = {0: 0.0}
    parent: dict[int, tuple[int, int]] = {}
    heap = [(h(0), 0.0, 0)]
    expanded = 0
    while heap:
        f, g, mask = heapq.heappop(heap)
        if g > dist.get(mask, float("inf")):
            continue  # stale entry
        if mask == full:
            break
        expanded += 1
        rem = full & ~mask
        e = (rem & -rem).bit_length() - 1
        for t in cov[e]:
            nm = mask | masks[t]
            ng = g + costs[t]
            if ng < dist.get(nm, float("inf")):
                dist[nm] = ng
                parent[nm] = (mask, t)
                heapq.heappush(heap, (ng + h(nm), ng, nm))
                if len(dist) > max_states:
                    raise ExactLimitExceeded(f"A* exceeded {max_states} states (k={k})")
    sel = []
    cur = full
    while cur:
        prev, t = parent[cur]
        sel.append(t)
        cur = prev
    opt = dist[full]
    return make_solution(
        inst,
        sel,
        "astar",
        runtime_s=time.perf_counter() - t0,
        lower_bound=opt,
        optimal=True,
        info={"states": len(dist), "expanded": expanded},
    )


def _residual_price_bound(
    uncovered: int, alive: int, cov: list[list[int]], costs: tuple[float, ...], order: list[int]
) -> float:
    """Fair-price lower bound on the cheapest completion (inf if infeasible)."""
    paid: dict[int, float] = {}
    total = 0.0
    for e in order:
        if not (uncovered >> e) & 1:
            continue
        delta = float("inf")
        cands = [t for t in cov[e] if (alive >> t) & 1]
        if not cands:
            return float("inf")
        for t in cands:
            d = costs[t] - paid.get(t, 0.0)
            delta = min(delta, d)
        if delta > 0:
            for t in cands:
                paid[t] = paid.get(t, 0.0) + delta
            total += delta
    return total


def branch_and_bound(
    inst: SetCoverInstance,
    *,
    time_limit: float = 30.0,
    initial: Solution | None = None,
) -> Solution:
    t0 = time.perf_counter()
    k, m = inst.k, inst.m
    if k == 0:
        return make_solution(inst, [], "bnb", lower_bound=0.0, optimal=True)
    covering = inst.covering()
    costs = inst.costs
    cov = [sorted(c, key=lambda i: (costs[i], i)) for c in covering]
    order = sorted(range(k), key=lambda e: (len(covering[e]), e))
    full = inst.universe
    all_alive = (1 << m) - 1

    if initial is None:
        from .greedy import greedy

        initial = greedy(inst)
    best_sel = prune(inst, initial.selected)
    best = inst.cost_of(best_sel)
    root_lb = _residual_price_bound(full, all_alive, cov, costs, order)

    nodes = 0
    timed_out = False
    eps = 1e-9 * max(1.0, best)
    stack: list[tuple[int, float, tuple[int, ...], int]] = [(0, 0.0, (), all_alive)]
    while stack:
        if time.perf_counter() - t0 > time_limit:
            timed_out = True
            break
        covered, cost, chosen, alive = stack.pop()
        nodes += 1
        if covered == full:
            if cost < best - eps:
                best, best_sel = cost, list(chosen)
            continue
        uncovered = full & ~covered
        lb = _residual_price_bound(uncovered, alive, cov, costs, order)
        if cost + lb >= best - eps:
            continue
        # Branch on the uncovered element with the fewest available tests.
        cands = None
        for e in bits(uncovered):
            c = [t for t in cov[e] if (alive >> t) & 1]
            if cands is None or len(c) < len(cands):
                cands = c
                if len(c) <= 1:
                    break
        assert cands  # lb would have been inf otherwise
        children = []
        forbid = 0
        for t in cands:
            children.append((covered | inst.masks[t], cost + costs[t], chosen + (t,), (alive & ~forbid) & ~(1 << t)))
            forbid |= 1 << t
        stack.extend(reversed(children))  # explore cheapest test first

    return make_solution(
        inst,
        best_sel,
        "bnb",
        runtime_s=time.perf_counter() - t0,
        lower_bound=best if not timed_out else min(root_lb, best),
        optimal=not timed_out,
        info={"nodes": nodes, "timed_out": timed_out, "root_lb": root_lb},
    )

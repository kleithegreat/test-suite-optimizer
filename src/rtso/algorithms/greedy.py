"""Greedy heuristics for weighted set cover.

``greedy``           -- Chvatal's cost-effectiveness greedy with lazy evaluation:
                        repeatedly pick the test minimising
                        cost / (#newly covered changed functions).
                        H(d)-approximation, d = max |S_i| (d <= k).
``greedy_unweighted``-- ignore cost, maximise new coverage (baseline that shows
                        why costs matter).
``cheapest_first``   -- scan tests by increasing cost, keep any that adds
                        coverage (baseline).

Besides the cover, ``greedy`` produces an *a-posteriori* lower bound on OPT
by dual fitting: each element ``e`` is charged the price ``p_e = c_i / g_i``
at which it was covered; scaling the prices by
``alpha = max_i sum_{e in S_i} p_e / c_i`` (which is <= H(d)) yields a
feasible solution of the LP dual, so ``cost / alpha <= LP <= OPT``.
"""

from __future__ import annotations

import heapq
import time

from ..model import SetCoverInstance, Solution, bits, harmonic, make_solution, popcount


def _dual_fit_bound(inst: SetCoverInstance, prices: list[float]) -> tuple[float, float]:
    """Return (alpha, lower bound) from greedy prices via dual fitting."""
    alpha = 0.0
    for c, m in zip(inst.costs, inst.masks):
        if not m:
            continue
        s = sum(prices[e] for e in bits(m))
        if c > 0:
            alpha = max(alpha, s / c)
        elif s > 1e-12:  # cannot happen: zero-cost tests are bought first
            return float("inf"), 0.0
    total = sum(prices)
    if alpha <= 0:
        return 1.0, total
    return alpha, total / alpha


def greedy(inst: SetCoverInstance, *, lazy: bool = True) -> Solution:
    """Cost-effectiveness greedy.

    Lazy evaluation: the ratio ``c_i / gain_i`` of a test can only increase as
    more elements become covered (gains shrink), so a stale heap key is a
    valid *lower* bound on the current ratio.  When the popped test's
    recomputed ratio is still no larger than the next key, it is the true
    minimum and can be selected without re-scoring the others.

    Ties are broken by larger gain, then smaller index (deterministic).
    """
    t0 = time.perf_counter()
    universe = inst.universe
    covered = 0
    selected: list[int] = []
    prices = [0.0] * inst.k
    evaluations = 0

    def key(i: int, gain: int) -> tuple[float, int, int]:
        return (inst.costs[i] / gain, -gain, i)

    if lazy:
        heap = [key(i, popcount(m)) for i, m in enumerate(inst.masks) if m]
        heapq.heapify(heap)
        while covered != universe:
            _, _, i = heapq.heappop(heap)
            new = inst.masks[i] & ~covered
            gain = popcount(new)
            evaluations += 1
            if gain == 0:
                continue
            k = key(i, gain)
            if heap and k > heap[0]:
                heapq.heappush(heap, k)  # stale: re-insert with true key
                continue
            selected.append(i)
            price = inst.costs[i] / gain
            for e in bits(new):
                prices[e] = price
            covered |= new
    else:
        remaining = [i for i, m in enumerate(inst.masks) if m]
        while covered != universe:
            best = None
            for i in remaining:
                gain = popcount(inst.masks[i] & ~covered)
                evaluations += 1
                if gain and (best is None or key(i, gain) < best[0]):
                    best = (key(i, gain), i)
            assert best is not None
            i = best[1]
            new = inst.masks[i] & ~covered
            price = inst.costs[i] / popcount(new)
            for e in bits(new):
                prices[e] = price
            covered |= new
            selected.append(i)
            remaining.remove(i)

    alpha, lb = _dual_fit_bound(inst, prices)
    return make_solution(
        inst,
        selected,
        "greedy" if lazy else "greedy-eager",
        runtime_s=time.perf_counter() - t0,
        lower_bound=lb,
        info={
            "order": selected,
            "evaluations": evaluations,
            "dual_fit_alpha": alpha,
            "guarantee": harmonic(inst.max_set_size()),
        },
    )


def greedy_unweighted(inst: SetCoverInstance) -> Solution:
    """Pick the test covering the most uncovered elements (ignores cost)."""
    t0 = time.perf_counter()
    covered, selected = 0, []
    remaining = [i for i, m in enumerate(inst.masks) if m]
    while covered != inst.universe:
        i = max(remaining, key=lambda j: (popcount(inst.masks[j] & ~covered), -inst.costs[j], -j))
        covered |= inst.masks[i]
        selected.append(i)
        remaining.remove(i)
    return make_solution(inst, selected, "greedy-unweighted", runtime_s=time.perf_counter() - t0)


def cheapest_first(inst: SetCoverInstance) -> Solution:
    """Scan tests by increasing cost; keep each one that adds new coverage."""
    t0 = time.perf_counter()
    covered, selected = 0, []
    for i in sorted(range(inst.m), key=lambda j: (inst.costs[j], j)):
        if inst.masks[i] & ~covered:
            selected.append(i)
            covered |= inst.masks[i]
            if covered == inst.universe:
                break
    return make_solution(inst, selected, "cheapest-first", runtime_s=time.perf_counter() - t0)

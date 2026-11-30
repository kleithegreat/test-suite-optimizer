"""Non-optimizing baselines that practitioners actually use.

``retest_all`` -- run the whole suite (what CI does by default).
``safe``       -- run every test that touches any changed function: the
                  classic "modification-traversing" regression test selection
                  (what tools such as pytest-testmon / Ekstazi do).  It is a
                  cover, but makes no attempt to remove redundancy.
``random_cover`` -- add relevant tests in random order until covered, then
                  prune; shows what "any minimal cover" costs on average.
"""

from __future__ import annotations

import random
import time

from ..model import SetCoverInstance, Solution, make_solution
from .redundancy import prune


def retest_all(inst: SetCoverInstance) -> Solution:
    return make_solution(inst, range(inst.m), "retest-all")


def safe(inst: SetCoverInstance) -> Solution:
    t0 = time.perf_counter()
    sel = [i for i, m in enumerate(inst.masks) if m]
    return make_solution(inst, sel, "safe", runtime_s=time.perf_counter() - t0)


def random_cover(inst: SetCoverInstance, *, seed: int = 0) -> Solution:
    t0 = time.perf_counter()
    rng = random.Random(seed)
    order = [i for i, m in enumerate(inst.masks) if m]
    rng.shuffle(order)
    covered, sel = 0, []
    for i in order:
        if inst.masks[i] & ~covered:
            sel.append(i)
            covered |= inst.masks[i]
        if covered == inst.universe:
            break
    sel = prune(inst, sel)
    return make_solution(inst, sel, "random", runtime_s=time.perf_counter() - t0)

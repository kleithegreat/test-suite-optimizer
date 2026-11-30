import itertools

from hypothesis import strategies as st

from rtso.model import SetCoverInstance


@st.composite
def instances(draw, max_tests=9, max_elements=8, zero_costs=True):
    """Random small weighted set-cover instances (always feasible)."""
    k = draw(st.integers(1, max_elements))
    m = draw(st.integers(1, max_tests))
    sets = [draw(st.sets(st.integers(0, k - 1), max_size=k)) for _ in range(m)]
    covered = set().union(*sets)
    for e in range(k):  # make feasible
        if e not in covered:
            sets[draw(st.integers(0, m - 1))].add(e)
    lo = 0.0 if zero_costs else 0.01
    costs = [draw(st.one_of(st.just(1.0), st.floats(lo, 50.0, allow_nan=False))) for _ in range(m)]
    return SetCoverInstance.from_sets(sets, costs, k)


def brute_force_opt(inst: SetCoverInstance) -> float:
    best = float("inf")
    for r in range(inst.m + 1):
        for combo in itertools.combinations(range(inst.m), r):
            if inst.is_cover(combo):
                best = min(best, inst.cost_of(combo))
    return best

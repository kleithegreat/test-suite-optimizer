import math

from hypothesis import given, settings
from hypothesis import strategies as st

from rtso.algorithms import budgeted as B
from rtso.model import popcount

from .conftest import instances


@settings(max_examples=60, deadline=None)
@given(instances(zero_costs=False), st.floats(0.5, 60))
def test_budget_algorithms(inst, budget):
    opt = B.budget_ilp(inst, budget)
    g = B.budget_greedy(inst, budget)
    e = B.budget_enum(inst, budget, seed_size=3)
    for s in (opt, g, e):
        assert s.cost <= budget + 1e-9
        assert s.info["covered"] == popcount(inst.covered_by(s.selected))
    best = opt.info["covered"]
    assert g.info["covered"] <= best and e.info["covered"] <= best
    assert g.info["covered"] >= (1 - 1 / math.e) / 2 * best - 1e-9
    assert e.info["covered"] >= (1 - 1 / math.e) * best - 1e-9


def test_greedy_curve_monotone():
    from rtso import generators as G

    inst = G.uniform(30, 20, 0.2, seed=0)
    pts = B.greedy_curve(inst)
    assert pts[-1][1] == inst.k
    assert all(a[0] <= b[0] and a[1] < b[1] for a, b in zip(pts, pts[1:]))
    front = B.pareto_frontier(inst, [1, 5, 20], method="ilp")
    assert [c for _, c, _ in front] == sorted(c for _, c, _ in front)

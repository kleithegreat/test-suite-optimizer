import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from rtso import algorithms as A
from rtso import generators as G
from rtso.algorithms.redundancy import prune
from rtso.model import SetCoverInstance, bits, harmonic

from .conftest import brute_force_opt, instances

TOL = 1e-6


@settings(max_examples=150, deadline=None)
@given(instances())
def test_every_algorithm_is_feasible(inst):
    for name in A.ALGORITHMS:
        sol = A.run(name, inst)
        assert inst.is_cover(sol.selected), name
        assert math.isclose(sol.cost, inst.cost_of(sol.selected))


@settings(max_examples=150, deadline=None)
@given(instances())
def test_exact_algorithms_match_brute_force(inst):
    opt = brute_force_opt(inst)
    for name in ("astar", "bnb", "ilp"):
        sol = A.run(name, inst)
        assert sol.optimal, name
        assert sol.cost == pytest.approx(opt, abs=TOL), name
    assert A.astar(inst, heuristic=False).cost == pytest.approx(opt, abs=TOL)


@settings(max_examples=150, deadline=None)
@given(instances())
def test_approximation_guarantees_and_lower_bounds(inst):
    opt = brute_force_opt(inst)
    f, d = inst.frequency(), inst.max_set_size()
    g = A.greedy(inst)
    assert g.cost <= harmonic(d) * opt + TOL
    assert g.lower_bound <= opt + TOL  # dual fitting is a valid bound
    assert g.info["dual_fit_alpha"] <= harmonic(d) + TOL
    assert A.greedy(inst, lazy=False).cost == pytest.approx(g.cost)  # lazy == eager
    pd = A.primal_dual(inst)
    assert pd.cost <= f * opt + TOL
    assert pd.lower_bound <= opt + TOL
    lp = A.lp_round(inst)
    assert lp.lower_bound <= opt + TOL
    assert lp.cost <= f * lp.lower_bound + TOL
    ls = A.local_search(inst)
    assert ls.cost <= g.cost + TOL


@settings(max_examples=100, deadline=None)
@given(instances())
def test_prune_gives_minimal_cover(inst):
    sel = prune(inst, range(inst.m))
    assert inst.is_cover(sel)
    for i in sel:  # minimality: no single test can be removed
        assert not inst.is_cover([j for j in sel if j != i])


@settings(max_examples=100, deadline=None)
@given(instances())
def test_primal_dual_prices_are_fair(inst):
    p = A.primal_dual(inst).info["prices"]
    for c, m in zip(inst.costs, inst.masks):
        assert sum(p[e] for e in bits(m)) <= c + 1e-9


def test_greedy_trap_is_tight():
    for n in (5, 20, 50):
        inst = G.greedy_trap(n, eps=1e-6)
        g = A.greedy(inst)
        assert g.cost == pytest.approx(harmonic(n))
        assert A.astar(inst).cost == pytest.approx(1 + 1e-6)


def test_primal_dual_trap_is_tight():
    for n, f in ((3, 2), (4, 3), (3, 4)):
        inst = G.primal_dual_trap(n, f)
        assert A.primal_dual(inst).cost == pytest.approx(f * n)
        assert A.ilp(inst).cost == pytest.approx(n)


def test_reverse_delete_trap():
    inst = G.reverse_delete_trap(10)
    assert A.reverse_delete(inst).cost == 10
    assert A.ilp(inst).cost == 2


def test_lp_rounding_is_f_approx_on_frequency_instances():
    for seed in range(5):
        inst = G.frequency(40, 30, 3, seed=seed)
        lp = A.lp_round(inst)
        assert lp.cost <= 3 * lp.lower_bound + 1e-6


def test_bnb_time_limit_returns_feasible():
    inst = G.uniform(120, 60, 0.08, seed=3)
    sol = A.branch_and_bound(inst, time_limit=0.05)
    assert inst.is_cover(sol.selected)
    assert sol.lower_bound <= sol.cost + 1e-9


def test_astar_state_limit():
    inst = G.uniform(60, 40, 0.1, seed=1)
    with pytest.raises(A.ExactLimitExceeded):
        A.astar(inst, max_states=50)


def test_zero_cost_tests_are_free():
    inst = SetCoverInstance.from_sets([{0, 1}, {1, 2}, {0, 1, 2}], [0.0, 0.0, 5.0])
    for name in ("greedy", "primal-dual", "astar", "bnb", "ilp", "local-search"):
        assert A.run(name, inst).cost == 0.0, name


def test_registry_unknown():
    with pytest.raises(KeyError):
        A.get("nope")


@settings(max_examples=80, deadline=None)
@given(instances(), st.integers(1, 3))
def test_multicover(inst, r):
    from rtso.algorithms.multicover import greedy_multicover, ilp_multicover, is_multicover

    g, x = greedy_multicover(inst, r), ilp_multicover(inst, r)
    assert is_multicover(inst, g.selected, r) and is_multicover(inst, x.selected, r)
    assert x.cost <= g.cost + TOL
    if r == 1:
        assert x.cost == pytest.approx(brute_force_opt(inst), abs=TOL)

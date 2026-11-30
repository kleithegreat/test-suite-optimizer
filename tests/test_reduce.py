import pytest
from hypothesis import given, settings

from rtso import algorithms as A
from rtso import generators as G
from rtso.model import SetCoverInstance
from rtso.optimize import solve_instance
from rtso.reduce import components, reduce_instance

from .conftest import brute_force_opt, instances


@settings(max_examples=200, deadline=None)
@given(instances())
def test_kernel_plus_exact_is_optimal(inst):
    opt = brute_force_opt(inst)
    for decompose in (True, False):
        sel, lb, optimal, _ = solve_instance(inst, "astar", decompose=decompose)
        assert inst.is_cover(sel)
        assert inst.cost_of(sel) == pytest.approx(opt, abs=1e-6)
        assert optimal and lb == pytest.approx(opt, abs=1e-6)


@settings(max_examples=100, deadline=None)
@given(instances())
def test_pipeline_with_heuristics_is_feasible_and_certified(inst):
    opt = brute_force_opt(inst)
    for name in ("greedy", "primal-dual", "reverse-delete", "lp-round"):
        sel, lb, _, _ = solve_instance(inst, name)
        assert inst.is_cover(sel)
        assert lb is None or lb <= opt + 1e-6


def test_essential_and_dominated_rules():
    # t0 is the only test covering e0 (essential); t2 is dominated by t1.
    inst = SetCoverInstance.from_sets([{0}, {1, 2}, {1}, {2, 3}], [5, 1, 3, 1])
    k = reduce_instance(inst)
    assert 0 in k.forced
    assert k.stats["R2"] >= 1
    assert 2 not in k.tests


def test_dominated_element_rule():
    # every test covering e0 also covers e1 -> e1 can be dropped
    inst = SetCoverInstance.from_sets([{0, 1}, {0, 1, 2}, {1, 2}], [1, 1, 1])
    k = reduce_instance(inst, rules="4")
    assert k.stats["R4"] >= 1


def test_identical_tests_keep_one():
    inst = SetCoverInstance.from_sets([{0, 1}, {0, 1}, {1}], [2, 2, 2])
    k = reduce_instance(inst, rules="3")
    assert k.tests == [0]


def test_components_split():
    inst = SetCoverInstance.from_sets([{0, 1}, {1}, {2, 3}, {3}, {4}], [1] * 5)
    parts = sorted((sorted(t), sorted(e)) for t, e in components(inst))
    assert parts == [([0, 1], [0, 1]), ([2, 3], [2, 3]), ([4], [4])]


def test_codebase_kernel_is_small():
    t = G.codebase(seed=1)
    inst = t.restrict(G.codebase_change(t, 15, seed=1))
    k = reduce_instance(inst)
    assert k.stats["kernel_tests"] < inst.m / 5
    sel, lb, optimal, _ = solve_instance(inst, "auto")
    assert optimal and inst.cost_of(sel) == pytest.approx(A.ilp(inst).cost)

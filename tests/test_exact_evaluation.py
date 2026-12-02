from itertools import combinations
from math import inf

import pytest
from bench.exact import minimum_cover_cost
from bench.experiments import synthetic_table
from bench.quality import unweighted_trap, weighted_trap

from rtso.coverage_table import CoverageTable
from rtso.unweighted_set_cover import select_unweighted_set_cover
from rtso.weighted_set_cover import select_weighted_set_cover


@pytest.mark.parametrize('seed', range(8))
def test_exact_oracle_matches_exhaustive_test_subsets(seed):
    table = synthetic_table(8, 5, 3, 1, seed)
    best_cost = inf
    best_count = inf

    for count in range(9):

        for indices in combinations(range(8), count):
            covered = set().union(*(table.coverage[index] for index in indices))

            if covered >= table.functions:
                best_cost = min(best_cost, sum(table.costs[index] for index in indices))
                best_count = min(best_count, count)
    assert minimum_cover_cost(table, table.functions) == pytest.approx(best_cost)
    assert minimum_cover_cost(table, table.functions, count_tests=True) == best_count


def test_exact_empty_missing_free_and_size_limit():
    table = CoverageTable.from_mapping({'free': {'f'}, 'paid': {'g'}}, {'free': 0, 'paid': 3})
    assert minimum_cover_cost(table, []) == 0
    assert minimum_cover_cost(table, {'f'}) == 0
    assert minimum_cover_cost(table, {'f', 'g'}) == 3
    assert minimum_cover_cost(table, {'missing'}) == inf

    with pytest.raises(ValueError, match='16 target'):
        minimum_cover_cost(table, [f'f{index}' for index in range(17)])


def test_constructed_cases_have_expected_greedy_behavior():
    table = weighted_trap(8)
    selected = select_weighted_set_cover(table, table.functions)
    assert len(selected.selected_tests) == 8
    assert 'broad' not in selected.selected_tests
    assert minimum_cover_cost(table, table.functions) == pytest.approx(1.001)
    table = unweighted_trap(64)
    assert select_unweighted_set_cover(table, table.functions).selected_tests == ('broad',)
    assert minimum_cover_cost(table, table.functions) == 4
    assert minimum_cover_cost(table, table.functions, count_tests=True) == 1

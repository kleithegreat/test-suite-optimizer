import random

from bench.exact import minimum_cover_cost

from rtso.coverage_table import CoverageTable
from rtso.reverse_delete import select_reverse_delete


def test_removes_expensive_redundancy_and_reports_missing_targets():
    table = CoverageTable.from_mapping(
        {'broad': {'f', 'g'}, 'f': {'f'}, 'g': {'g'}, 'unrelated': {'h'}},
        {'broad': 10, 'f': 1, 'g': 1, 'unrelated': 0},
    )
    result = select_reverse_delete(table, iter(['f', 'g', 'missing']))
    assert result.selected_tests == ('f', 'g')
    assert result.uncovered_functions == {'missing'}
    assert select_reverse_delete(table, []).selected_tests == ()
    assert select_reverse_delete(CoverageTable.from_mapping({}, {}), {'missing'}).uncovered_functions == {'missing'}


def test_zero_cost_and_ties_are_deterministic():
    table = CoverageTable.from_mapping({'a': {'f'}, 'b': {'f'}, 'c': {'f'}}, {'a': 0, 'b': 0, 'c': 1})
    assert select_reverse_delete(table, {'f'}).selected_tests == ('b',)


def test_retained_tests_have_private_targets_on_seeded_tables():
    for seed in range(30):
        rng = random.Random(seed)
        coverage = {f't{i}': {f'f{j}' for j in range(8) if rng.random() < 0.3} for i in range(12)}
        table = CoverageTable.from_mapping(coverage, {name: rng.randrange(5) for name in coverage})
        targets = {'f0', 'f1', 'f2', 'f3', 'absent'}
        result = select_reverse_delete(table, targets)
        covered = set().union(*(coverage[test] & targets for test in result.selected_tests))
        assert covered == targets & table.functions
        assert result.uncovered_functions == targets - table.functions

        for test in result.selected_tests:
            others = set().union(*(coverage[other] & targets for other in result.selected_tests if other != test))
            assert covered - others


def test_inclusion_minimal_can_be_far_from_minimum_cost():
    coverage = {'broad': {f'f{i}' for i in range(8)}}
    coverage.update({f'single{i}': {f'f{i}'} for i in range(8)})
    costs = dict.fromkeys(coverage, 1.0)
    costs['broad'] = 1.01
    table = CoverageTable.from_mapping(coverage, costs)
    result = select_reverse_delete(table, table.functions)
    assert len(result.selected_tests) == 8
    assert minimum_cover_cost(table, table.functions) == 1.01


def test_report_example_retains_more_expensive_pair():
    table = CoverageTable.from_mapping(
        {'A': {'f', 'g'}, 'B': {'g', 'h'}, 'C': {'f', 'g', 'h'}},
        {'A': 2, 'B': 2, 'C': 3},
    )
    assert select_reverse_delete(table, table.functions).selected_tests == ('A', 'B')
    assert minimum_cover_cost(table, table.functions) == 3

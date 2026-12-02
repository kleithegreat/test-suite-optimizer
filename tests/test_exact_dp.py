import json
from itertools import combinations

import pytest
from bench.experiments import synthetic_table

from rtso.benchmark import benchmark_strategies
from rtso.cli import main
from rtso.coverage_table import CoverageTable
from rtso.exact_dp import ExactTargetLimit, select_exact_dp
from rtso.files import save_coverage_json


@pytest.mark.parametrize('seed', range(8))
def test_reconstructed_selection_matches_exhaustive_optimum(seed):
    table = synthetic_table(8, 5, 3, 1, seed)
    targets = set(sorted(table.functions)[:3])
    result = select_exact_dp(table, iter(targets | {'missing'}))
    selected = set(result.selected_tests)
    assert len(selected) == len(result.selected_tests)
    assert result.uncovered_functions == {'missing'}
    covered = set().union(*(coverage for test, coverage in zip(table.tests, table.coverage) if test in selected))
    assert covered >= targets
    actual = sum(cost for test, cost in zip(table.tests, table.costs) if test in selected)
    feasible = []

    for count in range(9):

        for indices in combinations(range(8), count):

            if set().union(*(table.coverage[index] for index in indices)) >= targets:
                feasible.append(sum(table.costs[index] for index in indices))
    assert actual == pytest.approx(min(feasible))


def test_free_tests_empty_targets_and_deterministic_ties():
    table = CoverageTable.from_mapping({'b': {'f'}, 'a': {'f'}, 'c': {'g'}}, {'a': 0, 'b': 0, 'c': 1})
    assert select_exact_dp(table, {'f', 'g'}).selected_tests == ('a', 'c')
    assert select_exact_dp(table, []).selected_tests == ()
    result = select_exact_dp(table, {'missing'})
    assert result.selected_tests == ()
    assert result.uncovered_functions == {'missing'}


def test_limit_boundary_and_benchmark_skip(tmp_path, capsys):
    targets = {f'f{i}' for i in range(17)}
    table = CoverageTable.from_mapping({'all': targets}, {'all': 1})
    assert select_exact_dp(table, sorted(targets)[:16]).selected_tests == ('all',)

    with pytest.raises(ExactTargetLimit, match='16 requested targets; received 17'):
        select_exact_dp(table, targets)
    report = benchmark_strategies(table, targets, repeat=1)
    row = next(row for row in report['results'] if row['algorithm'] == 'exact_dp')
    assert report['complete']
    assert row['status'] == 'skipped'
    assert row['selected_recorded_time'] is None
    assert row['selection_time_median'] is None
    assert row['selected_tests'] is None
    path = tmp_path / 'coverage.json'
    save_coverage_json(table, path)
    assert main(['benchmark', '-c', str(path), '--repeat', '1']) == 0
    assert 'skipped: exact_dp supports at most 16' in capsys.readouterr().out
    assert main(['select', '-c', str(path), '--changed', 'f0', '--strategy', 'exact_dp', '--json']) == 0
    assert json.loads(capsys.readouterr().out)['selected_tests'] == ['all']


def test_completed_benchmark_includes_dp_time_and_actual_selection():
    table = CoverageTable.from_mapping({'broad': {'f', 'g'}, 'f': {'f'}, 'g': {'g'}},
                                       {'broad': 3, 'f': 1, 'g': 1})
    rows = benchmark_strategies(table, {'f', 'g'}, repeat=2)['results']
    exact = next(row for row in rows if row['algorithm'] == 'exact_dp')
    assert exact['status'] == 'completed'
    assert exact['selected_tests'] == ['f', 'g']
    assert exact['selected_recorded_time'] == 2
    assert exact['selection_time_median'] >= 0
    assert exact['estimated_selected_time_with_overhead'] >= 2

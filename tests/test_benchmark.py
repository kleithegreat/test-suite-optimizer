import json

import pytest

from rtso.benchmark import benchmark_strategies
from rtso.cli import main
from rtso.coverage_table import CoverageTable
from rtso.files import save_coverage_json
from rtso.selection_result import SelectionResult
from rtso.strategies import STRATEGIES


def test_benchmark_runs_registered_strategy_through_cli(tmp_path, capsys, monkeypatch):
    table = CoverageTable.from_mapping({'fast': {'f'}, 'slow': {'f'}}, {'fast': 1, 'slow': 9})
    path = tmp_path / 'coverage.json'
    save_coverage_json(table, path)
    calls = []

    def select_slow_test(table, targets):
        calls.append(frozenset(targets))
        return SelectionResult(('slow',), frozenset())

    monkeypatch.setitem(STRATEGIES, 'custom', select_slow_test)
    assert main(['benchmark', '-c', str(path), '--repeat', '3', '--json']) == 0
    report = json.loads(capsys.readouterr().out)
    rows = {row['algorithm']: row for row in report['results']}
    assert list(rows) == list(STRATEGIES)
    assert calls == [frozenset({'f'})] * 3
    assert rows['run_all']['selected_tests'] == ['fast', 'slow']
    assert rows['run_all']['recorded_time_saved_percent'] == 0
    assert rows['weighted_set_cover']['selected_recorded_time'] == 1
    assert rows['custom']['selected_recorded_time'] == 9
    assert rows['custom']['recorded_time_saved_percent'] == 10


def test_benchmark_materializes_targets_for_every_strategy():
    table = CoverageTable.from_mapping({'a': {'f'}}, {'a': 1})
    report = benchmark_strategies(table, iter(['f', 'missing']), repeat=2)
    assert not report['complete']

    for row in report['results']:
        assert row['target_function_count'] == 2
        assert row['uncovered_functions'] == ['missing']


def test_all_baseline_keeps_tests_for_empty_targets():
    table = CoverageTable.from_mapping({'a': {'f'}}, {'a': 1})
    rows = benchmark_strategies(table, [], repeat=1)['results']
    assert rows[0]['selected_tests'] == ['a']
    assert rows[1]['selected_tests'] == []


def test_benchmark_computes_actual_coverage(monkeypatch):
    table = CoverageTable.from_mapping({'a': {'f'}}, {'a': 1})
    monkeypatch.setitem(STRATEGIES, 'empty', lambda table, targets: SelectionResult((), frozenset()))
    report = benchmark_strategies(table, {'f'}, repeat=1)
    assert not report['complete']
    assert report['results'][-1]['uncovered_functions'] == ['f']


@pytest.mark.parametrize('ids, message', [(('missing',), 'unknown test IDs'), (('a', 'a'), 'duplicate test IDs')])
def test_benchmark_rejects_invalid_selection(monkeypatch, ids, message):
    table = CoverageTable.from_mapping({'a': {'f'}}, {'a': 1})
    monkeypatch.setitem(STRATEGIES, 'invalid', lambda table, targets: SelectionResult(ids, frozenset()))

    with pytest.raises(ValueError, match=message):
        benchmark_strategies(table, {'f'}, repeat=1)

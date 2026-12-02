from collections import Counter
from types import SimpleNamespace

import pytest
from bench import experiments
from bench.experiments import measure_strategies, synthetic_table

from rtso.coverage_table import CoverageTable
from rtso.strategies import STRATEGIES


def test_synthetic_coverage_is_paired_across_runtime_spreads():
    equal = synthetic_table(30, 10, 4, 0, 7)
    skewed = synthetic_table(30, 10, 4, 2, 7)
    assert equal.tests == skewed.tests
    assert equal.coverage == skewed.coverage
    assert set(equal.costs) == {1}
    assert skewed.costs != equal.costs
    frequencies = Counter(function for coverage in equal.coverage for function in coverage)
    assert len(frequencies) == 10
    assert set(frequencies.values()) == {4}
    assert skewed == synthetic_table(30, 10, 4, 2, 7)


def test_experiment_rows_include_every_strategy_and_parameters():
    table = synthetic_table(30, 10, 4, 1, 0)
    rows = measure_strategies(table, table.functions, seed=0)
    assert [row['algorithm'] for row in rows] == list(STRATEGIES)
    assert all(row['seed'] == 0 and row['complete'] for row in rows)
    assert all(row['covered_target_count'] == 10 for row in rows)


def test_experiment_rejects_uncovered_targets():
    with pytest.raises(ValueError, match='uncovered targets'):
        measure_strategies(synthetic_table(30, 10, 4, 1, 0), {'unknown'})


def test_actual_runs_use_targets_and_balance_order(monkeypatch, tmp_path):
    table = CoverageTable(
        tests=('affected', 'unrelated'), costs=(1.0, 1.0),
        coverage=(frozenset({'changed'}), frozenset({'other'})),
    )
    commands = []

    def run(command, **kwargs):
        commands.append(command)

        return SimpleNamespace(returncode=0, stdout='', stderr='')

    monkeypatch.setattr(experiments, 'RESULTS', tmp_path)
    monkeypatch.setattr(experiments.subprocess, 'run', run)
    rows = experiments.measure_actual_runs(
        tmp_path, table, {'changed'}, repeat_count=2 * len(STRATEGIES), scenario='small',
    )
    names = list(STRATEGIES)
    assert len(rows) == 2 * len(names) ** 2

    for position in range(len(names)):
        assert Counter(row['algorithm'] for row in rows[position::len(names)]) == dict.fromkeys(names, 2)

    for row, command in zip(rows, commands):
        assert command[-1] == ('tests' if row['algorithm'] == 'run_all' else 'affected')
        assert row['selected_test_count'] == (2 if row['algorithm'] == 'run_all' else 1)
    assert len(list((tmp_path / 'logs' / 'small').glob('*.txt'))) == len(rows)


def test_actual_runs_record_dp_skip_without_running_it(monkeypatch, tmp_path):
    table = CoverageTable.from_mapping({'all': {f'f{i}' for i in range(17)}}, {'all': 1})
    calls = []

    def run(command, **kwargs):
        calls.append(command)

        return SimpleNamespace(returncode=0, stdout='', stderr='')

    monkeypatch.setattr(experiments, 'RESULTS', tmp_path)
    monkeypatch.setattr(experiments.subprocess, 'run', run)
    rows = experiments.measure_actual_runs(tmp_path, table, repeat_count=1)
    assert len(calls) == len(STRATEGIES) - 1
    exact = next(row for row in rows if row['algorithm'] == 'exact_dp')
    assert exact['status'] == 'skipped'
    assert exact['wall_time'] is None
    assert exact['exit_code'] is None

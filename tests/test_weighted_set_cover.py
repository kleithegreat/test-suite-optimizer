import pytest

from rtso.benchmark import benchmark_selection
from rtso.coverage_table import CoverageTable
from rtso.weighted_set_cover import select_weighted_set_cover


def test_weighted_set_cover_recomputes_remaining_coverage():
    table = CoverageTable.from_mapping(
        {'a': {'f', 'g'}, 'b': {'f', 'h'}, 'c': {'h'}, 'slow': {'f', 'g', 'h'}},
        {'a': 1, 'b': 1.5, 'c': 1, 'slow': 20},
    )
    result = select_weighted_set_cover(table, {'f', 'g', 'h'})
    assert result.selected_tests == ('a', 'c')
    assert not result.uncovered_functions


def test_selection_only_covers_requested_targets():
    table = CoverageTable.from_mapping({'a': {'f'}, 'b': {'g'}}, {'a': 1, 'b': 2})
    assert select_weighted_set_cover(table, {'g'}).selected_tests == ('b',)
    assert select_weighted_set_cover(table, set()).selected_tests == ()
    result = select_weighted_set_cover(table, {'f', 'unknown'})
    assert result.selected_tests == ('a',)
    assert result.uncovered_functions == {'unknown'}


def test_zero_cost_and_deterministic_ties():
    table = CoverageTable(
        ('z', 'a', 'free', 'irrelevant'), (1, 1, 0, 0),
        (frozenset({'f'}), frozenset({'f'}), frozenset({'g'}), frozenset()),
    )
    assert select_weighted_set_cover(table, {'f', 'g'}).selected_tests == ('free', 'a')


def test_empty_table_reports_missing_targets():
    result = select_weighted_set_cover(CoverageTable.from_mapping({}, {}), {'f'})
    assert result.selected_tests == ()
    assert result.uncovered_functions == {'f'}


def test_benchmark_reports_costs_and_gaps():
    table = CoverageTable.from_mapping({'fast': {'f'}, 'slow': {'f', 'g'}}, {'fast': 1, 'slow': 9})
    report = benchmark_selection(table, iter(['f', 'unknown']), repeat=3)
    assert report['selected_tests'] == ['fast']
    assert report['full_recorded_time'] == 10
    assert report['selected_recorded_time'] == 1
    assert report['recorded_time_saved_percent'] == 90
    assert report['covered_target_count'] == 1
    assert report['target_function_count'] == 2
    assert report['uncovered_functions'] == ['unknown']
    assert not report['complete']
    assert report['selection_time_median'] >= 0
    assert report['estimated_selected_time_with_overhead'] == 1 + report['selection_time_median']


def test_benchmark_zero_runtime():
    report = benchmark_selection(CoverageTable.from_mapping({}, {}), set(), repeat=1)
    assert report['complete']
    assert report['selected_test_count'] == 0
    assert report['recorded_time_saved_percent'] is None


@pytest.mark.parametrize('repeat', [0, -1])
def test_benchmark_rejects_invalid_repeat(repeat):
    with pytest.raises(ValueError, match='repeat must be at least 1'):
        benchmark_selection(CoverageTable.from_mapping({}, {}), set(), repeat)

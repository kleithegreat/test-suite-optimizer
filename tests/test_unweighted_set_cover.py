from rtso.coverage_table import CoverageTable
from rtso.unweighted_set_cover import select_unweighted_set_cover
from rtso.weighted_set_cover import select_weighted_set_cover


def test_unweighted_prefers_more_coverage_despite_runtime():
    table = CoverageTable.from_mapping(
        {'broad': {'f', 'g'}, 'fast_f': {'f'}, 'fast_g': {'g'}},
        {'broad': 100, 'fast_f': 1, 'fast_g': 1},
    )
    result = select_unweighted_set_cover(table, {'f', 'g'})
    assert result.selected_tests == ('broad',)
    assert not result.uncovered_functions
    assert select_weighted_set_cover(table, {'f', 'g'}).selected_tests == ('fast_f', 'fast_g')


def test_unweighted_recalculates_remaining_target_coverage():
    table = CoverageTable.from_mapping(
        {'a': {'f', 'g', 'h'}, 'b': {'f', 'g'}, 'c': {'i', 'j'}, 'd': {'k', 'irrelevant'}},
        {'a': 1, 'b': 1, 'c': 1, 'd': 1},
    )
    result = select_unweighted_set_cover(table, {'f', 'g', 'h', 'i', 'j'})
    assert result.selected_tests == ('a', 'c')
    assert not result.uncovered_functions


def test_unweighted_ties_ignore_cost_and_input_order():
    table = CoverageTable(('z', 'a'), (0, 100), (frozenset({'f'}), frozenset({'f'})))
    assert select_unweighted_set_cover(table, {'f'}).selected_tests == ('a',)


def test_unweighted_reports_missing_targets_and_handles_empty_inputs():
    table = CoverageTable.from_mapping({'a': {'f'}}, {'a': 1})
    result = select_unweighted_set_cover(table, {'f', 'missing'})
    assert result.selected_tests == ('a',)
    assert result.uncovered_functions == {'missing'}
    assert select_unweighted_set_cover(table, set()).selected_tests == ()
    empty = select_unweighted_set_cover(CoverageTable.from_mapping({}, {}), {'f'})
    assert empty.selected_tests == ()
    assert empty.uncovered_functions == {'f'}

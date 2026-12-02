import json

from rtso.all_affected import select_all_affected_tests
from rtso.cli import main
from rtso.coverage_table import CoverageTable
from rtso.files import save_coverage_json


def test_all_affected_keeps_overlapping_tests_but_skips_unrelated():
    table = CoverageTable.from_mapping(
        {'broad': {'f', 'g'}, 'narrow': {'f'}, 'unrelated': {'h'}, 'empty': set()},
        {'broad': 1, 'narrow': 100, 'unrelated': 1, 'empty': 0},
    )
    result = select_all_affected_tests(table, iter(['f', 'missing']))
    assert result.selected_tests == ('broad', 'narrow')
    assert result.uncovered_functions == {'missing'}
    assert select_all_affected_tests(table, []).selected_tests == ()
    assert select_all_affected_tests(table, table.functions).selected_tests == ('broad', 'narrow', 'unrelated')


def test_all_affected_empty_table():
    result = select_all_affected_tests(CoverageTable.from_mapping({}, {}), {'missing'})
    assert result.selected_tests == ()
    assert result.uncovered_functions == {'missing'}


def test_select_all_affected_from_cli(tmp_path, capsys):
    table = CoverageTable.from_mapping({'broad': {'f', 'g'}, 'narrow': {'f'}, 'other': {'h'}},
                                       {'broad': 1, 'narrow': 2, 'other': 1})
    path = tmp_path / 'coverage.json'
    save_coverage_json(table, path)
    assert main(['select', '-c', str(path), '--changed', 'f', '--strategy', 'all_affected', '--json']) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['algorithm'] == 'all_affected'
    assert report['selected_tests'] == ['broad', 'narrow']
    assert report['complete']

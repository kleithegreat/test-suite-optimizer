import json

import pytest

from rtso.cli import main
from rtso.coverage_table import CoverageTable
from rtso.files import save_coverage_json


def test_inspect_data_and_gaps(tmp_path, capsys):
    path = tmp_path / 'coverage.json'
    save_coverage_json(CoverageTable.from_mapping({'a': {'f'}, 'b': {'g'}}, {'a': 1, 'b': 2}), path)
    assert main(['inspect', '-c', str(path), '--changed', 'f,missing', '--json']) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['test_count'] == 2
    assert report['recorded_total_time'] == 3
    assert report['uncovered_changed_functions'] == ['missing']
    assert len(report['tests']) == 2  # inspection does not select or filter tests


def test_missing_input(tmp_path, capsys):
    with pytest.raises(SystemExit) as error:
        main(['inspect', '-c', str(tmp_path / 'missing.json')])
    assert error.value.code == 1
    assert 'error:' in capsys.readouterr().err


@pytest.mark.parametrize('changed', [None, 'f', 'f,missing'])
def test_inspect_text_report(tmp_path, capsys, changed):
    path = tmp_path / 'coverage.json'
    save_coverage_json(CoverageTable.from_mapping({'a': {'f'}, 'b': set()}, {'a': 1, 'b': 2}), path)
    args = ['inspect', '-c', str(path)]
    expected = (
        'Tests: 2\n'
        'Functions: 1\n'
        'Recorded total time: 3.000000s (sum of per-test times)\n'
        '\na (1.000000s)\n  f\n'
        '\nb (2.000000s)\n'
    )
    if changed is not None:
        args += ['--changed', changed]
        expected += '\nChanged functions with no recorded coverage:\n'
        expected += '  missing\n' if 'missing' in changed else '  None\n'
    assert main(args) == 0
    assert capsys.readouterr().out == expected


def test_help_has_only_foundation_commands(capsys):
    with pytest.raises(SystemExit) as error:
        main(['--help'])
    assert error.value.code == 0
    assert '{collect,changed,inspect}' in capsys.readouterr().out

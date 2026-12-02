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


def test_help_lists_commands(capsys):
    with pytest.raises(SystemExit) as error:
        main(['--help'])
    assert error.value.code == 0
    assert '{collect,changed,inspect,select,benchmark}' in capsys.readouterr().out


@pytest.mark.parametrize('command', ['select', 'benchmark'])
def test_selection_commands(tmp_path, capsys, command):
    path = tmp_path / 'coverage.json'
    changes = tmp_path / 'changed.txt'
    changes.write_text('f\n')
    save_coverage_json(CoverageTable.from_mapping({'a': {'f'}, 'b': {'g'}}, {'a': 1, 'b': 2}), path)
    args = [command, '-c', str(path), '--json']

    def read_selection():
        report = json.loads(capsys.readouterr().out)

        if command == 'benchmark':
            assert [result['algorithm'] for result in report['results']] == [
                'run_all', 'weighted_set_cover', 'unweighted_set_cover', 'all_affected', 'reverse_delete', 'exact_dp',
            ]
            assert report['results'][0]['selected_tests'] == ['a', 'b']
            return report['results'][1]

        return report
    assert main(args) == 0
    assert read_selection()['selected_tests'] == ['a', 'b']
    assert main([*args, '--changed', str(changes)]) == 0
    assert read_selection()['selected_tests'] == ['a']
    assert main([*args, '--changed', 'missing']) == 1
    report = read_selection()
    assert report['uncovered_functions'] == ['missing']
    assert not report['complete']
    changes.write_text('')
    assert main([*args, '--changed', str(changes)]) == 0
    assert read_selection()['selected_tests'] == []


def test_select_csv_and_plain_output(tmp_path, capsys):
    coverage = tmp_path / 'coverage.csv'
    times = tmp_path / 'times.csv'
    coverage.write_text('test,function\na,f\nb,f\n')
    times.write_text('test,time\na,1\nb,2\n')
    assert main(['select', '-c', str(coverage), '--times', str(times), '--changed', 'f,missing']) == 1
    output = capsys.readouterr()
    assert output.out == 'a\n'
    assert output.err == 'No recorded coverage: missing\n'


def test_benchmark_plain_output_and_invalid_repeat(tmp_path, capsys):
    path = tmp_path / 'coverage.json'
    save_coverage_json(CoverageTable.from_mapping({'a': {'f'}}, {'a': 1}), path)
    assert main(['benchmark', '-c', str(path), '--repeat', '2']) == 0
    output = capsys.readouterr().out
    assert 'tests are not rerun' in output
    assert 'Full suite: 1 tests' in output
    assert 'run_all' in output and 'weighted_set_cover' in output
    assert 'Median selection time over 2 runs per strategy' in output
    with pytest.raises(SystemExit) as error:
        main(['benchmark', '-c', str(path), '--repeat', '0'])
    assert error.value.code == 1
    assert 'repeat must be at least 1' in capsys.readouterr().err

"""Check actual pytest collection and change detection, without a selection algorithm."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from rtso.cli import main
from rtso.files import load_coverage_json
from rtso.weighted_set_cover import select_weighted_set_cover

DEMO_PROJECT = Path(__file__).resolve().parents[1] / 'demo' / 'shopkit'
pytestmark = pytest.mark.slow


def test_collect_shopkit(tmp_path, monkeypatch):
    project = tmp_path / 'shopkit'
    shutil.copytree(DEMO_PROJECT, project, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'))
    monkeypatch.setenv('SHOPKIT_LATENCY_SCALE', '0')
    output = tmp_path / 'coverage.json'
    assert main(['collect', str(project), '-s', 'shopkit', '-o', str(output)]) == 0
    table = load_coverage_json(output)
    assert len(table.tests) == 69
    assert 'shopkit/money.py::allocate' in table.functions
    index = table.tests.index('tests/test_money.py::test_allocate_weighted')
    assert 'shopkit/money.py::allocate' in table.coverage[index]
    assert all(time > 0 for time in table.costs)


@pytest.mark.skipif(shutil.which('git') is None, reason='git not installed')
def test_collect_then_detect_change(tmp_path, capsys):
    project = tmp_path / 'project'
    project.mkdir()
    source = project / 'maths.py'
    source.write_text('def double(x):\n    return x * 2\n')
    (project / 'test_maths.py').write_text(
        'from maths import double\n\ndef test_double():\n    assert double(3) == 6\n'
    )

    def git(*args):
        subprocess.run(['git', '-C', str(project), *args], check=True, capture_output=True)

    git('init', '-q')
    git('config', 'user.email', 'test@example.com')
    git('config', 'user.name', 'Test')
    git('add', '.')
    git('commit', '-qm', 'initial')
    output = tmp_path / 'coverage.json'
    assert main(['collect', str(project), '-o', str(output)]) == 0
    assert 'maths.py::double' in load_coverage_json(output).functions

    # Change the file size too, so same-second edits invalidate cached bytecode.
    source.write_text('def double(x):\n    return x * 30\n')
    capsys.readouterr()
    assert main(['changed', '--root', str(project)]) == 0
    assert capsys.readouterr().out.strip() == 'maths.py::double'
    # A collection run that finds failures must still return pytest's failure code.
    assert main(['collect', str(project), '-o', str(output)]) == 1


def test_selected_demo_ids_run_from_project_root(tmp_path, monkeypatch):
    monkeypatch.setenv('SHOPKIT_LATENCY_SCALE', '0')
    output = tmp_path / 'coverage.json'
    assert main(['collect', str(DEMO_PROJECT), '-s', 'shopkit', '-o', str(output)]) == 0
    table = load_coverage_json(output)
    result = select_weighted_set_cover(table, {'shopkit/money.py::allocate'})
    assert result.selected_tests
    assert not result.uncovered_functions
    assert all(test.startswith('tests/') for test in result.selected_tests)
    completed = subprocess.run(
        [sys.executable, '-m', 'pytest', '-q', *result.selected_tests],
        cwd=DEMO_PROJECT, capture_output=True, text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr

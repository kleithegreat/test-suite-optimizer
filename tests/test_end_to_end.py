"""Full workflow on the bundled example project (spawns pytest subprocesses)."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from rtso.cli import main
from rtso.io import load_json

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "shopkit"

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(shutil.which("git") is None, reason="git not installed"),
]


def test_collect_change_select_run(tmp_path, capsys, monkeypatch):
    proj = tmp_path / "shopkit"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns(".pytest_cache", "__pycache__"))
    monkeypatch.setenv("SHOPKIT_LATENCY_SCALE", "0")
    git = lambda *a: subprocess.run(["git", "-C", str(proj), *a], check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    git("add", ".")
    git("commit", "-qm", "init")

    cov = tmp_path / "cov.json"
    assert main(["collect", str(proj), "-s", "shopkit", "-o", str(cov)]) == 0
    table = load_json(cov)
    assert len(table.tests) == 69
    assert "shopkit/money.py::allocate" in table.functions

    # introduce a regression in allocate() (off-by-one in the ratio total).
    # NB: dropping the remainder loop instead would NOT be caught by the
    # single cheapest covering test (its split has no remainder) -- coverage
    # of a change does not guarantee detection; see bench/mutation_study.py.
    src = (proj / "shopkit" / "money.py").read_text()
    (proj / "shopkit" / "money.py").write_text(src.replace("total = sum(ratios)", "total = sum(ratios) + 1"))
    capsys.readouterr()
    assert main(["changed", "--root", str(proj)]) == 0
    assert capsys.readouterr().out.split() == ["shopkit/money.py::allocate"]

    os.chdir(proj)
    rc = main(["select", "-c", str(cov), "--git", "HEAD", "--root", str(proj), "--json", "--run"])
    out = capsys.readouterr().out
    rep = json.loads(out[: out.rindex("}") + 1])
    assert rep["optimal"] and rep["uncovered_changed_functions"] == []
    assert len(rep["selected_tests"]) == 1
    assert rc != 0  # the selected test catches the regression

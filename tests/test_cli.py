import json

from rtso.cli import main


def test_generate_select_compare(tmp_path, capsys):
    cov, ch = tmp_path / "cov.json", tmp_path / "changed.txt"
    assert (
        main(
            [
                "generate",
                "-o",
                str(cov),
                "--changed-out",
                str(ch),
                "--unit",
                "80",
                "--integration",
                "10",
                "--e2e",
                "2",
                "--modules",
                "5",
                "--funcs",
                "10",
                "--n-changed",
                "6",
            ]
        )
        == 0
    )
    with open(ch, "a") as fh:
        fh.write("nowhere.py::ghost\n")
    assert main(["select", "-c", str(cov), "--changed", str(ch), "--explain"]) == 0
    out = capsys.readouterr().out
    assert "optimal" in out and "nowhere.py::ghost" in out
    assert main(["select", "-c", str(cov), "--changed", str(ch), "--json", "-a", "greedy"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["uncovered_changed_functions"] == ["nowhere.py::ghost"]
    assert rep["lower_bound"] <= rep["estimated_time"] + 1e-9
    assert main(["select", "-c", str(cov), "--changed", str(ch), "--budget", "1.0", "--json"]) == 0
    b = json.loads(capsys.readouterr().out)
    assert b["estimated_time"] <= 1.0 + 1e-9
    assert (
        main(["compare", "-c", str(cov), "--changed", str(ch), "--with-kernel", "--json", str(tmp_path / "r.json")])
        == 0
    )
    rows = json.loads((tmp_path / "r.json").read_text())
    assert min(r["ratio"] for r in rows) >= 1 - 1e-9
    assert main(["algorithms"]) == 0

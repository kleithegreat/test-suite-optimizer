import json

from rtso.coverage_table import CoverageTable
from rtso.files import load_changed_functions, load_coverage_csv, load_coverage_json, save_coverage_json


def test_json_roundtrip(tmp_path):
    t = CoverageTable.from_mapping({"a": {"f", "g"}, "b": set()}, {"a": 1.5, "b": 0.25})
    save_coverage_json(t, tmp_path / "c.json", meta={"x": 1})
    assert load_coverage_json(tmp_path / "c.json") == t
    assert json.loads((tmp_path / "c.json").read_text())["meta"] == {"x": 1}


def test_csv(tmp_path):
    (tmp_path / "cov.csv").write_text("test,function\na,f\na,g\nb,g\nc,\n")
    (tmp_path / "t.csv").write_text("test,time\na,1\nb,2\nc,3\nd,4\n")
    t = load_coverage_csv(tmp_path / "cov.csv", tmp_path / "t.csv")
    assert t.tests == ("a", "b", "c", "d")
    assert t.coverage[0] == {"f", "g"} and t.coverage[3] == frozenset()


def test_load_changed(tmp_path):
    (tmp_path / "ch.txt").write_text("# comment\nf\n\ng  # trailing\n")
    (tmp_path / "ch.json").write_text('["x", "y"]')
    assert load_changed_functions(str(tmp_path / "ch.txt")) == ["f", "g"]
    assert load_changed_functions(str(tmp_path / "ch.json")) == ["x", "y"]
    assert load_changed_functions("a, b,") == ["a", "b"]

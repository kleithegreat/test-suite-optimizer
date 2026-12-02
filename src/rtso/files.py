"""Reading and writing coverage tables and change lists.

Native JSON format (what ``rtso collect`` writes)::

    {
      "tests": {
        "tests/test_x.py::test_a": {"time": 0.12, "covers": ["pkg/mod.py::f", ...]},
        ...
      }
    }

CSV format (two files):

* coverage CSV with header ``test,function`` -- one row per (test, function)
  pair (a test that covers nothing may appear with an empty function);
* times CSV with header ``test,time``.

Changed functions: a text file with one function per line (``#`` comments
allowed), a JSON list, or a comma-separated string.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .coverage_table import CoverageTable


def load_coverage_json(path: str | Path) -> CoverageTable:
    data = json.loads(Path(path).read_text())
    tests = data["tests"] if "tests" in data else data
    cov = {t: v.get("covers", []) for t, v in tests.items()}
    times = {t: float(v["time"]) for t, v in tests.items()}

    return CoverageTable.from_mapping(cov, times)


def save_coverage_json(table: CoverageTable, path: str | Path, meta: dict | None = None) -> None:
    out = {
        "tests": {t: {"time": c, "covers": sorted(cov)} for t, c, cov in zip(table.tests, table.costs, table.coverage)}
    }

    if meta:
        out["meta"] = meta
    Path(path).write_text(json.dumps(out, indent=1, sort_keys=True))


def load_coverage_csv(coverage_csv: str | Path, times_csv: str | Path) -> CoverageTable:
    cov: dict[str, set[str]] = {}
    with open(coverage_csv, newline="") as fh:

        for row in csv.DictReader(fh):
            s = cov.setdefault(row["test"].strip(), set())
            fn = (row.get("function") or "").strip()

            if fn:
                s.add(fn)
    times: dict[str, float] = {}
    with open(times_csv, newline="") as fh:

        for row in csv.DictReader(fh):
            times[row["test"].strip()] = float(row["time"])

    for t in times:
        cov.setdefault(t, set())

    return CoverageTable.from_mapping(cov, times)


def load_coverage_table(path: str | Path, times: str | Path | None = None) -> CoverageTable:
    p = Path(path)

    if p.suffix.lower() == ".csv":

        if times is None:
            raise ValueError("CSV coverage requires --times CSV")

        return load_coverage_csv(p, times)

    return load_coverage_json(p)


def load_changed_functions(spec: str) -> list[str]:
    p = Path(spec)

    if p.exists():
        text = p.read_text()

        if p.suffix.lower() == ".json":

            return list(json.loads(text))
        lines = (ln.split("#", 1)[0].strip() for ln in text.splitlines())

        return [ln for ln in lines if ln]

    return [s.strip() for s in spec.split(",") if s.strip()]

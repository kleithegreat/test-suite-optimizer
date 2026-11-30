"""pytest plugin that records per-test function coverage and execution time.

Usage (what ``rtso collect`` runs for you)::

    python -m pytest -p rtso.collect.pytest_plugin \
        --rtso-out coverage.json --rtso-source mypkg

For every test item the plugin switches coverage.py's *dynamic context* to the
test's node id, so each executed line is attributed to the test that ran it,
and measures wall-clock time of the item's full protocol
(setup + call + teardown).  At the end of the session lines are folded into
functions with :class:`rtso.collect.functions.LineIndex` and the table is
written in rtso's JSON format.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

_STATE: dict = {}


def pytest_addoption(parser):
    g = parser.getgroup("rtso", "regression test suite optimizer coverage collection")
    g.addoption("--rtso-out", default=None, help="write per-test coverage JSON here")
    g.addoption(
        "--rtso-source",
        action="append",
        default=[],
        help="source directory/package to measure (repeatable)",
    )
    g.addoption("--rtso-root", default=None, help="paths in function ids are relative to this (default: rootdir)")


def pytest_configure(config):
    out = config.getoption("--rtso-out")
    if not out:
        return
    # Dynamic contexts need the tracer-based core (sys.monitoring disables
    # line events after their first hit, which would hide later tests).
    os.environ.setdefault("COVERAGE_CORE", "ctrace")
    import coverage

    root = Path(config.getoption("--rtso-root") or config.rootpath).resolve()
    sources = config.getoption("--rtso-source") or [str(root)]
    cov = coverage.Coverage(data_file=None, source=sources, branch=False, config_file=False)
    cov.start()
    _STATE.update(cov=cov, out=out, root=root, times={})


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    cov = _STATE.get("cov")
    if cov is None:
        yield
        return
    cov.switch_context(item.nodeid)
    t0 = time.perf_counter()
    yield
    _STATE["times"][item.nodeid] = _STATE["times"].get(item.nodeid, 0.0) + time.perf_counter() - t0
    cov.switch_context("")


def pytest_sessionfinish(session, exitstatus):
    cov = _STATE.pop("cov", None)
    if cov is None:
        return
    from .functions import LineIndex, function_id

    cov.stop()
    data = cov.get_data()
    root: Path = _STATE["root"]
    times: dict[str, float] = _STATE["times"]
    covers: dict[str, set[str]] = {t: set() for t in times}
    for filename in data.measured_files():
        path = Path(filename)
        try:
            rel = path.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = path.as_posix()
        try:
            index = LineIndex(path.read_text())
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue
        by_line = data.contexts_by_lineno(filename)
        for line, contexts in by_line.items():
            fn = index.executed(line)
            if fn == "<module>":
                continue
            fid = function_id(rel, fn)
            for ctx in contexts:
                if ctx in covers:
                    covers[ctx].add(fid)
    out = {
        "tests": {t: {"time": round(times[t], 6), "covers": sorted(covers[t])} for t in sorted(times)},
        "meta": {"root": str(root), "exitstatus": int(exitstatus), "collector": "rtso.collect.pytest_plugin"},
    }
    Path(_STATE["out"]).write_text(json.dumps(out, indent=1))

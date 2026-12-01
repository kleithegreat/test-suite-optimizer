"""pytest plugin that records per-test function coverage and execution time.

Usage (what ``rtso collect`` runs for you)::

    uv run python -m pytest -p rtso.collection.pytest_plugin \
        --rtso-out coverage.json --rtso-source mypkg

Saves each test's covered functions and runtime (setup, test, and teardown) to JSON.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import coverage
import pytest

from .coverage import map_tests_to_functions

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

    root = Path(config.getoption("--rtso-root") or config.rootpath).resolve()
    sources = config.getoption("--rtso-source") or [str(root)]
    # instantiates a coverage recorder
    cov = coverage.Coverage(data_file=None, source=sources, branch=False, config_file=False)
    cov.start()
    _STATE.update(cov=cov, out=out, root=root, times={})

# Runs on every test
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    cov = _STATE.get("cov")

    if cov is None: # Recording is disabled
        yield

        return
    # Set the test ID
    cov.switch_context(item.nodeid)
    t0 = time.perf_counter()
    yield
    # Store recorded time, then reset context
    _STATE["times"][item.nodeid] = _STATE["times"].get(item.nodeid, 0.0) + time.perf_counter() - t0
    cov.switch_context("")


def pytest_sessionfinish(session, exitstatus):
    cov = _STATE.pop("cov", None)

    if cov is None: # If not recording, ignore rest

        return

    # Output coverage for tests + time taken
    cov.stop()
    data = cov.get_data()
    root: Path = _STATE["root"]
    times: dict[str, float] = _STATE["times"]
    covers = map_tests_to_functions(data, root, times)
    out = {
        "tests": {t: {"time": round(times[t], 6), "covers": sorted(covers[t])} for t in sorted(times)},
        "meta": {"root": str(root), "exitstatus": int(exitstatus), "collector": "rtso.collection.pytest_plugin"},
    }
    Path(_STATE["out"]).write_text(json.dumps(out, indent=1))

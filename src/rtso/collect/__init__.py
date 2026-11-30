"""Turning a real Python project into an rtso instance.

* :mod:`rtso.collect.pytest_plugin` -- per-test coverage + timing via pytest.
* :mod:`rtso.collect.git_changes`   -- changed functions from ``git diff``.
* :mod:`rtso.collect.functions`     -- line -> function mapping (``ast``).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def collect(
    project: str | Path, out: str | Path, sources: list[str] | None = None, pytest_args: list[str] | None = None
) -> int:
    """Run the project's pytest suite with the rtso plugin; returns pytest's exit code."""
    project = Path(project).resolve()
    out = Path(out).resolve()
    src_dir = str(Path(__file__).resolve().parents[2])  # .../src containing rtso
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in [src_dir, str(project), env.get("PYTHONPATH", "")] if p)
    env.setdefault("COVERAGE_CORE", "ctrace")
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p",
        "rtso.collect.pytest_plugin",
        "--rtso-out",
        str(out),
        "--rtso-root",
        str(project),
    ]
    for s in sources or []:
        cmd += ["--rtso-source", str((project / s).resolve())]
    cmd += list(pytest_args or [])
    return subprocess.run(cmd, cwd=project, env=env).returncode

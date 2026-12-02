"""Launch a project's pytest suite with coverage and timing collection enabled."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def run_pytest_collection(
    project: str | Path, out: str | Path, sources: list[str] | None = None, pytest_args: list[str] | None = None
) -> int:
    """Run the project's pytest suite with the rtso plugin; returns pytest's exit code."""
    project = Path(project).resolve()
    out = Path(out).resolve()
    src_dir = str(Path("src").resolve())  # Run from the RTSO repository root.
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(p for p in [src_dir, str(project), env.get("PYTHONPATH", "")] if p)
    env.setdefault("COVERAGE_CORE", "ctrace")
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-q", # quiet
        "-p", # using plugin in next line
        "rtso.collection.pytest_plugin",
        "--rootdir",
        str(project),
        "--rtso-out",
        str(out),
        "--rtso-root",
        str(project),
    ]

    for s in sources or []:
        cmd += ["--rtso-source", str((project / s).resolve())]
    cmd += list(pytest_args or [])

    return subprocess.run(cmd, cwd=project, env=env).returncode

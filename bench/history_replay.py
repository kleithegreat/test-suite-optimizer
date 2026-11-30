"""Replay a real project's git history (NOT run by default -- see below).

For each of the last N commits that touch the package's Python files:
  1. check out the parent and collect per-test coverage + times (rtso collect),
  2. compute the commit's changed functions (rtso changed parent..commit),
  3. select tests with the optimizer and with the baselines,
and record suite time, "safe" time, selected time, #changed, #uncoverable and
selection overhead.

This executes the target project's test suite at many revisions, i.e. it runs
third-party code on your machine.  Review the project first, then run e.g.:

    git clone https://github.com/more-itertools/more-itertools bench/.cache/more-itertools
    nix develop -c python bench/history_replay.py bench/.cache/more-itertools more_itertools --commits 30
"""

from __future__ import annotations

import argparse
import csv
import shutil
import subprocess
import tempfile
from pathlib import Path

from rtso.collect import collect
from rtso.collect.git_changes import changed_functions
from rtso.io import load_json
from rtso.optimize import select_tests

OUT = Path(__file__).resolve().parents[1] / "results"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", type=Path)
    ap.add_argument("package", help="package directory to measure, e.g. more_itertools")
    ap.add_argument("--commits", type=int, default=30)
    ap.add_argument("--branch", default="HEAD")
    args = ap.parse_args()

    commits = git(args.repo, "log", "--first-parent", "--format=%H", args.branch, "--", f"{args.package}/*.py")
    commits = commits.split()[: args.commits]
    work = Path(tempfile.mkdtemp(prefix="rtso-replay-"))
    wt = work / "wt"
    git(args.repo, "worktree", "add", "--detach", str(wt), commits[0])
    rows = []
    try:
        for sha in commits:
            parent = git(args.repo, "rev-parse", f"{sha}^").strip()
            git(wt, "checkout", "-q", "--detach", parent)
            cov = work / f"{parent[:10]}.json"
            rc = collect(wt, cov, [args.package], ["-p", "no:cacheprovider"])
            if not cov.exists():
                print(f"{sha[:10]}: collection failed (exit {rc}), skipped")
                continue
            table = load_json(cov)
            changed = changed_functions(wt, parent, sha)
            if not changed:
                continue
            row = dict(commit=sha[:10], n_tests=len(table.tests), n_changed=len(changed))
            for algo in ("auto", "greedy", "safe"):
                r = select_tests(table, changed, algo)
                row.update(
                    {
                        f"{algo}_time": r.selected_time,
                        f"{algo}_n": len(r.selected),
                        f"{algo}_overhead_s": r.selection_overhead_s,
                    }
                )
            row.update(full_time=table.total_cost, uncoverable=len(r.uncoverable))
            rows.append(row)
            print(
                f"{sha[:10]} changed={len(changed):3d} uncoverable={row['uncoverable']:3d} "
                f"full={row['full_time']:.2f}s safe={row['safe_time']:.2f}s opt={row['auto_time']:.3f}s"
            )
    finally:
        git(args.repo, "worktree", "remove", "--force", str(wt))
        shutil.rmtree(work, ignore_errors=True)
    if rows:
        OUT.mkdir(exist_ok=True)
        with open(OUT / "history_replay.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {OUT / 'history_replay.csv'}")


if __name__ == "__main__":
    main()

"""Execute the collect, changed, and inspect commands."""

from __future__ import annotations

import json

from .collection.git_changes import find_changed_functions
from .collection.runner import run_pytest_collection
from .files import load_changed_functions, load_coverage_table
from .reports import build_coverage_report, format_coverage_report


def collect_test_data(args) -> int:
    # Keep pytest's exit code: a failed test run should not look successful.
    return run_pytest_collection(args.project, args.output, args.source)


def show_changed_functions(args) -> int:
    base, _, head = args.revs.partition("..")

    for function in find_changed_functions(args.root, base or "HEAD", head or None):
        print(function)

    return 0


def inspect_coverage(args) -> int:
    table = load_coverage_table(args.coverage, args.times)
    changed = load_changed_functions(args.changed) if args.changed is not None else None
    report = build_coverage_report(table, changed)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_coverage_report(report))

    return 0

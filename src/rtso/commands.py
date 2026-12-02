"""Execute collection, change detection, inspection, selection, and benchmarking."""

from __future__ import annotations

import json
import sys

from .benchmark import benchmark_strategies
from .collection.git_changes import find_changed_functions
from .collection.runner import run_pytest_collection
from .files import load_changed_functions, load_coverage_table
from .reports import build_coverage_report, format_coverage_report
from .strategies import STRATEGIES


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


def select_tests(args) -> int:
    table = load_coverage_table(args.coverage, args.times)
    targets = load_changed_functions(args.changed) if args.changed is not None else table.functions
    result = STRATEGIES[args.strategy](table, targets)

    if args.json:
        print(json.dumps({
            "algorithm": args.strategy,
            "selected_tests": list(result.selected_tests),
            "uncovered_functions": sorted(result.uncovered_functions),
            "complete": not result.uncovered_functions,
        }, indent=2))
    else:

        for test in result.selected_tests:
            print(test)

        for function in sorted(result.uncovered_functions):
            print(f"No recorded coverage: {function}", file=sys.stderr)

    return 1 if result.uncovered_functions else 0


def benchmark_tests(args) -> int:
    table = load_coverage_table(args.coverage, args.times)
    targets = load_changed_functions(args.changed) if args.changed is not None else table.functions
    report = benchmark_strategies(table, targets, args.repeat)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Strategy benchmark (recorded runtimes; tests are not rerun)")
        print(f"Full suite: {report['full_test_count']} tests, {report['full_recorded_time']:.6f}s recorded")
        print(f"Median selection time over {args.repeat} runs per strategy")
        name_width = max(len('Strategy'), *(len(row['algorithm']) for row in report['results']))
        print(f"{'Strategy':<{name_width}} {'Tests':>7} {'Covered':>10} {'Recorded (s)':>14} {'Saved %':>9} "
              f"{'Select (s)':>12} {'Total est (s)':>14}")

        for result in report['results']:

            if result['status'] == 'skipped':
                print(f"{result['algorithm']:<{name_width}} skipped: {result['skip_reason']}")
                continue
            saved = result['recorded_time_saved_percent']
            saved_text = 'n/a' if saved is None else f"{saved:.1f}"
            covered = f"{result['covered_target_count']}/{report['target_function_count']}"
            print(f"{result['algorithm']:<{name_width}} {result['selected_test_count']:>7} {covered:>10} "
                  f"{result['selected_recorded_time']:>14.6f} {saved_text:>9} "
                  f"{result['selection_time_median']:>12.6f} "
                  f"{result['estimated_selected_time_with_overhead']:>14.6f}")

            for function in result['uncovered_functions']:
                print(f"  {result['algorithm']}: no selected test covers {function}")

    return 0 if report['complete'] else 1

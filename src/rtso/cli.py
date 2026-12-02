"""Application entry point: parse arguments and run the requested command."""

from __future__ import annotations

import argparse

from .commands import benchmark_tests, collect_test_data, inspect_coverage, select_tests, show_changed_functions
from .strategies import STRATEGIES


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Collect regression-test data, select tests, and benchmark selection."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    collect = commands.add_parser("collect", help="run pytest and save per-test coverage and runtimes")
    collect.add_argument("project", help="directory containing the application and tests")
    collect.add_argument(
        "--source", "-s", action="append", help="source package/directory relative to project; repeatable"
    )
    collect.add_argument("--output", "-o", default="coverage.json")
    collect.set_defaults(func=collect_test_data)

    changed = commands.add_parser("changed", help="list Python functions touched by a Git diff")
    changed.add_argument("revs", nargs="?", default="HEAD", help="BASE or BASE..HEAD; default: HEAD vs working tree")
    changed.add_argument("--root", default=".", help="project root; use the same root as collect")
    changed.set_defaults(func=show_changed_functions)

    inspect = commands.add_parser("inspect", help="show recorded tests, coverage, runtimes, and optional coverage gaps")
    inspect.add_argument("--coverage", "-c", required=True, help="saved JSON or coverage CSV")
    inspect.add_argument("--times", help="runtime CSV when using coverage CSV")
    inspect.add_argument("--changed", help="function list file or comma-separated names")
    inspect.add_argument("--json", action="store_true")
    inspect.set_defaults(func=inspect_coverage)

    for name, handler, help_text in [
        ("select", select_tests, "select tests using a registered strategy"),
        ("benchmark", benchmark_tests, "compare all registered strategies using recorded runtimes"),
    ]:
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--coverage", "-c", required=True, help="saved JSON or coverage CSV")
        command.add_argument("--times", help="runtime CSV when using coverage CSV")
        command.add_argument(
            "--changed", help="function list file or comma-separated names; default: all recorded functions"
        )
        command.add_argument("--json", action="store_true")
        command.set_defaults(func=handler)

        if name == "select":
            command.add_argument("--strategy", choices=STRATEGIES, default="weighted_set_cover")

        if name == "benchmark":
            command.add_argument("--repeat", type=int, default=10, help="number of selector timing runs (default: 10)")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_argument_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"error: {error}\n")

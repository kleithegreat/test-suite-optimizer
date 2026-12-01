"""Application entry point: parse arguments and run the requested command."""

from __future__ import annotations

import argparse

from .commands import collect_test_data, inspect_coverage, show_changed_functions


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Collect and inspect regression-test data. No selection algorithms yet."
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

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_argument_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"error: {error}\n")

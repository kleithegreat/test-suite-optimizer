"""Build inspection summaries and render them as readable text."""

from __future__ import annotations

from collections.abc import Iterable

from .coverage_table import CoverageTable


def build_coverage_report(table: CoverageTable, changed: Iterable[str] | None = None) -> dict:
    """Summarize all tests and optionally identify uncovered changed functions."""
    report = {
        "test_count": len(table.tests),
        "function_count": len(table.functions),
        "recorded_total_time": table.total_cost,
        "tests": [
            {"id": test, "time": cost, "covers": sorted(coverage)}
            for test, cost, coverage in zip(table.tests, table.costs, table.coverage)
        ],
    }

    if changed is not None:
        changed = set(changed)
        report["changed_functions"] = sorted(changed)
        report["uncovered_changed_functions"] = sorted(changed - table.functions)

    return report


def format_coverage_report(report: dict) -> str:
    """Render the same summary used by JSON output for terminal display."""
    lines = []
    lines.append(f"Tests: {report['test_count']}")
    lines.append(f"Functions: {report['function_count']}")
    lines.append(f"Recorded total time: {report['recorded_total_time']:.6f}s (sum of per-test times)")

    for test in report["tests"]:
        lines.append(f"\n{test['id']} ({test['time']:.6f}s)")

        for function in test["covers"]:
            lines.append(f"  {function}")

    if "uncovered_changed_functions" in report:
        lines.append("\nChanged functions with no recorded coverage:")

        for function in report["uncovered_changed_functions"]:
            lines.append(f"  {function}")

        if not report["uncovered_changed_functions"]:
            lines.append("  None")
    return "\n".join(lines)

"""Command-line interface: ``rtso <command> ...``.

Commands
  collect     run a project's pytest suite and record per-test coverage + time
  changed     list functions changed between git revisions
  select      choose tests covering the changed functions (the main command)
  compare     run every algorithm on one input and tabulate cost/time/quality
  generate    write a synthetic coverage table (+ change list) for experiments
  algorithms  list algorithms and their guarantees
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from . import algorithms
from .io import load_changed, load_table, save_json


def _fmt_s(x: float) -> str:
    return f"{x:.3f}s" if x < 100 else f"{x:.1f}s"


def _changed_from_args(args) -> list[str]:
    if args.changed:
        return load_changed(args.changed)
    if args.git:
        from .collect.git_changes import changed_functions

        base, _, head = args.git.partition("..")
        return changed_functions(args.root or ".", base or "HEAD", head or None)
    raise SystemExit("error: give --changed FILE|LIST or --git BASE[..HEAD]")


def _add_input_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--coverage", "-c", required=True, help="coverage table (.json, or .csv with --times)")
    p.add_argument("--times", help="test execution times CSV (test,time) when --coverage is CSV")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--changed", help="changed functions: file (one per line / JSON list) or comma list")
    g.add_argument("--git", metavar="BASE[..HEAD]", help="derive changed functions from git diff")
    p.add_argument("--root", help="project root for --git / --run (default: cwd)")


# ----------------------------------------------------------------- commands
def cmd_collect(args) -> int:
    from .collect import collect

    rc = collect(args.project, args.output, args.source, args.pytest_args)
    if Path(args.output).exists():
        table = load_table(args.output)
        print(
            f"wrote {args.output}: {len(table.tests)} tests, {len(table.functions)} functions, "
            f"suite time {_fmt_s(table.total_cost)} (pytest exit code {rc})"
        )
    return 0 if rc in (0, 1) else rc


def cmd_changed(args) -> int:
    from .collect.git_changes import changed_functions

    base, _, head = args.revs.partition("..")
    for f in changed_functions(args.root, base or "HEAD", head or None, include_module=args.include_module):
        print(f)
    return 0


def cmd_select(args) -> int:
    from .optimize import select_tests

    table = load_table(args.coverage, args.times)
    changed = _changed_from_args(args)
    if args.budget is not None:
        return _select_budget(args, table, changed)
    report = select_tests(table, changed, args.algorithm, redundancy=args.redundancy, time_limit=args.time_limit)
    if args.json or (args.output and args.output.endswith(".json")):
        text = json.dumps(report.to_dict(), indent=2)
    elif args.names_only:
        text = "\n".join(report.selected)
    else:
        text = _render_report(report, table, explain=args.explain)
    if args.output:
        Path(args.output).write_text(text + "\n")
    else:
        print(text)
    if args.run:
        return _run_tests(report.selected, args.root)
    return 0


def _render_report(r, table, explain: bool) -> str:
    cost = dict(zip(table.tests, table.costs))
    n_cov = len(r.covered_functions)
    saved = 100 * (1 - r.selected_time / r.full_suite_time) if r.full_suite_time else 0.0
    lines = [
        f"Changed functions : {r.n_changed} ({n_cov} covered by some test, {len(r.uncoverable)} by none)",
        f"Selected tests    : {len(r.selected)} of {r.n_tests}",
        f"Estimated time    : {_fmt_s(r.selected_time)}  (full suite {_fmt_s(r.full_suite_time)}, "
        f"all tests touching the change {_fmt_s(r.safe_time)}; {saved:.1f}% saved vs full suite)",
    ]
    q = "optimal" if r.optimal else (f"within {r.gap:.3f}x of optimal (certified)" if r.gap else "no bound")
    lines.append(f"Quality           : {q}   [{r.algorithm}: {', '.join(sorted(set(r.component_solvers))) or '-'}]")
    if r.kernel:
        k = r.kernel
        lines.append(
            f"Kernel            : {k['original_tests']}->{k['kernel_tests']} tests, "
            f"{k['original_elements']}->{k['kernel_elements']} functions, {k['forced']} forced; "
            f"{r.components} component(s); overhead {r.selection_overhead_s * 1000:.1f} ms"
        )
    lines.append("")
    lines.append("Selected tests:")
    covers_by_test: dict[str, list[str]] = {t: [] for t in r.selected}
    for f, ts in r.covered_functions.items():
        for t in ts:
            covers_by_test[t].append(f)
    for t in sorted(r.selected, key=lambda t: -cost[t]):
        lines.append(f"  {_fmt_s(cost[t]):>9}  {t}")
        if explain:
            uniq = [f for f in covers_by_test[t] if len(r.covered_functions[f]) == 1]
            lines.append(f"             covers {len(covers_by_test[t])} changed fn(s), sole cover of {len(uniq)}")
            for f in sorted(covers_by_test[t]):
                lines.append(f"               {'*' if f in uniq else '-'} {f}")
    if r.uncoverable:
        lines.append("")
        lines.append("Changed functions NOT covered by any test (write tests for these!):")
        lines.extend(f"  {f}" for f in r.uncoverable)
    return "\n".join(lines)


def _select_budget(args, table, changed) -> int:
    from .algorithms import budgeted

    inst = table.restrict(changed)
    fn = {"ilp": budgeted.budget_ilp, "greedy": budgeted.budget_greedy, "enum": budgeted.budget_enum}[
        args.budget_method
    ]
    sol = fn(inst, args.budget)
    covered = inst.covered_by(sol.selected)
    missed = [inst.element_name(e) for e in range(inst.k) if not covered >> e & 1]
    out = {
        "selected_tests": [table.tests[i] for i in sorted(sol.selected)],
        "estimated_time": sol.cost,
        "budget": args.budget,
        "covered": sol.info["covered"],
        "coverable": inst.k,
        "missed_within_budget": missed,
        "uncovered_changed_functions": list(inst.uncoverable),
        "method": sol.algorithm,
        "optimal": sol.optimal,
    }
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(
            f"Budget {_fmt_s(args.budget)}: covers {out['covered']}/{inst.k} coverable changed functions "
            f"with {len(sol.selected)} tests ({_fmt_s(sol.cost)}) [{sol.algorithm}{', optimal' if sol.optimal else ''}]"
        )
        for t in out["selected_tests"]:
            print(f"  {t}")
        if missed:
            print("Not covered within budget:")
            print("\n".join(f"  {f}" for f in missed))
        if inst.uncoverable:
            print("Not covered by any test:")
            print("\n".join(f"  {f}" for f in inst.uncoverable))
    if args.run:
        return _run_tests(out["selected_tests"], args.root)
    return 0


def _run_tests(nodeids: list[str], root: str | None) -> int:
    if not nodeids:
        print("nothing to run")
        return 0
    cmd = [sys.executable, "-m", "pytest", "-q", *nodeids]
    print("\n$ " + " ".join(cmd[:5]) + (f" ... ({len(nodeids)} tests)" if len(nodeids) > 1 else ""), flush=True)
    t0 = time.perf_counter()
    rc = subprocess.run(cmd, cwd=root or ".").returncode
    print(f"ran {len(nodeids)} selected tests in {time.perf_counter() - t0:.2f}s (exit {rc})")
    return rc


def guarantee(name: str) -> str:
    return "exact: kernel + A*/ILP" if name == "auto" else algorithms.get(name).guarantee


def cmd_compare(args) -> int:
    from .optimize import solve_instance

    table = load_table(args.coverage, args.times)
    changed = _changed_from_args(args)
    inst = table.restrict(changed)
    names = args.algorithms.split(",") if args.algorithms else list(algorithms.ALGORITHMS)
    try:
        opt = algorithms.ilp(inst, time_limit=args.time_limit)
        opt_cost = opt.cost if opt.optimal else None
    except Exception:
        opt_cost = None
    print(
        f"{inst.m} tests, {inst.k} coverable changed functions ({len(inst.uncoverable)} uncoverable), "
        f"f={inst.frequency()}, d={inst.max_set_size()}, OPT={'?' if opt_cost is None else f'{opt_cost:.4f}'}"
    )
    hdr = f"{'algorithm':<20}{'#tests':>7}{'time':>12}{'/OPT':>8}{'overhead':>11}  guarantee"
    print(hdr)
    print("-" * len(hdr))
    rows = []
    for name in names:
        modes = [True] if name == "auto" else [False, True] if args.with_kernel else [False]
        for pipeline in modes:
            t0 = time.perf_counter()
            if pipeline:
                sel, *_ = solve_instance(inst, name, certify=False)
                cost, label = inst.cost_of(sel), name if name == "auto" else name + " (kernel)"
            else:
                sol = algorithms.run(name, inst)
                sel, cost, label = sol.selected, sol.cost, name
            dt = time.perf_counter() - t0
            ratio = f"{cost / opt_cost:.3f}" if opt_cost else "-"
            print(f"{label:<20}{len(sel):>7}{cost:>12.4f}{ratio:>8}{dt * 1000:>9.1f}ms  {guarantee(name)}")
            rows.append(
                {
                    "algorithm": label,
                    "n_tests": len(sel),
                    "cost": cost,
                    "ratio": None if not opt_cost else cost / opt_cost,
                    "overhead_s": dt,
                }
            )
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=2))
    return 0


def cmd_generate(args) -> int:
    from . import generators

    table = generators.codebase(
        n_modules=args.modules,
        funcs_per_module=args.funcs,
        n_unit=args.unit,
        n_integration=args.integration,
        n_e2e=args.e2e,
        seed=args.seed,
    )
    save_json(table, args.output, meta={"generator": "codebase", "seed": args.seed})
    print(f"wrote {args.output}: {len(table.tests)} tests, {len(table.functions)} functions")
    if args.changed_out:
        ch = generators.codebase_change(table, args.n_changed, seed=args.seed)
        Path(args.changed_out).write_text("\n".join(ch) + "\n")
        print(f"wrote {args.changed_out}: {len(ch)} changed functions")
    return 0


def cmd_algorithms(args) -> int:
    for name, spec in algorithms.ALGORITHMS.items():
        print(f"{name:<20}{spec.kind:<15}{spec.guarantee}")
    print(f"{'auto':<20}{'pipeline':<15}kernelize; A* if k<=18, else HiGHS ILP; certified")
    return 0


# --------------------------------------------------------------------- main
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rtso", description="Regression Test Suite Optimizer (weighted set cover)")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("collect", help="record per-test coverage and execution time with pytest")
    c.add_argument("project", help="project directory (pytest is run there)")
    c.add_argument("--source", "-s", action="append", default=[], help="package/dir to measure (repeatable)")
    c.add_argument("--output", "-o", default="coverage.json")
    c.add_argument("pytest_args", nargs="*", help="extra pytest arguments (after --)")
    c.set_defaults(func=cmd_collect)

    c = sub.add_parser("changed", help="functions changed between git revisions")
    c.add_argument("revs", nargs="?", default="HEAD", help="BASE[..HEAD] (default: HEAD vs working tree)")
    c.add_argument("--root", default=".")
    c.add_argument("--include-module", action="store_true", help="also report module-level changes")
    c.set_defaults(func=cmd_changed)

    c = sub.add_parser("select", help="select tests covering changed functions")
    _add_input_args(c)
    c.add_argument("--algorithm", "-a", default="auto", choices=["auto", *algorithms.ALGORITHMS])
    c.add_argument(
        "--redundancy",
        "-r",
        type=int,
        default=1,
        help="cover each changed function with >= r distinct tests (set multicover)",
    )
    c.add_argument("--budget", type=float, help="time budget in seconds: maximise covered functions instead")
    c.add_argument("--budget-method", default="ilp", choices=["ilp", "greedy", "enum"])
    c.add_argument("--time-limit", type=float, default=60.0, help="limit for exact solvers (s)")
    c.add_argument("--json", action="store_true", help="machine-readable output")
    c.add_argument("--names-only", action="store_true", help="print only selected test ids")
    c.add_argument("--explain", action="store_true", help="show which changed functions each test covers")
    c.add_argument("--output", "-o")
    c.add_argument("--run", action="store_true", help="run the selected tests with pytest in --root")
    c.set_defaults(func=cmd_select)

    c = sub.add_parser("compare", help="compare all algorithms on one input")
    _add_input_args(c)
    c.add_argument("--algorithms", help="comma-separated subset")
    c.add_argument("--with-kernel", action="store_true", help="also run each algorithm on the reduced kernel")
    c.add_argument("--time-limit", type=float, default=60.0)
    c.add_argument("--json", help="write rows to this JSON file")
    c.set_defaults(func=cmd_compare)

    c = sub.add_parser("generate", help="write a synthetic codebase coverage table")
    c.add_argument("--output", "-o", required=True)
    c.add_argument("--changed-out")
    c.add_argument("--n-changed", type=int, default=10)
    c.add_argument("--modules", type=int, default=20)
    c.add_argument("--funcs", type=int, default=25)
    c.add_argument("--unit", type=int, default=400)
    c.add_argument("--integration", type=int, default=80)
    c.add_argument("--e2e", type=int, default=10)
    c.add_argument("--seed", type=int, default=0)
    c.set_defaults(func=cmd_generate)

    c = sub.add_parser("algorithms", help="list algorithms and guarantees")
    c.set_defaults(func=cmd_algorithms)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

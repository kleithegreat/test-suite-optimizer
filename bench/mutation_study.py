"""Fault-detection study: does covering the changed functions catch regressions?

For every function of the example project we generate *mutants* (small
semantic changes: flipped comparison, swapped arithmetic operator, off-by-one
constant, negated condition, swapped and/or, dropped return value).  Each
mutant plays the role of a one-function commit that introduces a bug.

For each mutant we run the tests that cover the mutated function (the "safe"
set) once and record which of them fail.  Tests that do not execute the
function run exactly the same code as before, so they cannot fail; this is
spot-checked by also running the full suite on a sample of mutants.  A
selection S then *detects* the mutant iff it contains a failing test.

We compare selection strategies by detection rate over the mutants the full
suite kills, and by the test time they need.

    nix develop -c python bench/mutation_study.py [--limit N]
"""

from __future__ import annotations

import ast
import copy
import csv
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from rtso import algorithms as A
from rtso.algorithms.multicover import ilp_multicover
from rtso.io import load_json
from rtso.optimize import solve_instance

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "shopkit"
COVERAGE = ROOT / "examples" / "shopkit_coverage.json"
OUT = ROOT / "results"

SWAP_CMP = {
    ast.Lt: ast.LtE,
    ast.LtE: ast.Lt,
    ast.Gt: ast.GtE,
    ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
}
SWAP_BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add, ast.FloorDiv: ast.Mult, ast.Mod: ast.FloorDiv}


class Mutator(ast.NodeTransformer):
    """Enumerates mutation points (target=None) or applies mutation #target."""

    def __init__(self, target: int | None = None):
        self.target = target
        self.count = 0
        self.points: list[tuple[str, str, int]] = []  # (qualname, operator, line)
        self.stack: list[str] = []
        self.class_stack: list[str] = []

    def _owner(self) -> str | None:
        return self.stack[-1] if self.stack else None

    def _hit(self, op: str, node: ast.AST) -> bool:
        owner = self._owner()
        if owner is None:
            return False
        idx = self.count
        self.count += 1
        if self.target is None:
            self.points.append((owner, op, getattr(node, "lineno", 0)))
            return False
        return idx == self.target

    def visit_ClassDef(self, node):
        self.class_stack.append(node.name)
        self.generic_visit(node)
        self.class_stack.pop()
        return node

    def visit_FunctionDef(self, node):
        if self.stack:
            q = f"{self.stack[-1]}.<locals>.{node.name}"
        else:
            q = ".".join(self.class_stack + [node.name])
        self.stack.append(q)
        saved, self.class_stack = self.class_stack, []
        node.body = [self.visit(s) for s in node.body]  # skip decorators / defaults
        self.class_stack = saved
        self.stack.pop()
        return node

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Compare(self, node):
        self.generic_visit(node)
        if type(node.ops[0]) in SWAP_CMP and self._hit("ROR", node):
            node.ops[0] = SWAP_CMP[type(node.ops[0])]()
        return node

    def visit_BinOp(self, node):
        self.generic_visit(node)
        if type(node.op) in SWAP_BIN and self._hit("AOR", node):
            node.op = SWAP_BIN[type(node.op)]()
        return node

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        if self._hit("LCR", node):
            node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        return node

    def visit_Constant(self, node):
        if isinstance(node.value, int) and not isinstance(node.value, bool) and self._hit("CRP", node):
            return ast.copy_location(ast.Constant(node.value + 1), node)
        return node

    def visit_If(self, node):
        self.generic_visit(node)
        if self._hit("NEG", node):
            node.test = ast.UnaryOp(ast.Not(), node.test)
        return node

    def visit_Return(self, node):
        self.generic_visit(node)
        if node.value is not None and not (isinstance(node.value, ast.Constant) and node.value.value is None):
            if self._hit("RET", node):
                node.value = ast.Constant(None)
        return node


def enumerate_mutants(src_dir: Path) -> list[dict]:
    mutants = []
    for path in sorted(src_dir.rglob("*.py")):
        rel = path.relative_to(src_dir.parent).as_posix()
        tree = ast.parse(path.read_text())
        m = Mutator()
        m.visit(copy.deepcopy(tree))
        for idx, (owner, op, line) in enumerate(m.points):
            mutants.append(dict(id=f"{rel}:{idx}", file=rel, index=idx, function=f"{rel}::{owner}", op=op, line=line))
    return mutants


def apply_mutant(proj: Path, mutant: dict, original: dict[str, str]) -> None:
    tree = ast.parse(original[mutant["file"]])
    Mutator(target=mutant["index"]).visit(tree)
    ast.fix_missing_locations(tree)
    (proj / mutant["file"]).write_text(ast.unparse(tree))


def run_pytest(proj: Path, tests: list[str] | None, timeout: float = 60) -> tuple[set[str], bool]:
    """Run tests; return (failing node ids, timed_out)."""
    junit = proj / "junit.xml"
    if junit.exists():
        junit.unlink()
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "--tb=no",
        "-o",
        "addopts=",
        f"--junitxml={junit}",
        *(tests or []),
    ]
    env = dict(os.environ, SHOPKIT_LATENCY_SCALE="0", PYTHONDONTWRITEBYTECODE="1")
    try:
        subprocess.run(cmd, cwd=proj, env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return set(tests or []), True
    failing = set()
    if junit.exists():
        for tc in ET.parse(junit).getroot().iter("testcase"):
            if tc.find("failure") is not None or tc.find("error") is not None:
                cls = tc.get("classname", "")
                parts = cls.split(".")
                # classname "tests.test_x" (or "tests.test_x.TestClass")
                for cut in range(len(parts), 0, -1):
                    cand = "/".join(parts[:cut]) + ".py"
                    if (proj / cand).exists():
                        rest = parts[cut:]
                        failing.add("::".join([cand, *rest, tc.get("name")]))
                        break
    else:  # collection error (e.g. mutant breaks import): every test fails
        return set(tests or []), False
    return failing, False


def main() -> None:
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    table = load_json(COVERAGE)
    cost = dict(zip(table.tests, table.costs))
    tests_covering: dict[str, list[str]] = defaultdict(list)
    for t, cov in zip(table.tests, table.coverage):
        for f in cov:
            tests_covering[f].append(t)

    work = Path(tempfile.mkdtemp(prefix="rtso-mut-"))
    proj = work / "shopkit"
    shutil.copytree(EXAMPLE, proj, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    mutants = enumerate_mutants(proj / "shopkit")
    original = {m["file"]: (proj / m["file"]).read_text() for m in mutants}
    mutants = [m for m in mutants if tests_covering.get(m["function"])]  # untested code: nothing to select
    if limit:
        mutants = random.Random(0).sample(mutants, min(limit, len(mutants)))
    print(f"{len(mutants)} mutants in covered functions; workdir {work}")

    # 1) which tests fail for each mutant
    kill_rows, spot_checks, spot_ok = [], 0, 0
    for n, mu in enumerate(mutants):
        apply_mutant(proj, mu, original)
        safe_tests = tests_covering[mu["function"]]
        failing, timed_out = run_pytest(proj, safe_tests)
        if n % 10 == 0:  # validate: tests outside the safe set never fail
            full_failing, _ = run_pytest(proj, None, timeout=120)
            spot_checks += 1
            spot_ok += full_failing <= set(safe_tests) | failing
        (proj / mu["file"]).write_text(original[mu["file"]])
        kill_rows.append({**mu, "failing": sorted(failing & set(safe_tests)), "timeout": timed_out})
        if n % 25 == 0:
            print(f"  {n}/{len(mutants)}")
    shutil.rmtree(work, ignore_errors=True)
    print(f"spot checks (full suite failures within covering tests): {spot_ok}/{spot_checks}")

    # 2) evaluate selection strategies on the killable mutants
    def selections(fn: str) -> dict[str, list[list[str]]]:
        inst = table.restrict([fn])
        name = lambda sel: [table.tests[i] for i in sel]  # noqa: E731
        out = {}
        sel, *_ = solve_instance(inst, "auto")
        out["optimal (r=1)"] = [name(sel)]
        out["greedy"] = [name(A.greedy(inst).selected)]
        out["reverse-delete"] = [name(A.reverse_delete(inst).selected)]
        out["random cover"] = [name(A.random_cover(inst, seed=s).selected) for s in range(20)]
        out["optimal (r=2)"] = [name(ilp_multicover(inst, 2).selected)]
        out["optimal (r=3)"] = [name(ilp_multicover(inst, 3).selected)]
        out["safe (all covering)"] = [name(i for i, m in enumerate(inst.masks) if m)]
        return out

    killable = [r for r in kill_rows if r["failing"]]
    print(
        f"killed by the full suite: {len(killable)}/{len(kill_rows)} "
        f"({100 * len(killable) / len(kill_rows):.1f}%; the rest are equivalent or survive every test)"
    )
    cache: dict[str, dict] = {}
    rows = []
    for r in killable:
        sels = cache.setdefault(r["function"], selections(r["function"]))
        failing = set(r["failing"])
        for strat, options in sels.items():
            detect = statistics.mean(1.0 if failing & set(s) else 0.0 for s in options)
            t = statistics.mean(sum(cost[x] for x in s) for s in options)
            rows.append(
                dict(
                    mutant=r["id"],
                    function=r["function"],
                    op=r["op"],
                    strategy=strat,
                    detected=detect,
                    time=t,
                    n_tests=statistics.mean(len(s) for s in options),
                    n_failing=len(failing),
                    n_covering=len(tests_covering[r["function"]]),
                )
            )
    OUT.mkdir(exist_ok=True)
    with open(OUT / "mutation.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(OUT / "mutation_kills.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["id", "function", "op", "line", "n_failing", "timeout"])
        w.writeheader()
        for r in kill_rows:
            w.writerow(
                dict(
                    id=r["id"],
                    function=r["function"],
                    op=r["op"],
                    line=r["line"],
                    n_failing=len(r["failing"]),
                    timeout=r["timeout"],
                )
            )

    print(f"\n{'strategy':<22}{'detected':>10}{'mean time':>12}{'mean #tests':>13}")
    for strat in sels:
        rs = [x for x in rows if x["strategy"] == strat]
        print(
            f"{strat:<22}{100 * statistics.mean(x['detected'] for x in rs):>9.1f}%"
            f"{statistics.mean(x['time'] for x in rs):>11.3f}s{statistics.mean(x['n_tests'] for x in rs):>13.2f}"
        )
    print(f"{'full suite':<22}{100.0:>9.1f}%{table.total_cost:>11.3f}s{len(table.tests):>13}")


if __name__ == "__main__":
    main()

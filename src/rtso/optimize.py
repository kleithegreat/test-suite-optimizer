"""End-to-end selection pipeline.

coverage table + changed functions
    -> restrict to coverable changed functions (report the uncoverable)
    -> kernelize (reduce.py)  -> forced tests + kernel
    -> split kernel into independent components
    -> solve each component with the chosen algorithm
    -> combine, verify feasibility, certify quality with a lower bound
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from . import algorithms
from .algorithms.exact import ExactLimitExceeded
from .model import CoverageTable, SetCoverInstance, bits
from .reduce import components, reduce_instance


@dataclass
class SelectionReport:
    selected: list[str]
    selected_time: float
    uncoverable: list[str]
    covered_functions: dict[str, list[str]]  # changed function -> selected tests covering it
    algorithm: str
    selection_overhead_s: float
    lower_bound: float | None
    optimal: bool
    full_suite_time: float
    safe_time: float  # time of all tests touching a changed function
    n_tests: int
    n_changed: int
    kernel: dict = field(default_factory=dict)
    components: int = 0
    component_solvers: list[str] = field(default_factory=list)

    @property
    def gap(self) -> float | None:
        if self.lower_bound is None:
            return None
        if self.lower_bound <= 1e-12:
            return 1.0 if self.selected_time <= 1e-12 else float("inf")
        return self.selected_time / self.lower_bound

    def to_dict(self) -> dict:
        return {
            "selected_tests": self.selected,
            "estimated_time": self.selected_time,
            "uncovered_changed_functions": self.uncoverable,
            "coverage": self.covered_functions,
            "algorithm": self.algorithm,
            "optimal": self.optimal,
            "lower_bound": self.lower_bound,
            "certified_ratio": self.gap,
            "selection_overhead_s": self.selection_overhead_s,
            "full_suite_time": self.full_suite_time,
            "safe_selection_time": self.safe_time,
            "n_tests": self.n_tests,
            "n_changed": self.n_changed,
            "kernel": self.kernel,
            "components": self.components,
            "component_solvers": self.component_solvers,
        }


def _auto_solve(inst: SetCoverInstance, time_limit: float):
    if inst.k <= 18:
        try:
            return algorithms.astar(inst, max_states=300_000)
        except ExactLimitExceeded:
            pass
    try:
        sol = algorithms.ilp(inst, time_limit=time_limit)
        if sol.optimal:
            return sol
        ls = algorithms.local_search(inst)
        return sol if sol.cost <= ls.cost else ls
    except Exception:  # pragma: no cover - solver unavailable
        return algorithms.local_search(inst)


def solve_instance(
    inst: SetCoverInstance,
    algorithm: str = "auto",
    *,
    reductions: bool = True,
    decompose: bool = True,
    certify: bool = True,
    time_limit: float = 60.0,
    **options,
):
    """Solve a set-cover instance through the pipeline.

    Returns ``(selected test indices, lower_bound, optimal, info)``.
    """
    if reductions:
        kernel = reduce_instance(inst)
        forced, kstats = kernel.forced, kernel.stats
        kinst, kmap = kernel.instance()
    else:
        forced, kstats = [], {}
        kinst, kmap = inst, list(range(inst.m))
    parts = components(kinst) if decompose else [(list(range(kinst.m)), list(range(kinst.k)))]
    selected = list(forced)
    forced_cost = inst.cost_of(forced)
    lb_total, optimal, solvers = forced_cost, True, []
    for tests, elems in parts:
        if not elems:
            continue
        sub, smap = kinst.subinstance(tests, elems)
        if algorithm == "auto":
            sol = _auto_solve(sub, time_limit)
        else:
            sol = algorithms.run(algorithm, sub, **options)
        solvers.append(sol.algorithm)
        selected.extend(kmap[smap[i]] for i in sol.selected)
        lb = sol.lower_bound
        if certify and not sol.optimal:
            try:
                lp = algorithms.lp_bound(sub)
                lb = lp if lb is None else max(lb, lp)
            except Exception:  # pragma: no cover
                pass
        optimal &= sol.optimal
        lb_total = None if (lb_total is None or lb is None) else lb_total + lb
    selected = sorted(set(selected))
    assert inst.is_cover(selected), "pipeline produced an infeasible selection"
    if lb_total is not None and inst.cost_of(selected) <= lb_total * (1 + 1e-9) + 1e-12:
        optimal = True  # certified: matches a lower bound
    return selected, lb_total, optimal, {"kernel": kstats, "components": len(parts), "solvers": solvers}


def select_tests(
    table: CoverageTable,
    changed,
    algorithm: str = "auto",
    *,
    redundancy: int = 1,
    **kwargs,
) -> SelectionReport:
    """Select tests; ``redundancy=r`` asks for every changed function to be
    covered by min(r, #tests covering it) selected tests (set multicover)."""
    t0 = time.perf_counter()
    inst = table.restrict(changed)
    if redundancy > 1:
        from .algorithms.multicover import greedy_multicover, ilp_multicover

        if algorithm in ("auto", "ilp"):
            sol = ilp_multicover(inst, redundancy, time_limit=kwargs.get("time_limit", 60.0))
        else:
            sol = greedy_multicover(inst, redundancy)
        sel, lb, optimal = sorted(sol.selected), sol.lower_bound, sol.optimal
        info = {"kernel": {}, "components": 1, "solvers": [sol.algorithm]}
    elif algorithm in ("retest-all", "safe"):
        sol = algorithms.run(algorithm, inst)
        sel, lb, optimal, info = (
            sorted(sol.selected),
            None,
            False,
            {"kernel": {}, "components": 1, "solvers": [algorithm]},
        )
    else:
        sel, lb, optimal, info = solve_instance(inst, algorithm, **kwargs)
    overhead = time.perf_counter() - t0
    cov_map = {inst.element_name(e): [] for e in range(inst.k)}
    for i in sel:
        for e in bits(inst.masks[i]):
            cov_map[inst.element_name(e)].append(table.tests[i])
    return SelectionReport(
        selected=[table.tests[i] for i in sel],
        selected_time=inst.cost_of(sel),
        uncoverable=list(inst.uncoverable),
        covered_functions=cov_map,
        algorithm=algorithm,
        selection_overhead_s=overhead,
        lower_bound=lb,
        optimal=optimal,
        full_suite_time=table.total_cost,
        safe_time=inst.cost_of(i for i, m in enumerate(inst.masks) if m),
        n_tests=len(table.tests),
        n_changed=len(set(changed)),
        kernel=info["kernel"],
        components=info["components"],
        component_solvers=info["solvers"],
    )

"""Empirical evaluation.  Writes CSVs to results/ (plots: bench/plots.py).

    nix develop -c python bench/experiments.py            # all experiments
    nix develop -c python bench/experiments.py quality    # one experiment
    nix develop -c python bench/experiments.py --quick    # smaller sweep

Experiments
  quality     cost/OPT of every algorithm across instance families
  overlap     effect of overlap (tests per function, f) on quality and kernel size
  costskew    effect of unequal test costs (lognormal sigma)
  adversarial worst-case families vs. the theoretical bounds
  scale_m     selection overhead vs. number of tests m (k fixed)
  scale_k     exact algorithms vs. number of changed functions k
  kernel      reductions: kernel size and exact-solve speedup on codebase instances
  budget      time-budget / coverage trade-off (Pareto frontier)
"""

from __future__ import annotations

import csv
import statistics
import sys
import time
from pathlib import Path

from rtso import algorithms as A
from rtso import generators as G
from rtso.algorithms import budgeted as B
from rtso.model import harmonic
from rtso.optimize import solve_instance
from rtso.reduce import reduce_instance

OUT = Path(__file__).resolve().parents[1] / "results"
QUICK = "--quick" in sys.argv
SEEDS = range(4 if QUICK else 12)

HEURISTICS = [
    "safe",
    "random",
    "cheapest-first",
    "greedy-unweighted",
    "reverse-delete",
    "greedy",
    "greedy+prune",
    "primal-dual",
    "primal-dual+prune",
    "lp-round",
    "lp-randomized",
    "local-search",
]


def write(name: str, rows: list[dict]) -> None:
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{name}.csv"
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"  wrote {path.relative_to(OUT.parent)} ({len(rows)} rows)")


def timed(fn, *a, **kw):
    t0 = time.perf_counter()
    out = fn(*a, **kw)
    return out, time.perf_counter() - t0


def opt_of(inst) -> float:
    sol = A.ilp(inst, time_limit=120)
    assert sol.optimal
    return sol.cost


def BIG_CODEBASE(seed):
    return G.codebase(n_modules=40, funcs_per_module=30, n_unit=2000, n_integration=300, n_e2e=20, seed=seed)


def families():
    for seed in SEEDS:
        yield "uniform", seed, G.uniform(1000, 150, 0.02, seed=seed, costs="uniform")
        yield "freq-f3", seed, G.frequency(1000, 200, 3, seed=seed, costs="uniform")
        yield "freq-f10", seed, G.frequency(1000, 200, 10, seed=seed, costs="lognormal")
        t = BIG_CODEBASE(seed)
        yield "codebase", seed, t.restrict(G.codebase_change(t, 30, seed=seed))
        yield "codebase-spread", seed, t.restrict(G.codebase_change(t, 150, localized=False, seed=seed))


# ------------------------------------------------------------------ experiments
def exp_quality():
    rows = []
    for fam, seed, inst in families():
        opt = opt_of(inst)
        lp = A.lp_bound(inst)
        for name in HEURISTICS:
            sol, dt = timed(A.run, name, inst)
            rows.append(
                dict(
                    family=fam,
                    seed=seed,
                    m=inst.m,
                    k=inst.k,
                    f=inst.frequency(),
                    d=inst.max_set_size(),
                    algorithm=name,
                    cost=sol.cost,
                    opt=opt,
                    lp=lp,
                    ratio=sol.cost / opt if opt else 1.0,
                    lb=sol.lower_bound if sol.lower_bound is not None else "",
                    n_tests=len(sol.selected),
                    overhead_s=dt,
                )
            )
    write("quality", rows)


def exp_overlap():
    rows = []
    for f in [1, 2, 3, 5, 8, 12, 20, 30]:
        for seed in SEEDS:
            inst = G.frequency(200, 50, f, seed=seed, costs="uniform")
            opt = opt_of(inst)
            kern = reduce_instance(inst).stats
            for name in ["greedy", "primal-dual", "primal-dual+prune", "lp-round", "reverse-delete", "local-search"]:
                sol = A.run(name, inst)
                rows.append(
                    dict(
                        f=f,
                        seed=seed,
                        algorithm=name,
                        ratio=sol.cost / opt,
                        kernel_tests=kern["kernel_tests"],
                        kernel_elements=kern["kernel_elements"],
                        forced=kern["forced"],
                        gap_lb=sol.gap if sol.gap else "",
                    )
                )
    write("overlap", rows)


def exp_costskew():
    rows = []
    for sigma in [0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 2.5]:
        for seed in SEEDS:
            inst = G.uniform(250, 40, 0.06, seed=seed, costs="lognormal", sigma=sigma)
            opt = opt_of(inst)
            for name in [
                "greedy",
                "greedy-unweighted",
                "cheapest-first",
                "reverse-delete",
                "primal-dual+prune",
                "local-search",
            ]:
                sol = A.run(name, inst)
                rows.append(dict(sigma=sigma, seed=seed, algorithm=name, ratio=sol.cost / opt))
    write("costskew", rows)


def exp_adversarial():
    rows = []
    for n in [2, 4, 8, 16, 32, 64, 128, 256]:
        inst = G.greedy_trap(n, eps=1e-6)
        opt = 1 + 1e-6
        for name in ["greedy", "greedy+prune", "local-search", "primal-dual+prune", "lp-round"]:
            rows.append(
                dict(family="greedy_trap", n=n, algorithm=name, ratio=A.run(name, inst).cost / opt, bound=harmonic(n))
            )
        inst = G.reverse_delete_trap(n)
        for name in ["reverse-delete", "greedy"]:
            rows.append(
                dict(family="reverse_delete_trap", n=n, algorithm=name, ratio=A.run(name, inst).cost / 2.0, bound=n / 2)
            )
    for f in [2, 3, 4, 5]:
        n = 4 if f <= 3 else 3
        inst = G.primal_dual_trap(n, f)
        for name in ["primal-dual", "primal-dual+prune", "greedy", "lp-round"]:
            rows.append(dict(family="primal_dual_trap", n=f, algorithm=name, ratio=A.run(name, inst).cost / n, bound=f))
    write("adversarial", rows)


def exp_scale_m():
    rows = []
    ms = [100, 300, 1000, 3000, 10000] + ([] if QUICK else [30000])
    for m in ms:
        for seed in range(3):
            inst = G.frequency(m, 60, max(3, m // 100), seed=seed, costs="lognormal")
            for name in ["greedy", "primal-dual", "reverse-delete", "lp-round", "local-search", "ilp", "auto"]:
                if name == "auto":
                    (sel, *_), dt = timed(solve_instance, inst, "auto", certify=False)
                    cost = inst.cost_of(sel)
                else:
                    sol, dt = timed(A.run, name, inst)
                    cost = sol.cost
                rows.append(dict(m=m, k=inst.k, nnz=inst.nnz(), seed=seed, algorithm=name, seconds=dt, cost=cost))
            print(f"    m={m} seed={seed}")
    write("scale_m", rows)


def exp_scale_k():
    """Hard family: m = k tests, every function covered by exactly 3 of them."""
    rows = []
    dead: set[str] = set()  # stop a solver once it fails (limits grow with k)
    for k in [10, 20, 30, 40, 50, 60, 70, 80, 100, 120]:
        for seed in range(3):
            inst = G.frequency(k, k, 3, seed=seed, costs="uniform")
            for name, fn in [
                ("astar", lambda i: A.astar(i, max_states=2_000_000)),
                ("astar-noh", lambda i: A.astar(i, max_states=2_000_000, heuristic=False)),
                ("bnb", lambda i: A.branch_and_bound(i, time_limit=30)),
                ("ilp", lambda i: A.ilp(i, time_limit=30)),
                ("kernel+astar", lambda i: solve_instance(i, "astar", certify=False)),
            ]:
                if name in dead:
                    continue
                try:
                    out, dt = timed(fn, inst)
                    if isinstance(out, tuple):
                        ok, work = out[2], ""
                    else:
                        ok, work = out.optimal, out.info.get("states", out.info.get("nodes", ""))
                except A.ExactLimitExceeded:
                    dt, ok, work = float("nan"), False, ""
                if not ok:
                    dead.add(name)
                rows.append(dict(k=k, seed=seed, algorithm=name, seconds=dt, solved=ok, work=work))
        print(f"    k={k}")
    write("scale_k", rows)


def exp_kernel():
    rows = []
    for n_changed in [5, 10, 25, 50, 100, 200]:
        for seed in SEEDS:
            t = BIG_CODEBASE(seed)
            inst = t.restrict(G.codebase_change(t, n_changed, localized=n_changed <= 50, seed=seed))
            k, dt_red = timed(reduce_instance, inst)
            s = k.stats
            _, dt_plain = timed(A.ilp, inst)
            (sel, *_), dt_kern = timed(solve_instance, inst, "ilp", certify=False)
            rows.append(
                dict(
                    n_changed=n_changed,
                    seed=seed,
                    m=inst.m,
                    k=inst.k,
                    relevant=sum(1 for x in inst.masks if x),
                    kernel_tests=s["kernel_tests"],
                    kernel_elements=s["kernel_elements"],
                    forced=s["forced"],
                    R2=s["R2"],
                    R3=s["R3"],
                    R4=s["R4"],
                    reduce_s=dt_red,
                    ilp_s=dt_plain,
                    kernel_ilp_s=dt_kern,
                    safe_cost=inst.cost_of(i for i, x in enumerate(inst.masks) if x),
                    opt_cost=inst.cost_of(sel),
                    full_cost=sum(inst.costs),
                )
            )
    write("kernel", rows)


def exp_budget():
    rows = []
    t = G.codebase(seed=7)
    inst = t.restrict(G.codebase_change(t, 40, localized=False, seed=7))
    opt = A.ilp(inst).cost
    budgets = sorted({round(opt * x, 3) for x in [0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]})
    for b in budgets:
        for method, fn in [
            ("ilp", B.budget_ilp),
            ("budget-greedy", B.budget_greedy),
            ("budget-enum2", lambda i, bb: B.budget_enum(i, bb, seed_size=2)),
        ]:
            sol, dt = timed(fn, inst, b)
            rows.append(
                dict(
                    source="codebase",
                    budget=b,
                    method=method,
                    covered=sol.info["covered"],
                    k=inst.k,
                    cost=sol.cost,
                    seconds=dt,
                    opt_cover_cost=opt,
                )
            )
    for spent, cov in B.greedy_curve(inst):
        rows.append(
            dict(
                source="codebase",
                budget=spent,
                method="greedy-prefix",
                covered=cov,
                k=inst.k,
                cost=spent,
                seconds=0,
                opt_cover_cost=opt,
            )
        )
    write("budget", rows)


EXPERIMENTS = {
    "quality": exp_quality,
    "overlap": exp_overlap,
    "costskew": exp_costskew,
    "adversarial": exp_adversarial,
    "scale_m": exp_scale_m,
    "scale_k": exp_scale_k,
    "kernel": exp_kernel,
    "budget": exp_budget,
}


def summarize_quality() -> None:
    rows = list(csv.DictReader(open(OUT / "quality.csv")))
    fams = sorted({r["family"] for r in rows})
    print(f"\n{'algorithm':<20}" + "".join(f"{f:>17}" for f in fams))
    for a in HEURISTICS:
        cells = []
        for f in fams:
            rs = [float(r["ratio"]) for r in rows if r["family"] == f and r["algorithm"] == a]
            cells.append(f"{statistics.mean(rs):>9.3f} / {max(rs):<5.2f}")
        print(f"{a:<20}" + "".join(f"{c:>17}" for c in cells))


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or list(EXPERIMENTS)
    for n in names:
        print(f"[{n}]")
        t0 = time.perf_counter()
        EXPERIMENTS[n]()
        print(f"  {time.perf_counter() - t0:.1f}s")
    if "quality" in names:
        summarize_quality()

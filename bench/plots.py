"""Render figures from results/*.csv into results/figures/.

    nix develop -c python bench/plots.py

Style: one axis per chart, thin lines, recessive grid, legend for >= 2 series.
Every algorithm keeps the same color (and marker) in every figure; exact
solvers are drawn in neutral grays since they are the reference, not a series
being compared.  Categorical palette validated with the dataviz validator
(light mode; markers are the secondary encoding for the four low-contrast hues).
"""

from __future__ import annotations

import csv
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, FormatStrFormatter, NullFormatter  # noqa: E402

RES = Path(__file__).resolve().parents[1] / "results"
FIG = RES / "figures"

INK, INK2, GRID = "#191919", "#666666", "#e4e4e4"
COLOR = {
    "greedy": "#257de0",
    "primal-dual": "#f47230",
    "lp-round": "#00b894",
    "local-search": "#f2a600",
    "reverse-delete": "#ee7fac",
    "greedy-unweighted": "#008a17",
    "cheapest-first": "#6a4ce2",
    "primal-dual+prune": "#ec4647",
}
MARKER = {
    "greedy": "o",
    "primal-dual": "s",
    "lp-round": "D",
    "local-search": "^",
    "reverse-delete": "v",
    "greedy-unweighted": "P",
    "cheapest-first": "X",
    "primal-dual+prune": "*",
}
NEUTRAL = {
    "ilp": ("#191919", ":", "o"),
    "auto": ("#191919", "-", "o"),
    "astar": ("#191919", "-", "o"),
    "bnb": ("#666666", "--", "s"),
    "kernel+astar": ("#999999", "-.", "D"),
    "astar-noh": ("#bbbbbb", ":", "v"),
}

plt.rcParams.update(
    {
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "axes.edgecolor": INK2,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "legend.frameon": False,
        "lines.linewidth": 1.5,
        "lines.markersize": 5,
        "figure.dpi": 150,
        "savefig.bbox": "tight",
    }
)


def load(name: str) -> list[dict]:
    return list(csv.DictReader(open(RES / f"{name}.csv")))


def style(alg: str) -> dict:
    if alg in COLOR:
        return dict(color=COLOR[alg], marker=MARKER[alg], linestyle="-")
    c, ls, mk = NEUTRAL.get(alg, ("#999999", "-", "o"))
    return dict(color=c, linestyle=ls, marker=mk)


def save(fig, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png")
    fig.savefig(FIG / f"{name}.pdf")
    plt.close(fig)
    print(f"  {name}")


def line_by(rows, x, y, algs, ax, agg=statistics.mean, xfloat=float):
    for a in algs:
        pts = defaultdict(list)
        for r in rows:
            if r["algorithm"] == a and r[y] not in ("", "nan"):
                pts[xfloat(r[x])].append(float(r[y]))
        xs = sorted(pts)
        if xs:
            ax.plot(xs, [agg(pts[v]) for v in xs], label=a, **style(a))


# ----------------------------------------------------------------- figures
def fig_quality():
    rows = load("quality")
    fams = ["codebase", "codebase-spread", "uniform", "freq-f3", "freq-f10"]
    algs = [
        "random",
        "greedy-unweighted",
        "cheapest-first",
        "reverse-delete",
        "primal-dual",
        "primal-dual+prune",
        "lp-round",
        "greedy",
        "greedy+prune",
        "lp-randomized",
        "local-search",
    ]
    fig, axes = plt.subplots(1, len(fams), figsize=(11, 3.4), sharey=True)
    for ax, fam in zip(axes, fams):
        for y, a in enumerate(algs):
            rs = [float(r["ratio"]) for r in rows if r["family"] == fam and r["algorithm"] == a]
            ax.plot([min(rs), max(rs)], [y, y], color=INK2, linewidth=1)
            ax.plot([statistics.mean(rs)], [y], "o", color="#257de0", markersize=5)
        ax.axvline(1.0, color=INK, linewidth=0.8)
        ax.set_xscale("log")
        hi = max(float(r["ratio"]) for r in rows if r["family"] == fam and r["algorithm"] in algs)
        cands = (1, 3, 10, 30, 100) if hi > 8 else (1, 1.5, 2, 3, 5)
        ticks = [t for t in cands if t <= hi * 1.05]
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(FormatStrFormatter("%g"))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_title(fam)
        ax.set_xlabel("cost / OPT (log)")
        ax.grid(axis="y", visible=False)
        r0 = [r for r in rows if r["family"] == fam][0]
        ax.text(0.98, 0.02, f"m={r0['m']}, k={r0['k']}", transform=ax.transAxes, ha="right", fontsize=7, color=INK2)
    axes[0].set_yticks(range(len(algs)), algs)
    axes[0].invert_yaxis()
    fig.suptitle(
        "Solution quality: mean (dot) and min-max range over seeds, relative to the ILP optimum",
        x=0.01,
        y=1.04,
        ha="left",
    )
    save(fig, "quality")


def fig_overlap():
    rows = load("overlap")
    algs = ["greedy", "primal-dual", "primal-dual+prune", "lp-round", "reverse-delete", "local-search"]
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    line_by(rows, "f", "ratio", algs, ax)
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 3, 5, 8, 12, 20, 30], ["1", "2", "3", "5", "8", "12", "20", "30"])
    ax.set_xlabel("overlap f (tests covering each changed function)")
    ax.set_ylabel("mean cost / OPT")
    ax.set_title("Overlap hurts f-dependent methods; greedy stays near optimal", loc="left")
    ax.legend(fontsize=7, ncol=2)
    save(fig, "overlap")

    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    pts = defaultdict(list)
    for r in rows:
        if r["algorithm"] == "greedy":
            pts[int(r["f"])].append(int(r["kernel_tests"]))
    xs = sorted(pts)
    ax.plot(xs, [statistics.mean(pts[x]) for x in xs], color=INK, marker="o")
    ax.set_xscale("log")
    ax.set_xticks(xs, [str(x) for x in xs])
    ax.set_xlabel("overlap f")
    ax.set_ylabel("tests left after reductions (of 200)")
    ax.set_title("Kernel size vs. overlap", loc="left")
    save(fig, "overlap_kernel")


def fig_costskew():
    rows = load("costskew")
    algs = ["greedy", "greedy-unweighted", "cheapest-first", "reverse-delete", "primal-dual+prune", "local-search"]
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    line_by(rows, "sigma", "ratio", algs, ax)
    ax.set_xlabel("cost skew σ (test times ~ lognormal(0, σ))")
    ax.set_ylabel("mean cost / OPT")
    ax.set_title("Unequal test costs: ignoring cost gets worse fast", loc="left")
    ax.legend(fontsize=7, ncol=2)
    save(fig, "costskew")


def fig_adversarial():
    rows = load("adversarial")
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.2))
    for ax, fam, algs, title, xl in [
        (axes[0], "greedy_trap", ["greedy", "local-search", "primal-dual+prune"], "Greedy trap: ratio = H(n)", "n"),
        (axes[1], "primal_dual_trap", ["primal-dual", "primal-dual+prune", "greedy"], "Pricing trap: ratio = f", "f"),
        (axes[2], "reverse_delete_trap", ["reverse-delete", "greedy"], "Reverse-delete trap: ratio = n/2", "n"),
    ]:
        rs = [r for r in rows if r["family"] == fam]
        line_by(rs, "n", "ratio", algs, ax)
        xs = sorted({float(r["n"]) for r in rs})
        bound = {float(r["n"]): float(r["bound"]) for r in rs}
        ax.plot(xs, [bound[x] for x in xs], color=INK2, linestyle="--", linewidth=1, label="theoretical bound")
        if fam != "primal_dual_trap":
            ax.set_xscale("log", base=2)
        if fam == "reverse_delete_trap":
            ax.set_yscale("log", base=2)
        ax.set_title(title, loc="left")
        ax.set_xlabel(xl)
        ax.legend(fontsize=7)
    axes[0].set_ylabel("cost / OPT")
    save(fig, "adversarial")


def fig_scale_m():
    rows = load("scale_m")
    algs = ["greedy", "primal-dual", "reverse-delete", "lp-round", "local-search", "ilp", "auto"]
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    line_by(rows, "m", "seconds", algs, ax)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("number of tests m (k = 60 changed functions, f ≈ m/100)")
    ax.set_ylabel("selection time (s)")
    ax.set_title("Selection overhead vs. suite size", loc="left")
    ax.legend(fontsize=7, ncol=2)
    save(fig, "scale_m")


def fig_scale_k():
    rows = load("scale_k")
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    line_by(rows, "k", "seconds", ["astar-noh", "astar", "kernel+astar", "bnb", "ilp"], ax, agg=max)
    ax.set_yscale("log")
    ax.set_xlabel("changed functions k (m = k tests, each function in 3 tests)")
    ax.set_ylabel("worst time over seeds (s)")
    ax.set_title("Exact solvers vs. number of changed functions", loc="left")
    ax.legend(fontsize=7)
    save(fig, "scale_k")


def fig_kernel():
    rows = load("kernel")
    xs = sorted({int(r["n_changed"]) for r in rows})

    def mean(col, x):
        return statistics.mean(float(r[col]) for r in rows if int(r["n_changed"]) == x)

    fig, ax = plt.subplots(figsize=(5.4, 3.4))
    ax.plot(xs, [mean("relevant", x) for x in xs], color="#999999", marker="o", label="tests touching the change")
    ax.plot(xs, [mean("kernel_tests", x) for x in xs], color=INK, marker="s", label="tests left in kernel")
    ax.plot(xs, [mean("forced", x) for x in xs], color=INK2, marker="D", linestyle="--", label="tests forced (R2)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(xs, [str(x) for x in xs])
    ax.set_xlabel("changed functions in the commit")
    ax.set_ylabel("number of tests (log)")
    ax.set_title("Reductions shrink the instance by 1-2 orders of magnitude", loc="left")
    ax.legend(fontsize=7)
    save(fig, "kernel")

    fig, ax = plt.subplots(figsize=(5.4, 3.2))
    ax.plot(xs, [mean("full_cost", x) for x in xs], color="#999999", marker="o", label="full suite")
    ax.plot(xs, [mean("safe_cost", x) for x in xs], color=INK2, marker="s", label="all tests touching the change")
    ax.plot(xs, [mean("opt_cost", x) for x in xs], color=INK, marker="D", label="optimal selection")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(xs, [str(x) for x in xs])
    ax.set_xlabel("changed functions in the commit")
    ax.set_ylabel("test time (s, log)")
    ax.set_title("CI time: optimal selection vs. common practice", loc="left")
    ax.legend(fontsize=7)
    save(fig, "savings")


def fig_budget():
    rows = load("budget")
    k = int(rows[0]["k"])
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    g = sorted((float(r["budget"]), int(r["covered"])) for r in rows if r["method"] == "greedy-prefix")
    ax.step(
        [x for x, _ in g], [y / k * 100 for _, y in g], where="post", color="#257de0", label="greedy order (prefix)"
    )
    for method, st in [
        ("ilp", dict(color=INK, marker="o", linestyle="-")),
        ("budget-greedy", dict(color="#f47230", marker="s", linestyle="--")),
        ("budget-enum2", dict(color="#00b894", marker="D", linestyle=":")),
    ]:
        pts = sorted((float(r["budget"]), int(r["covered"])) for r in rows if r["method"] == method)
        ax.plot(
            [x for x, _ in pts],
            [y / k * 100 for _, y in pts],
            label=method if method != "ilp" else "optimal (ILP)",
            **st,
        )
    ax.set_xscale("log")
    ax.set_xlabel("time budget (s, log)")
    ax.set_ylabel("% of changed functions covered")
    ax.set_title("Budgeted selection: coverage vs. CI time", loc="left")
    ax.legend(fontsize=7)
    save(fig, "budget")


def fig_mutation():
    if not (RES / "mutation.csv").exists():
        return
    rows = load("mutation")
    strategies = list(dict.fromkeys(r["strategy"] for r in rows))
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    points: dict[tuple[float, float], list[str]] = {}
    for s in strategies:
        rs = [r for r in rows if r["strategy"] == s]
        x = round(statistics.mean(float(r["time"]) for r in rs), 6)
        y = round(100 * statistics.mean(float(r["detected"]) for r in rs), 3)
        points.setdefault((x, y), []).append(s)
    for (x, y), names in points.items():
        ax.plot([x], [y], "o", color=INK, markersize=6)
        ax.annotate(" = ".join(names), (x, y), textcoords="offset points", xytext=(6, -3), fontsize=7, color=INK)
    ax.set_xscale("log")
    ax.set_xlabel("mean test time per commit (s, log)")
    ax.set_ylabel("% of killable mutants detected")
    ax.set_title("Fault detection vs. test time (shopkit mutants)", loc="left")
    ax.set_xlim(right=ax.get_xlim()[1] * 4)
    save(fig, "mutation")


if __name__ == "__main__":
    for fn in [
        fig_quality,
        fig_overlap,
        fig_costskew,
        fig_adversarial,
        fig_scale_m,
        fig_scale_k,
        fig_kernel,
        fig_budget,
        fig_mutation,
    ]:
        try:
            fn()
        except FileNotFoundError as e:
            print(f"  skip {fn.__name__}: {e.filename} missing")

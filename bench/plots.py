"""Render CSV results as PNG and PDF figures: python -m bench.plots."""

from __future__ import annotations

import csv
import os
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

# Keep plotting caches inside the project, including in restricted environments.
os.environ.setdefault('MPLCONFIGDIR', str(Path(__file__).resolve().parents[1] / '.cache' / 'matplotlib'))
os.environ.setdefault('MPLBACKEND', 'Agg')

import matplotlib.pyplot as plt
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'
FIGURES = RESULTS / 'figures'
STYLES = {
    'run_all': ('Run all', '#555555', 's'),
    'all_affected': ('All affected', '#9c6544', 'D'),
    'unweighted_set_cover': ('Unweighted set cover', '#497b70', '^'),
    'weighted_set_cover': ('Weighted set cover', '#345e85', 'o'),
    'reverse_delete': ('Reverse-delete', '#785b85', 'v'),
    'exact_dp': ('Exact DP', '#202020', 'P'),
}


def load_rows(name: str) -> list[dict]:
    with (RESULTS / f'{name}.csv').open(newline='') as stream:
        return [row for row in csv.DictReader(stream) if row.get('status') != 'skipped']


def save_figure(figure, name: str) -> None:
    FIGURES.mkdir(exist_ok=True)
    figure.savefig(FIGURES / f'{name}.png', dpi=180)
    figure.savefig(FIGURES / f'{name}.pdf')
    plt.close(figure)


def bar_chart(rows: list[dict], metric: str, name: str, title: str, xlabel: str, repeats=False) -> None:
    figure, axis = plt.subplots(figsize=(6.4, 2.65), layout='constrained')
    names = [name for name in STYLES if any(row['algorithm'] == name for row in rows)]
    values = [[float(row[metric]) for row in rows if row['algorithm'] == name] for name in names]
    centers = [median(value) for value in values]
    axis.scatter(centers, range(len(names)), c=[STYLES[name][1] for name in names], s=25, zorder=3)

    if repeats:
        errors = [[center - min(value) for center, value in zip(centers, values)],
                  [max(value) - center for center, value in zip(centers, values)]]
        axis.errorbar(centers, range(len(names)), xerr=errors, fmt='none', color='#222222', capsize=3)
    axis.set_yticks(range(len(names)), [STYLES[name][0] for name in names])
    axis.invert_yaxis()
    axis.set_xlim(0, max(centers) * 1.25)

    for index, value in enumerate(centers):
        label = f'{value:.3f}s' if repeats else f'{value:.0f}'
        axis.text(value + max(centers) * 0.025, index, label, va='center', fontsize=9)
    axis.set_xlabel(xlabel)
    axis.grid(axis='y', visible=False)
    save_figure(figure, name)


def line_chart(rows: list[dict], x: str, metric: str, name: str, title: str, xlabel: str, ylabel: str,
               percent=False, logarithmic=False, ratio=False) -> None:
    figure, axis = plt.subplots(figsize=(6.4, 2.65), layout='constrained')

    for series, (algorithm, (label, color, marker)) in enumerate(STYLES.items()):
        points = defaultdict(list)

        for row in rows:

            if row['algorithm'] == algorithm:
                value = float(row[metric])

                if percent:
                    value = value / float(row['full_recorded_time']) * 100
                points[float(row[x])].append(value)
        if not points:
            continue
        xs = sorted(points)
        centers = [mean(points[value]) for value in xs]
        errors = [[center - min(points[value]) for center, value in zip(centers, xs)],
                  [max(points[value]) - center for center, value in zip(centers, xs)]]
        axis.errorbar(xs, centers, yerr=errors, label=label, color=color, marker=marker,
                      markerfacecolor='white', markersize=4, markeredgewidth=0.8, linewidth=0.9,
                      linestyle=['--', '-.', ':', '-', (0, (3, 1, 1, 1)), (0, (1, 1))][series],
                      elinewidth=0.5, capsize=2)
    axis.set_xlabel(xlabel)
    axis.set_ylabel(ylabel)

    if ratio:
        axis.set_yscale('log')
        axis.axhline(1, color='#222222', linestyle=':', linewidth=0.8)

    if logarithmic:
        axis.set_xscale('log')
        axis.set_yscale('log')
    elif not ratio:
        axis.set_ylim(bottom=0)
    axis.legend(ncol=2, loc='lower center', bbox_to_anchor=(0.5, 1.01), columnspacing=2, handlelength=2.5)
    save_figure(figure, name)


def small_change_figure() -> None:
    rows = load_rows('small_change_runs')
    selected = {row['algorithm']: int(row['selected_test_count']) for row in rows}
    names = [name for name in STYLES if any(row['algorithm'] == name for row in rows)]
    figure, axes = plt.subplots(1, 2, figsize=(6.4, 2.05), sharey=True, layout='constrained',
                                gridspec_kw={'width_ratios': [1, 1.35]})

    for index, name in enumerate(names):
        label, color, marker = STYLES[name]
        values = [float(row['wall_time']) for row in rows if row['algorithm'] == name]
        center = median(values)
        axes[0].plot(selected[name], index, marker=marker, color=color, markerfacecolor='white', markersize=5)
        axes[0].annotate(str(selected[name]), (selected[name], index), xytext=(5, 0),
                         textcoords='offset points', va='center', fontsize=9)
        offsets = [(item - (len(values) - 1) / 2) * 0.025 for item in range(len(values))]
        axes[1].scatter(values, [index + offset for offset in offsets], color=color, alpha=0.3, s=9, zorder=2)
        axes[1].errorbar(center, index, xerr=[[center - min(values)], [max(values) - center]],
                         marker=marker, markersize=5, markerfacecolor='white', color=color,
                         elinewidth=0.9, capsize=3, zorder=3)
    axes[0].set_yticks(range(len(names)), [STYLES[name][0] for name in names])
    axes[0].invert_yaxis()
    axes[0].set_ylim(len(names) - 0.5, -0.5)
    axes[0].set_xlim(-2, max(selected.values()) * 1.2)
    axes[0].set_xticks([0, 20, 40, 60])
    axes[1].set_xlim(left=0)
    axes[0].set_xlabel('(a) Selected tests')
    axes[1].set_xlabel('(b) Wall time (s)')

    for axis in axes:
        axis.grid(axis='y', visible=False)
    save_figure(figure, 'small_change')


def render_figures() -> None:
    family = 'DejaVu Serif'
    locator = shutil.which('kpsewhich')

    if locator:
        found = subprocess.run([locator, 'LinLibertine_R.otf'], capture_output=True, text=True)
        path = found.stdout.strip()

        if found.returncode == 0 and Path(path).is_file():
            font_manager.fontManager.addfont(path)
            family = font_manager.FontProperties(fname=path).get_name()
    plt.rcParams.update({
        'font.family': family, 'font.size': 10, 'axes.labelsize': 10, 'xtick.labelsize': 9,
        'ytick.labelsize': 9, 'legend.fontsize': 9,
        'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': 0.6,
        'axes.edgecolor': '#555555', 'axes.axisbelow': True, 'axes.grid': True,
        'grid.color': '#dddddd', 'grid.linewidth': 0.4, 'legend.frameon': False,
        'xtick.direction': 'out', 'ytick.direction': 'out', 'pdf.fonttype': 42,
    })
    small_change_figure()
    bar_chart(load_rows('actual_runs'), 'wall_time', 'actual_runtime', 'Shopkit: actual execution time',
              'Median wall time (seconds); whiskers show min-max across 3 runs', repeats=True)
    bar_chart(load_rows('shopkit'), 'selected_test_count', 'selected_tests', 'Shopkit: selected test count',
              'Number of selected tests (all recorded functions targeted)')
    changes = load_rows('changes')
    line_chart(changes, 'changed_count', 'selected_recorded_time', 'changed_runtime',
               'Recorded runtime by target-set size', 'Number of sampled target functions',
               'Recorded runtime retained (%)', percent=True)
    line_chart(changes, 'changed_count', 'selected_test_count', 'changed_tests',
               'Tests selected as the target set grows', 'Number of sampled target functions', 'Selected tests')
    line_chart(load_rows('cost_skew'), 'sigma', 'selected_recorded_time', 'cost_skew',
               'Synthetic experiment: unequal test runtimes', 'Lognormal runtime spread (sigma)',
               'Modeled runtime retained (%)', percent=True)
    line_chart(load_rows('scale'), 'test_count', 'selection_time_median', 'scaling',
               'Synthetic experiment: selection overhead', 'Number of tests (log scale)',
               'Selection time (seconds, log scale)', logarithmic=True)
    quality = load_rows('quality')
    overlap = [row for row in quality if row['family'] == 'overlap']
    line_chart(overlap, 'value', 'cost_ratio', 'overlap_cost', 'Overlap: runtime relative to exact optimum',
               'Tests covering each target function', 'Cost / optimal cost (log)', ratio=True)
    line_chart(overlap, 'value', 'count_ratio', 'overlap_count', 'Overlap: test count relative to exact optimum',
               'Tests covering each target function', 'Count / optimal count (log)', ratio=True)
    line_chart([row for row in quality if row['family'] == 'cost_skew'], 'value', 'cost_ratio',
               'quality_skew', 'Cost variation: runtime relative to exact optimum',
               'Lognormal runtime spread (sigma)', 'Cost / optimal cost (log)', ratio=True)
    rows = load_rows('adversarial')
    figure, axes = plt.subplots(1, 2, figsize=(6.4, 2.7), layout='constrained')

    for axis, family, _title, xlabel in [
        (axes[0], 'weighted_trap', 'Weighted greedy counterexample', 'Number of target functions'),
        (axes[1], 'unweighted_trap', 'Unweighted greedy counterexample', 'Cost of the broad test'),
    ]:

        for algorithm in ['weighted_set_cover', 'unweighted_set_cover', 'reverse_delete']:
            subset = sorted([row for row in rows if row['family'] == family and row['algorithm'] == algorithm],
                            key=lambda row: float(row['value']))
            label, color, marker = STYLES[algorithm]
            axis.plot([float(row['value']) for row in subset], [float(row['cost_ratio']) for row in subset],
                      label=label, color=color, marker=marker, markerfacecolor='white',
                      markersize=4, linewidth=0.9, linestyle='-' if algorithm == 'weighted_set_cover' else '--')
        axis.axhline(1, color='#222222', linestyle=':', linewidth=0.8)
        axis.text(0.04, 0.92, '(a)' if family == 'weighted_trap' else '(b)', transform=axis.transAxes)
        axis.set_xlabel(xlabel)
        axis.set_ylabel('Cost / optimal cost')
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc='outside upper center', ncol=3, fontsize=9)
    save_figure(figure, 'adversarial')
    print('Saved eleven figures as PNG and PDF to results/figures/')


if __name__ == '__main__':
    render_figures()

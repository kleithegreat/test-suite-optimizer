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
    'run_all': ('Run all', '#5A626A', 's'),
    'all_affected': ('All affected', '#B06A3B', 'D'),
    'unweighted_set_cover': ('Unweighted set cover', '#B83A2D', '^'),
    'weighted_set_cover': ('Weighted set cover', '#1F6E6A', 'o'),
    'reverse_delete': ('Reverse-delete', '#6B538C', 'v'),
    'exact_dp': ('Exact DP', '#1A1D21', 'P'),
}
LINESTYLES = ['--', '-.', ':', '-', (0, (3, 1, 1, 1)), (0, (1, 1))]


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
               percent=False, logarithmic=False, ratio=False, figsize=(6.4, 2.45), legend_cols=3,
               note: tuple[float, float, str] | None = None) -> None:
    figure, axis = plt.subplots(figsize=figsize, layout='constrained')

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
                      markerfacecolor='white', markersize=4, markeredgewidth=0.9, linewidth=1.0,
                      linestyle=LINESTYLES[series], elinewidth=0.6, capsize=2)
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

    if note is not None:
        nx, ny, text = note
        axis.annotate(text, xy=(nx, ny), xytext=(nx + 1.0, ny + 44),
                      fontsize=8, color='#333333',
                      bbox={'boxstyle': 'round,pad=0.25', 'facecolor': 'white', 'edgecolor': '#cccccc', 'lw': 0.5},
                      arrowprops={'arrowstyle': '->', 'color': '#555555', 'lw': 0.7})
    axis.legend(ncol=legend_cols, loc='lower center', bbox_to_anchor=(0.5, 1.01), columnspacing=1.5, handlelength=2.3)
    save_figure(figure, name)


def small_change_figure() -> None:
    rows = load_rows('small_change_runs')
    selected = {row['algorithm']: int(row['selected_test_count']) for row in rows}
    names = [name for name in STYLES if any(row['algorithm'] == name for row in rows)]
    figure, axes = plt.subplots(1, 2, figsize=(6.4, 2.00), sharey=True, layout='constrained',
                                gridspec_kw={'width_ratios': [1, 1.45]})
    max_wall = max(float(row['wall_time']) for row in rows)

    for index, name in enumerate(names):
        label, color, marker = STYLES[name]
        values = [float(row['wall_time']) for row in rows if row['algorithm'] == name]
        center = median(values)
        axes[0].plot(selected[name], index, marker=marker, color=color, markerfacecolor='white', markersize=5)
        axes[0].annotate(str(selected[name]), (selected[name], index), xytext=(5, 0),
                         textcoords='offset points', va='center', fontsize=8.5)
        offsets = [(item - (len(values) - 1) / 2) * 0.025 for item in range(len(values))]
        axes[1].scatter(values, [index + offset for offset in offsets], color=color, alpha=0.3, s=9, zorder=2)
        axes[1].errorbar(center, index, xerr=[[center - min(values)], [max(values) - center]],
                         marker=marker, markersize=5, markerfacecolor='white', color=color,
                         elinewidth=0.9, capsize=3, zorder=3)
        axes[1].annotate(f'{center:.3f}s', (max(values), index), xytext=(5, 0),
                         textcoords='offset points', va='center', fontsize=8.5, color='#222222')
    axes[0].set_yticks(range(len(names)), [STYLES[name][0] for name in names])
    axes[0].invert_yaxis()
    axes[0].set_ylim(len(names) - 0.5, -0.5)
    axes[0].set_xlim(-2, max(selected.values()) * 1.2)
    axes[0].set_xticks([0, 20, 40, 60])
    axes[1].set_xlim(0, max_wall * 1.18)
    axes[0].set_xlabel('(a) Selected tests')
    axes[1].set_xlabel('(b) Wall time (s)')

    for axis in axes:
        axis.grid(axis='y', visible=False)
    save_figure(figure, 'small_change')


def quality_panels_figure(quality_rows: list[dict]) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(6.5, 2.35), sharey=True, layout='constrained')
    panels = [
        (axes[0], 'overlap', '(a) Coverage overlap (tests / function)'),
        (axes[1], 'cost_skew', r'(b) Lognormal runtime spread ($\sigma$)'),
    ]

    for axis, family, xlabel in panels:
        subset = [row for row in quality_rows if row['family'] == family]

        for series, (algorithm, (label, color, marker)) in enumerate(STYLES.items()):
            points = defaultdict(list)

            for row in subset:

                if row['algorithm'] == algorithm:
                    points[float(row['value'])].append(float(row['cost_ratio']))
            xs = sorted(points)
            centers = [mean(points[value]) for value in xs]
            errors = [[center - min(points[value]) for center, value in zip(centers, xs)],
                      [max(points[value]) - center for center, value in zip(centers, xs)]]
            axis.errorbar(xs, centers, yerr=errors, label=label, color=color, marker=marker,
                          markerfacecolor='white', markersize=3.8, markeredgewidth=0.85, linewidth=0.95,
                          linestyle=LINESTYLES[series], elinewidth=0.55, capsize=1.8)
        axis.set_yscale('log')
        axis.axhline(1, color='#222222', linestyle=':', linewidth=0.8)
        axis.set_xlabel(xlabel)
    axes[0].set_ylabel('Cost / optimal cost (log)')
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc='outside upper center', ncol=3, fontsize=8.5,
                  columnspacing=1.5, handlelength=2.3)
    save_figure(figure, 'quality_panels')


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
               'Recorded runtime retained (%)', percent=True, figsize=(6.2, 2.25),
               note=(10.0, 6.3, r'Exact DP capped at $k \leq 16$'))
    line_chart(changes, 'changed_count', 'selected_test_count', 'changed_tests',
               'Tests selected as the target set grows', 'Number of sampled target functions', 'Selected tests')
    line_chart(load_rows('cost_skew'), 'sigma', 'selected_recorded_time', 'cost_skew',
               'Synthetic experiment: unequal test runtimes', 'Lognormal runtime spread (sigma)',
               'Modeled runtime retained (%)', percent=True)
    line_chart(load_rows('scale'), 'test_count', 'selection_time_median', 'scaling',
               'Synthetic experiment: selection overhead', 'Number of tests (log scale)',
               'Selection time (s, log)', logarithmic=True, figsize=(6.4, 1.95))
    quality = load_rows('quality')
    overlap = [row for row in quality if row['family'] == 'overlap']
    line_chart(overlap, 'value', 'cost_ratio', 'overlap_cost', 'Overlap: runtime relative to exact optimum',
               'Tests covering each target function', 'Cost / optimal cost (log)', ratio=True)
    line_chart(overlap, 'value', 'count_ratio', 'overlap_count', 'Overlap: test count relative to exact optimum',
               'Tests covering each target function', 'Count / optimal count (log)', ratio=True)
    line_chart([row for row in quality if row['family'] == 'cost_skew'], 'value', 'cost_ratio',
               'quality_skew', 'Cost variation: runtime relative to exact optimum',
               'Lognormal runtime spread (sigma)', 'Cost / optimal cost (log)', ratio=True)
    quality_panels_figure(quality)
    rows = load_rows('adversarial')
    figure, axes = plt.subplots(1, 2, figsize=(6.6, 1.95), layout='constrained')

    for axis, family, xlabel in [
        (axes[0], 'weighted_trap', '(a) Weighted greedy & reverse-delete trap (targets k)'),
        (axes[1], 'unweighted_trap', '(b) Unweighted greedy trap (broad-test cost M)'),
    ]:

        for algorithm in ['weighted_set_cover', 'unweighted_set_cover', 'reverse_delete']:
            subset = sorted([row for row in rows if row['family'] == family and row['algorithm'] == algorithm],
                            key=lambda row: float(row['value']))
            label, color, marker = STYLES[algorithm]
            axis.plot([float(row['value']) for row in subset], [float(row['cost_ratio']) for row in subset],
                      label=label, color=color, marker=marker, markerfacecolor='white',
                      markersize=4, linewidth=1.0, linestyle='-' if algorithm == 'weighted_set_cover' else '--')

        if family == 'weighted_trap':
            ks = sorted({int(float(row['value'])) for row in rows if row['family'] == 'weighted_trap'})
            harmonic = [sum(1 / j for j in range(1, k + 1)) / 1.001 for k in ks]
            axis.plot(ks, harmonic, color='#555555', linestyle=':', linewidth=0.9, label=r'$H_k / 1.001$')
            axis.text(ks[-1] - 0.5, harmonic[-1] - 0.35, r'$H_k / 1.001$', ha='right', fontsize=8, color='#444444')
            axis.set_ylim(0.85, 3.65)
        axis.axhline(1, color='#222222', linestyle=':', linewidth=0.8)
        axis.set_xlabel(xlabel)
        axis.set_ylabel('Cost / optimal cost')
    handles, labels = axes[0].get_legend_handles_labels()
    filtered = [(h, l) for h, l in zip(handles, labels) if not l.startswith('$H_k')]
    figure.legend([h for h, _ in filtered], [l for _, l in filtered],
                  loc='outside upper center', ncol=3, fontsize=8.5, columnspacing=1.5, handlelength=2.3)
    save_figure(figure, 'adversarial')
    print('Saved twelve figures as PNG and PDF to results/figures/')


if __name__ == '__main__':
    render_figures()

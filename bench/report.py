"""Refresh LaTeX results and compile docs/report/report.tex."""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'
REPORT = ROOT / 'docs' / 'report'


def read_rows(name: str) -> list[dict]:
    with (RESULTS / f'{name}.csv').open(newline='') as stream:
        return [row for row in csv.DictReader(stream) if row.get('status') != 'skipped']


def escape_latex(value: str) -> str:
    replacements = {
        '\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#',
        '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}',
    }

    return ''.join(replacements.get(character, character) for character in value)


def write_results() -> None:
    metadata = json.loads((RESULTS / 'metadata.json').read_text())
    shopkit = {row['algorithm']: row for row in read_rows('shopkit')}
    actual = defaultdict(list)

    for row in read_rows('actual_runs'):
        actual[row['algorithm']].append(float(row['wall_time']))
    medians = {key: median(values) for key, values in actual.items()}
    values = {
        'ExperimentDate': metadata['generated_at'][:10] + ' UTC',
        'TestCount': str(metadata['shopkit_tests']), 'FunctionCount': str(metadata['shopkit_functions']),
        'FullTime': f"{medians['run_all']:.3f}",
        'WeightedTime': f"{medians['weighted_set_cover']:.3f}",
        'UnweightedTime': f"{medians['unweighted_set_cover']:.3f}",
        'WeightedCount': shopkit['weighted_set_cover']['selected_test_count'],
        'UnweightedCount': shopkit['unweighted_set_cover']['selected_test_count'],
        'TimeSaved': f"{100 * (1 - medians['weighted_set_cover'] / medians['run_all']):.1f}",
        'PythonVersion': metadata['python'].split()[0], 'Platform': metadata['platform'],
        'GitRevision': metadata['git_head'][:12],
    }
    small_metadata = json.loads((RESULTS / 'small_change_metadata.json').read_text())
    small_runs = read_rows('small_change_runs')
    values['ExperimentDate'] = small_metadata['generated_at'][:10] + ' UTC'
    values['SmallRepeats'] = str(small_metadata['repeats'])

    for name, macro in [('run_all', 'Full'), ('all_affected', 'Affected'),
                        ('weighted_set_cover', 'Weighted'), ('unweighted_set_cover', 'Unweighted'),
                        ('reverse_delete', 'Reverse'), ('exact_dp', 'Exact')]:
        subset = [row for row in small_runs if row['algorithm'] == name]
        values[f'Small{macro}Time'] = f"{median(float(row['wall_time']) for row in subset):.3f}"
        values[f'Small{macro}Count'] = subset[0]['selected_test_count']
    values['SmallTotalRuns'] = str(len(small_runs))
    changes = read_rows('changes')

    for name, macro in [('all_affected', 'AffectedSingle'), ('weighted_set_cover', 'WeightedSingle')]:
        value = mean(float(row['selected_recorded_time']) / float(row['full_recorded_time']) * 100
                     for row in changes if row['algorithm'] == name and int(row['changed_count']) == 1)
        values[macro] = f'{value:.1f}'
    scale = read_rows('scale')

    for name, macro in [('weighted_set_cover', 'WeightedOverhead'), ('unweighted_set_cover', 'UnweightedOverhead')]:
        value = mean(float(row['selection_time_median']) for row in scale
                     if row['algorithm'] == name and int(row['test_count']) == 10000) * 1000
        values[macro] = f'{value:.2f}'
    reverse_scale = [float(row['selection_time_median']) * 1000 for row in scale
                     if row['algorithm'] == 'reverse_delete' and int(row['test_count']) == 10000]
    values['ReverseOverhead'] = f'{mean(reverse_scale):.2f}'
    quality = read_rows('quality')
    # The two sweeps share the same 12 instances at overlap=8, sigma=1.
    unique = [row for row in quality if not (row['family'] == 'cost_skew' and float(row['value']) == 1)]
    weighted = [row for row in unique if row['algorithm'] == 'weighted_set_cover']
    unweighted = [row for row in unique if row['algorithm'] == 'unweighted_set_cover']
    reverse = [row for row in unique if row['algorithm'] == 'reverse_delete']
    values.update({
        'ReverseMeanRatio': f"{mean(float(row['cost_ratio']) for row in reverse):.3f}",
        'ReverseMaxRatio': f"{max(float(row['cost_ratio']) for row in reverse):.3f}",
        'ReverseOptimal': str(sum(abs(float(row['cost_ratio']) - 1) < 1e-9 for row in reverse)),
        'QualityInstances': str(len(weighted)),
        'WeightedMeanRatio': f"{mean(float(row['cost_ratio']) for row in weighted):.3f}",
        'WeightedMaxRatio': f"{max(float(row['cost_ratio']) for row in weighted):.3f}",
        'WeightedOptimal': str(sum(abs(float(row['cost_ratio']) - 1) < 1e-9 for row in weighted)),
        'UnweightedMeanCount': f"{mean(float(row['count_ratio']) for row in unweighted):.3f}",
        'UnweightedMaxCost': f"{max(float(row['cost_ratio']) for row in unweighted):.1f}",
    })
    for name, macro in [('weighted_set_cover', 'WeightedSkewRatio'), ('unweighted_set_cover', 'UnweightedSkewRatio')]:
        ratios = [float(row['cost_ratio']) for row in quality
                  if row['algorithm'] == name and row['family'] == 'cost_skew' and float(row['value']) == 2]
        values[macro] = f"{mean(ratios):.2f}"
    lines = ['% Generated by bench/report.py from results/. Do not edit by hand.']
    lines.extend('\\newcommand{\\' + name + '}{' + escape_latex(value) + '}' for name, value in values.items())
    rows = []

    for name, label in [
        ('run_all', 'Run all'), ('all_affected', 'All affected'),
        ('unweighted_set_cover', 'Unweighted set cover'), ('weighted_set_cover', 'Weighted set cover'),
        ('reverse_delete', 'Reverse-delete'),
    ]:
        rows.append(f"{label} & {shopkit[name]['selected_test_count']} & "
                    f"{float(shopkit[name]['selected_recorded_time']):.3f} & {medians[name]:.3f}" + r' \\')
    lines.append(r'\newcommand{\ResultRows}{' + '\n' + '\n'.join(rows) + '\n}')
    quality_rows = []

    for name, label in [
        ('run_all', 'Run all'), ('all_affected', 'All affected'),
        ('unweighted_set_cover', 'Unweighted set cover'), ('weighted_set_cover', 'Weighted set cover'),
        ('reverse_delete', 'Reverse-delete'), ('exact_dp', 'Exact DP'),
    ]:
        subset = [row for row in unique if row['algorithm'] == name]
        costs = [float(row['cost_ratio']) for row in subset]
        counts = [float(row['count_ratio']) for row in subset]
        overhead = median(float(row['selection_time_median']) for row in subset) * 1000
        quality_rows.append(f"{label} & {median(costs):.3f} & {mean(costs):.3f} & {max(costs):.3f} & "
                            f"{mean(counts):.3f} & {overhead:.3f}"
                            + r' \\')
    lines.append(r'\newcommand{\QualityRows}{' + '\n' + '\n'.join(quality_rows) + '\n}')
    (REPORT / 'results.tex').write_text('\n'.join(lines) + '\n')


def make_report() -> None:
    compiler = shutil.which('pdflatex')

    if compiler is None:
        raise RuntimeError('Install a TeX distribution with pdflatex and the packages listed in report.tex.')
    write_results()
    build = ROOT / '.cache' / 'latex'
    build.mkdir(parents=True, exist_ok=True)
    command = [compiler, '-interaction=nonstopmode', '-halt-on-error', '-file-line-error',
               '-output-directory', str(build), 'report.tex']

    for _ in range(2):
        run = subprocess.run(command, cwd=REPORT, capture_output=True, text=True)

        if run.returncode:
            raise RuntimeError(f'LaTeX build failed:\n{run.stdout[-5000:]}\n{run.stderr}')
    shutil.copyfile(build / 'report.pdf', REPORT / 'report.pdf')
    # Keep the previously shared PDF link current as well.
    output = ROOT / 'output' / 'pdf' / 'evaluation.pdf'
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REPORT / 'report.pdf', output)
    print('Built docs/report/report.pdf (also copied to output/pdf/evaluation.pdf)')


if __name__ == '__main__':
    make_report()

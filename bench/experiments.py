"""Generate fresh evaluation data: uv run python -m bench.experiments."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import platform
import random
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from rtso.benchmark import benchmark_strategies
from rtso.collection.runner import run_pytest_collection
from rtso.coverage_table import CoverageTable
from rtso.exact_dp import ExactTargetLimit
from rtso.files import load_coverage_json
from rtso.strategies import STRATEGIES

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'


def write_csv(name: str, rows: list[dict]) -> None:
    with (RESULTS / f'{name}.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        writer.writeheader()
        writer.writerows(rows)


def measure_strategies(table: CoverageTable, targets, **parameters) -> list[dict]:
    report = benchmark_strategies(table, targets, repeat=10)

    if not report['complete']:
        raise ValueError('Experiment contains uncovered targets')
    rows = []

    for result in report['results']:
        rows.append({**parameters, **{
            key: value for key, value in result.items() if not isinstance(value, (list, dict))
        }})

    return rows


def synthetic_table(test_count: int, function_count: int, overlap: int, sigma: float, seed: int) -> CoverageTable:
    """Give each function exactly overlap covering tests; costs use a separate RNG."""
    rng = random.Random(seed)
    names = [f'test_{index:05d}' for index in range(test_count)]
    coverage = {name: set() for name in names}

    for index in range(function_count):

        for test in rng.sample(names, overlap):
            coverage[test].add(f'function_{index:03d}')
    cost_rng = random.Random(seed + 10000)
    costs = {name: math.exp(sigma * cost_rng.gauss(0, 1)) for name in names}

    return CoverageTable.from_mapping(coverage, costs)


def measure_actual_runs(
    project: Path, table: CoverageTable, targets=None, repeat_count: int = 3, scenario: str = ''
) -> list[dict]:
    """Fresh pytest processes, no coverage tracing; selection is inside the timer."""
    rows = []
    names = list(STRATEGIES)
    env = dict(os.environ, SHOPKIT_LATENCY_SCALE='1')
    targets = table.functions if targets is None else frozenset(targets)
    logs = RESULTS / 'logs' / scenario
    logs.mkdir(parents=True, exist_ok=True)

    for repeat in range(repeat_count):
        # Rotate order to avoid always measuring one strategy first.
        offset = repeat % len(names)
        order = names[offset:] + names[:offset]

        for name in order:
            start = perf_counter()
            try:
                selection = STRATEGIES[name](table, targets)
            except ExactTargetLimit as error:
                rows.append({
                    'algorithm': name, 'run': repeat + 1, 'status': 'skipped', 'skip_reason': str(error),
                    'wall_time': None, 'selected_test_count': None, 'exit_code': None,
                })
                continue
            command = [sys.executable, '-m', 'pytest', '-q', '--rootdir', str(project)]
            # The baseline uses discovery, to represent an actual full-suite run.
            command += ['tests'] if name == 'run_all' else list(selection.selected_tests)

            if not selection.selected_tests or selection.uncovered_functions:
                raise ValueError(f'Cannot execute incomplete or empty selection: {name}')
            run = subprocess.run(command, cwd=project, env=env, capture_output=True, text=True)
            elapsed = perf_counter() - start
            (logs / f'{name}-{repeat + 1}.txt').write_text(run.stdout + run.stderr)

            if run.returncode:
                raise RuntimeError(f'{name} failed; see results/logs/')
            rows.append({
                'algorithm': name, 'run': repeat + 1, 'status': 'completed', 'skip_reason': None,
                'wall_time': elapsed,
                'selected_test_count': len(selection.selected_tests), 'exit_code': run.returncode,
            })
            print(f'Actual run {repeat + 1}: {name} {elapsed:.3f}s', flush=True)

    return rows


def run_experiments() -> None:
    RESULTS.mkdir(exist_ok=True)
    project = ROOT / 'demo' / 'shopkit'
    coverage_file = RESULTS / 'shopkit_coverage.json'
    os.environ['SHOPKIT_LATENCY_SCALE'] = '1'

    if run_pytest_collection(project, coverage_file, ['shopkit']) != 0:
        raise RuntimeError('Baseline tests failed')
    table = load_coverage_json(coverage_file)
    write_csv('shopkit', measure_strategies(table, table.functions))
    write_csv('actual_runs', measure_actual_runs(project, table))

    changes = []
    functions = sorted(table.functions)

    for count in sorted({1, 3, 5, 10, 20, len(functions)}):

        for seed in range(10):
            targets = random.Random(seed).sample(functions, count)
            changes.extend(measure_strategies(table, targets, changed_count=count, seed=seed))
    write_csv('changes', changes)
    print('Completed sampled change sets', flush=True)
    skew = []

    for sigma in [0, 0.5, 1, 1.5, 2]:

        for seed in range(8):
            synthetic = synthetic_table(200, 60, 8, sigma, seed)
            targets = random.Random(seed + 20000).sample(sorted(synthetic.functions), 20)
            skew.extend(measure_strategies(synthetic, targets, sigma=sigma, seed=seed))
    write_csv('cost_skew', skew)
    scale = []

    for count in [100, 500, 1000, 5000, 10000]:

        for seed in range(5):
            synthetic = synthetic_table(count, 80, max(2, count // 20), 1, seed)
            targets = random.Random(seed + 20000).sample(sorted(synthetic.functions), 20)
            scale.extend(measure_strategies(synthetic, targets, test_count=count, seed=seed))
    write_csv('scale', scale)
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=True)
    inputs = [*ROOT.glob('src/rtso/**/*.py'), *ROOT.glob('demo/shopkit/**/*.py'), *ROOT.glob('bench/*.py')]
    metadata = {
        'generated_at': datetime.now(UTC).isoformat(), 'python': sys.version,
        'platform': platform.platform(), 'git_head': revision.stdout.strip(),
        'note': 'Working-tree source hashes identify the actual code, including uncommitted edits.',
        'source_sha256': {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in sorted(inputs)},
        'strategies': list(STRATEGIES), 'selector_repeats': 10, 'actual_repeats': 3,
        'shopkit_tests': len(table.tests), 'shopkit_functions': len(table.functions),
        'latency_scale': 1, 'change_seeds': 10, 'cost_skew_seeds': 8, 'scale_seeds': 5,
        'synthetic_note': 'Synthetic costs are model inputs, not measured test runtimes.',
    }
    (RESULTS / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print('Saved experiment CSVs and metadata to results/', flush=True)


if __name__ == '__main__':
    run_experiments()

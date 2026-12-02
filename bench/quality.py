"""Evaluate solution quality against exact optima: python -m bench.quality."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from bench.exact import minimum_cover_cost
from bench.experiments import RESULTS, ROOT, measure_strategies, synthetic_table, write_csv
from rtso.coverage_table import CoverageTable


def quality_rows(table: CoverageTable, **parameters) -> list[dict]:
    targets = table.functions
    optimum_cost = minimum_cover_cost(table, targets)
    optimum_count = minimum_cover_cost(table, targets, count_tests=True)
    rows = measure_strategies(table, targets, **parameters)

    for row in rows:
        row['maximum_set_size'] = max(map(len, table.coverage), default=0)
        row['optimum_cost'] = optimum_cost
        row['optimum_count'] = optimum_count
        row['cost_ratio'] = row['selected_recorded_time'] / optimum_cost
        row['count_ratio'] = row['selected_test_count'] / optimum_count

    return rows


def weighted_trap(size: int) -> CoverageTable:
    """Singletons cost 1/n, ..., 1; the slightly dearer broad test is optimal."""
    coverage = {'broad': {f'f{index}' for index in range(size)}}
    costs = {'broad': 1.001}

    for index in range(size):
        name = f'single_{index:02d}'
        coverage[name] = {f'f{index}'}
        costs[name] = 1 / (size - index)

    return CoverageTable.from_mapping(coverage, costs)


def unweighted_trap(broad_cost: float) -> CoverageTable:
    """One costly broad test versus four cheap single-function tests."""
    coverage = {'broad': {f'f{index}' for index in range(4)}}
    costs = {'broad': broad_cost}

    for index in range(4):
        name = f'single_{index}'
        coverage[name] = {f'f{index}'}
        costs[name] = 1

    return CoverageTable.from_mapping(coverage, costs)


def run_quality_experiments() -> None:
    RESULTS.mkdir(exist_ok=True)
    rows = []

    for overlap in [1, 2, 4, 8, 16, 32]:

        for seed in range(12):
            table = synthetic_table(60, 12, overlap, 1, seed)
            rows.extend(quality_rows(table, family='overlap', value=overlap, seed=seed))

    for sigma in [0, 0.5, 1, 1.5, 2]:

        for seed in range(12):
            table = synthetic_table(60, 12, 8, sigma, seed)
            rows.extend(quality_rows(table, family='cost_skew', value=sigma, seed=seed))
    write_csv('quality', rows)
    traps = []

    for size in [2, 4, 8, 12, 16]:
        traps.extend(quality_rows(weighted_trap(size), family='weighted_trap', value=size))

    for cost in [4, 8, 16, 32, 64]:
        traps.extend(quality_rows(unweighted_trap(cost), family='unweighted_trap', value=cost))
    write_csv('adversarial', traps)
    inputs = [Path(__file__), ROOT / 'bench' / 'exact.py', ROOT / 'bench' / 'experiments.py',
              *ROOT.glob('src/rtso/**/*.py')]
    metadata = {
        'generated_at': datetime.now(UTC).isoformat(), 'seeds': 12, 'tests': 60, 'targets': 12,
        'oracle': 'memoized exact recurrence over remaining-target subsets; cost and count solved separately',
        'source_sha256': {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in sorted(inputs)},
        'quality_instances': 132, 'adversarial_instances': 10,
    }
    (RESULTS / 'quality_metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print(f'Saved {len(rows)} quality rows and {len(traps)} constructed-case rows')


if __name__ == '__main__':
    run_quality_experiments()

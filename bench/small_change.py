"""Measure a single-function change scenario: python -m bench.small_change."""

import hashlib
import json
import os
from datetime import UTC, datetime

from bench.experiments import RESULTS, ROOT, measure_actual_runs, measure_strategies, write_csv
from rtso.collection.runner import run_pytest_collection
from rtso.files import load_coverage_json
from rtso.strategies import STRATEGIES

TARGET = 'shopkit/money.py::allocate'
REPEATS = 2 * len(STRATEGIES)


def run_small_change() -> None:
    RESULTS.mkdir(exist_ok=True)
    project = ROOT / 'demo' / 'shopkit'
    output = RESULTS / 'small_change_coverage.json'
    os.environ['SHOPKIT_LATENCY_SCALE'] = '1'

    if run_pytest_collection(project, output, ['shopkit']) != 0:
        raise RuntimeError('Baseline tests failed')
    table = load_coverage_json(output)
    targets = frozenset({TARGET})
    selections = {name: selector(table, targets) for name, selector in STRATEGIES.items()}

    if any(result.uncovered_functions for result in selections.values()):
        raise ValueError('Single-function scenario has missing coverage')
    write_csv('small_change', measure_strategies(table, targets, target=TARGET))
    write_csv('small_change_runs', measure_actual_runs(project, table, targets, REPEATS, 'small_change'))
    inputs = [*ROOT.glob('src/rtso/**/*.py'), *ROOT.glob('demo/shopkit/**/*.py'),
              ROOT / 'bench' / 'small_change.py', ROOT / 'bench' / 'experiments.py']
    metadata = {
        'generated_at': datetime.now(UTC).isoformat(), 'targets': sorted(targets),
        'scenario': 'Hypothetical change to allocate; application source is not mutated.',
        'repeats': REPEATS, 'latency_scale': 1,
        'order': 'Cyclic rotation; each strategy occupies every position twice.',
        'selected_tests': {name: list(result.selected_tests) for name, result in selections.items()},
        'source_sha256': {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in sorted(inputs)},
    }
    (RESULTS / 'small_change_metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print('Saved single-function comparison to results/small_change*.csv')


if __name__ == '__main__':
    run_small_change()

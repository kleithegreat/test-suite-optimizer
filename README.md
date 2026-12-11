# Regression Test Suite Optimizer (RTSO)

RTSO records which Python functions each pytest test covers and how long it takes.
It uses that data to select tests and compare six selection strategies.

## Quick start

Use uv and run these commands from the repository root:

```bash
uv sync --locked
uv run rtso collect demo/shopkit -s shopkit
uv run rtso benchmark -c coverage.json
```

`collect` runs the Shopkit demo tests and saves coverage and runtimes to
`coverage.json`. `-s` specifies the source directory inside the demo project.
`-c` specifies the saved coverage file.

`benchmark` compares all six strategies using the saved data. It reports test
counts, function coverage, estimated runtime savings, and selection overhead.
**It does not rerun the tests.**

## Strategies

| Strategy | How it selects tests |
| --- | --- |
| `run_all` | Keep every test. |
| `all_affected` | Keep every test covering at least one target function. |
| `unweighted_set_cover` | Repeatedly pick the test covering the most remaining target functions. |
| `weighted_set_cover` | Repeatedly pick the test covering the most remaining target functions per second. |
| `reverse_delete` | Start with affected tests; remove expensive tests if target coverage remains complete. |
| `exact_dp` | Find a minimum-runtime cover using subset dynamic programming (up to 16 targets). |

The set-cover strategies are greedy approximations, not guaranteed optimal solutions.
Reverse-delete maintains coverage counts and considers tests from highest cost
to lowest, breaking ties by test ID. Its result is inclusion-minimal: no selected
test can be removed by itself. It is not necessarily minimum-cost and does not
share weighted greedy's logarithmic approximation guarantee. The report gives
correctness arguments, implementation complexity, and counterexamples.

Exact DP reconstructs an optimal selection and is timed like every other strategy.
Its objective is recorded runtime, not minimum test count. Benchmarks explicitly
skip it above 16 unique requested targets; this is a practical limit on its
exponential state space, not a mathematical limit. Direct selection above the
limit reports an error. Skipped JSON rows have `status: skipped` and null metrics;
`complete` at the report level refers to strategies that actually ran.

Without `--changed`, the target is all recorded functions.

## Select tests

Print the test IDs selected by weighted set cover:

```bash
uv run rtso select -c coverage.json
```

To use another strategy:

```bash
uv run rtso select -c coverage.json --strategy reverse_delete
```

`select` prints IDs; it does not execute tests.

## Focus on changed functions

After collecting a passing baseline and editing the demo application:

```bash
uv run rtso changed --root demo/shopkit > changed.txt
uv run rtso benchmark -c coverage.json --changed changed.txt
uv run rtso select -c coverage.json --changed changed.txt --strategy all_affected
```

By default, `changed` compares uncommitted changes against `HEAD`. To compare
committed changes on your branch against `main`:

```bash
uv run rtso changed main..HEAD --root demo/shopkit > changed.txt
```

Use the same project directory for collection and change detection. Only tracked
Python function changes are reported. If the changed list is empty, all strategies
except `run_all` select no tests.

## Other commands

```bash
uv run rtso inspect -c coverage.json
uv run rtso benchmark -c coverage.json --json
uv run rtso --help
```

Unknown target functions are reported as uncovered; selection and benchmarking
return exit code 1 when a strategy cannot cover every target. Coverage reflects a
past run: covering a function does not guarantee detecting every bug, and recorded
runtimes are estimates of future execution time.

## Code layout

- `src/rtso/cli.py`: command-line entry point.
- `src/rtso/commands.py`: command handlers.
- `src/rtso/collection/`: pytest recording and Git change detection.
- `src/rtso/strategies.py`: strategy registry and run-all baseline.
- `src/rtso/all_affected.py`, `weighted_set_cover.py`, `unweighted_set_cover.py`, `reverse_delete.py`, `exact_dp.py`: selectors.
- `src/rtso/benchmark.py`: comparison of every registered strategy.
- `src/rtso/coverage_table.py`, `selection_result.py`: data classes.
- `src/rtso/files.py`, `reports.py`: file handling and inspection reports.
- `demo/shopkit/`: sample application and its tests.
- `tests/`: tests for RTSO itself.

To add a strategy, write a function accepting `(table, targets)` and returning a
`SelectionResult`, then register it in `STRATEGIES`. Benchmarking includes it
automatically, and `select --strategy` makes it available for selection.

## Report, slides, and interactive demo

- **Report:** [docs/report/report.pdf](docs/report/report.pdf) (editable standard LaTeX source in `docs/report/report.tex`; builds with `pdflatex` using `geometry`, `amsmath`, `booktabs`, `graphicx`, and `hyperref`).
- **Presentation slides:** [docs/presentation/rtso_presentation.pdf](docs/presentation/rtso_presentation.pdf) (source in `docs/presentation/rtso_presentation.html`).
- **Interactive algorithm walkthrough:** [docs/presentation/algorithm_demo.html](docs/presentation/algorithm_demo.html) (open directly in any browser to step through weighted greedy, reverse-delete, and exact DP).
- **Data & figures:** Graphs live in `results/figures/`; raw CSVs and run metadata live in `results/`. Actual `pytest` wall-time runs and saved-runtime estimates are reported separately.

To regenerate everything:

```bash
uv sync --locked --group report
uv run --group report python -m bench.experiments
uv run --group report python -m bench.quality
uv run --group report python -m bench.small_change
uv run --group report python -m bench.plots
uv run --group report python -m bench.report
```

The experiment command collects fresh coverage and runs each selected Shopkit
suite three times. It also measures sampled changes, unequal costs, and larger
synthetic suites. `bench.small_change` collects fresh coverage and runs each
strategy twelve times for the single-function scenario, rotating execution order.
It supplies a hypothetical changed function without modifying the source.
`bench.quality` adds exact-reference comparisons on small
cases, overlap experiments, and constructed greedy counterexamples. The exact
cost-only solver remains an evaluation reference; `exact_dp` also reconstructs
and benchmarks a minimum-runtime selection.
Report dependencies are kept in the optional `report` group.

## Development

```bash
uv run python -m pytest
uv run ruff check src tests demo bench
```

Dependencies live in `pyproject.toml` and are pinned in `uv.lock`. Keep imports at
the top of files. Leave a blank line before `if`, `for`, `while`, and `return`
statements, except a `return` directly after a function header. Keep `elif` and
`else` attached to their branches. These spacing rules do not apply to comprehensions.

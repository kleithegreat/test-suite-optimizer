# rtso: Regression Test Suite Optimizer

Select the **cheapest set of regression tests that still executes every changed
function**, modeled as weighted set cover (tests = sets, changed functions =
elements, execution times = costs). The tool reports the selected tests, their
estimated total time, a certified bound on how far that is from optimal, and the
changed functions that **no** test covers.

CS 5820 course project (Option 1). Algorithms, proofs and complexity are in
[`docs/algorithms.md`](docs/algorithms.md); the report is in
[`docs/report/report.pdf`](docs/report/report.pdf).

```
$ rtso select -c coverage.json --git HEAD --explain --run
Changed functions : 6 (5 covered by some test, 1 by none)
Selected tests    : 4 of 69
Estimated time    : 0.753s  (full suite 3.860s, all tests touching the change 1.913s; 80.5% saved vs full suite)
Quality           : optimal   [auto: astar]
Kernel            : 69->3 tests, 5->2 functions, 2 forced; 1 component(s); overhead 0.2 ms
Selected tests:
     0.752s  tests/test_storefront_e2e.py::test_full_shopping_session
     ...
Changed functions NOT covered by any test (write tests for these!):
  shopkit/legacy.py::unused
```

## Quick start (Nix flake)

```bash
nix develop                      # shell with python, numpy, scipy, coverage, pytest, hypothesis, matplotlib, ruff
pytest                           # 41 tests (property-based tests check every guarantee vs brute force)
nix build                        # package + run the tests in the sandbox
nix run . -- algorithms          # run the CLI without entering the shell
```

> Nix flakes only see files tracked by git: `git add` new files before `nix build`
> (or use `nix develop path:.`).

## Workflow on a real project

```bash
# 1. record per-test function coverage + execution time (runs the project's pytest suite)
rtso collect path/to/project --source mypkg -o coverage.json

# 2. see which functions a change touches (working tree vs HEAD, or BASE..HEAD)
rtso changed --root path/to/project HEAD~1..HEAD

# 3. select (and optionally run) the tests
rtso select -c coverage.json --git HEAD~1..HEAD --root path/to/project --run
rtso select -c coverage.json --changed changed.txt --json          # machine readable
rtso select -c coverage.json --changed changed.txt -r 2            # each function covered by >= 2 tests
rtso select -c coverage.json --changed changed.txt --budget 30     # best coverage within 30 s

# 4. compare all algorithms on the same input
rtso compare -c coverage.json --changed changed.txt --with-kernel
```

Try it on the bundled example (`examples/shopkit`, 69 tests, with slow
integration/e2e tests):

```bash
rtso collect examples/shopkit -s shopkit -o examples/shopkit_coverage.json
cd examples/shopkit
rtso select -c ../shopkit_coverage.json --explain --run \
  --changed "shopkit/money.py::allocate,shopkit/orders.py::Receipt.render,shopkit/legacy.py::unused"
```

### Input formats
* **JSON** (written by `collect`): `{"tests": {"<test id>": {"time": 0.12, "covers": ["pkg/m.py::f", ...]}}}`
* **CSV**: `--coverage cov.csv` with header `test,function` (one row per pair) plus
  `--times times.csv` with header `test,time`.
* **Changed functions**: a file (one per line, `#` comments), a JSON list, a
  comma-separated string, or `--git BASE[..HEAD]`.

Function ids are `relative/path.py::Qualified.name`
(`outer.<locals>.inner` for nested functions).

## Algorithms

| name | type | guarantee |
|---|---|---|
| `greedy` | lazy cost-effectiveness greedy | H(d) ≤ ln d + 1, plus dual-fitting certificate |
| `greedy+prune` | greedy + redundancy removal | H(d), minimal |
| `primal-dual` (`+prune`) | pricing method (Kleinberg–Tardos 11.4) | f (max tests per function) |
| `lp-round` / `lp-randomized` | LP relaxation (HiGHS) + rounding | f / O(log k) |
| `reverse-delete` | drop expensive redundant tests from the suite | minimal, no constant bound |
| `local-search` | drop / swap / 2-for-1 moves from greedy | ≤ greedy |
| `astar` | A* over covered-function bitmasks | exact, O(2^k · f) |
| `bnb` | branch & bound with pricing bounds | exact |
| `ilp` | HiGHS branch-and-cut | exact |
| `safe`, `retest-all`, `random`, `cheapest-first`, `greedy-unweighted` | baselines | feasible |
| **`auto`** (default) | kernelize → split components → A* (k ≤ 18) or ILP → certify | exact, with fallback |

Kernelization (essential tests, dominated tests, dominated functions, free tests)
and component decomposition preserve optimality; see `docs/algorithms.md` §7.

## Evaluation

```bash
python bench/experiments.py          # ~4 min; CSVs -> results/
python bench/mutation_study.py       # fault detection on shopkit mutants (~2 min)
python bench/plots.py                # figures -> results/figures/
python bench/history_replay.py REPO PKG --commits 30   # replays a real repo's git history (runs its tests!)
```

Headline results (details in the report):

* **Quality:** greedy is within 4–12% of optimal; greedy+prune and local search
  within 0–10%. The LP is almost integral (OPT/LP ≤ 1.04), so the certified bound
  the tool prints is tight.
* **Structure matters:** cost-ignorant greedy reaches 261× OPT when test times are
  skewed. f-approximations degrade as overlap grows (LP rounding 3.3× at f = 30).
* **Worst cases are tight:** the trap generators reproduce H(n), f and n/2 exactly.
* **Savings:** on a 10-function commit in a 2320-test synthetic codebase, the
  times are full suite 1487 s, all tests touching the change 367 s, optimal 4.9 s.
  Selection overhead is milliseconds.
* **Exact is practical:** kernelization shrinks instances 3–10×. HiGHS solves
  every instance tested in < 0.2 s. A* is the fastest for small k but exponential.
* **Coverage ≠ detection:** on 134 killable mutants, the minimum cover catches
  65.7%; requiring 2–3 covering tests (`-r`) catches 77–82% at about 10% of the
  time of running every covering test.

## Layout

```
src/rtso/
  model.py            CoverageTable, SetCoverInstance (bitsets), Solution
  algorithms/         greedy, primal_dual, lp, redundancy, local_search, exact, budgeted, multicover, baselines
  reduce.py           kernelization + component decomposition
  optimize.py         end-to-end pipeline + certified report
  collect/            pytest plugin (per-test coverage contexts), ast line->function map, git diff -> functions
  generators.py       synthetic + adversarial instance families
  io.py, cli.py
tests/                unit, property-based (hypothesis), CLI and end-to-end tests
bench/                experiments, mutation study, history replay, plots
examples/shopkit/     demo project with unit/integration/e2e tests
docs/                 algorithms.md (proofs), report/ (LaTeX), CHECKIN.md
results/              CSVs, logs and figures produced by bench/
```

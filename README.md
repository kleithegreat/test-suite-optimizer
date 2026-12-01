# Regression Test Suite Optimizer (rtso)

A starting point for our CS5820 project. The tool records which functions each
pytest test executes and how long it takes. It can also identify changed Python
functions using Git.

**There are no test-selection algorithms yet.** We will design and implement
those from scratch. The current tool collects and inspects their future inputs.

## Setup

Use uv with Python 3.12 (selected by `.python-version`). From this repository:

```bash
uv sync --locked
uv run rtso --help
```

uv installs the project and development dependencies into `.venv/`.
Run commands with `uv run`; no shell activation is needed.
Dependencies are declared in `pyproject.toml` and pinned in `uv.lock`.
Commit both files when changing dependencies. Use `uv add PACKAGE` for runtime
dependencies or `uv add --dev PACKAGE` for development tools.

## Try the workflow

Run these commands from the repository root after setup.

### 1. Run the demo tests

Shopkit is a small shopping library with catalog, inventory, pricing, and order
functions. Its 69 pytest cases include focused unit tests and broader workflows.

```bash
(cd demo/shopkit && uv run python -m pytest tests)
```

Some broader tests use `time.sleep()` to simulate slow I/O. They do not connect
to a real database, server, or browser. To skip these delays during development:

```bash
(cd demo/shopkit && SHOPKIT_LATENCY_SCALE=0 uv run python -m pytest tests)
```

Leave delays enabled when collecting a demonstration of cheap and expensive tests.

### 2. Record coverage and runtime

```bash
uv run rtso collect demo/shopkit --source shopkit --output coverage.json
```

This runs the suite with our pytest plugin. For each test it records:

- The pytest test ID.
- Runtime in seconds, including setup, test execution, and teardown.
- Functions whose body lines executed during that test.

A failed collection run returns pytest's nonzero exit code. It may still write
data, so check that tests pass before using a collection as a baseline.

### 3. Inspect the saved data

```bash
uv run rtso inspect --coverage coverage.json
uv run rtso inspect --coverage coverage.json --json
```

You can also check whether particular functions have any recorded coverage:

```bash
uv run rtso inspect -c coverage.json --changed 'shopkit/money.py::allocate,shopkit/money.py::missing'
```

Inspection lists all tests; it does not select an optimized subset.

### 4. Identify changed functions

After editing a tracked Shopkit function:

```bash
uv run rtso changed --root demo/shopkit
```

This compares the working tree with `HEAD`. To compare two commits instead:

```bash
uv run rtso changed HEAD~1..HEAD --root demo/shopkit
```

Use the same project root for collection and change detection so function IDs
match. Git detection considers tracked Python changes, not untracked files;
module-level changes are currently excluded. A manual changed-function list is
also valid input for the future optimizer.

## Architecture and reading order

```text
Application + pytest tests --> collector --> coverage.json
Git diff + Python source -----------------> changed function names

Those two inputs will feed our future selection algorithm.
```

| Location | Responsibility |
| --- | --- |
| `demo/shopkit/shopkit/` | Demo application code |
| `demo/shopkit/tests/` | Tests of the demo application |
| `src/rtso/cli.py` | Define command arguments and dispatch commands |
| `src/rtso/commands.py` | Coordinate collection, change detection, and inspection |
| `src/rtso/reports.py` | Build inspection summaries and format terminal output |
| `src/rtso/collection/runner.py` | Launch pytest in the target project |
| `src/rtso/collection/pytest_plugin.py` | Hook into pytest to record coverage and test runtimes |
| `src/rtso/collection/coverage.py` | Convert recorded line coverage into functions covered per test |
| `src/rtso/collection/line_index.py` | `LineIndex`: map source lines to function names |
| `src/rtso/collection/function_span.py` | `FunctionSpan`: represent and parse function boundaries |
| `src/rtso/collection/git_changes.py` | Map Git diff lines to changed functions |
| `src/rtso/coverage_table.py` | Store and validate test IDs, runtimes, and covered functions |
| `src/rtso/files.py` | Read/write JSON and CSV data; read changed-function lists |
| `tests/` | Tests of RTSO itself (separate from the demo application's tests) |

Start with `cli.py` for the entry point and available arguments, then `commands.py`
for what each command does. Collection runs through `collection/runner.py`
and `collection/pytest_plugin.py`; inspection uses `files.py` and
`reports.py`. `coverage_table.py` defines the shared data structure.

The `demo/` directory contains a sample application and its test suite to try
RTSO against; see [demo/README.md](demo/README.md). It is not part of the RTSO library.

The command names (`collect`, `changed`, `inspect`) and coverage JSON structure
are unchanged. For direct pytest integration, the plugin module is now
`rtso.collection.pytest_plugin`.

## Data format

```json
{
  "tests": {
    "tests/test_money.py::test_allocate_weighted": {
      "time": 0.001,
      "covers": ["shopkit/money.py::allocate"]
    }
  }
}
```

The numbers above are illustrative. Function IDs use `relative/path.py::name`.
CSV input is also supported: coverage rows use `test,function`; a separate
runtime file uses `test,time` (pass it with `inspect --times`).

## Run the tool's tests

```bash
uv run python -m pytest
uv run ruff check src tests demo
```

The tests cover file formats, source parsing, Git changes, command output, and
actual collection runs. The collection test also runs all 69 Shopkit cases.

## What we build next

Implement a selector that accepts the coverage table and changed-function names
and returns selected test IDs. Keep function names and ordinary sets initially;
there is no need for bitmasks, automatic solver routing, or preprocessing yet.

Then compare the full-suite cost, selected-suite cost, and selection overhead.
Selection and execution should stay separate: selected IDs can be passed to
`uv run python -m pytest` inside the target project.

Coverage is a snapshot and must be refreshed when appropriate. Executing a
function does not guarantee detecting every bug. Summed recorded runtimes are
estimates, not a promise about a later run's elapsed time.

## Code style

Keep imports at the top of each Python file, after its docstring. Add a blank
line before every `if`, `for`, `while`, and `return` statement, including the
first statement in a block, except that a `return` directly after a function
header needs no blank line. Returns following other code still require one.
`elif` and `else` stay attached to their branches;
comprehensions and conditional expressions are not affected.

`uv run ruff check src tests demo` runs Ruff across the tool, tests, and demo. Ruff enforces
imports at the top of the file. The blank-line preferences above are a coding
convention, not enforced by Ruff.

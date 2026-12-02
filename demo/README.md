# Demo application and test suite

Shopkit is a small Python shopping application used to demonstrate RTSO's
coverage and runtime collection. You can point RTSO at your own project instead.

- `shopkit/shopkit/`: sample application code (money, pricing, inventory, and orders).
- `shopkit/tests/`: pytest tests of that sample application, including integration tests.
- `../tests/`: tests of RTSO itself, including an end-to-end collection run against Shopkit.

From the repository root, collect the demo suite's coverage and runtimes:

```bash
uv run rtso collect demo/shopkit --source shopkit --output coverage.json
uv run rtso inspect --coverage coverage.json
```

To run just the demo application's tests:

```bash
(cd demo/shopkit && uv run python -m pytest tests)
```

Set `SHOPKIT_LATENCY_SCALE=0` to skip simulated delays when checking correctness.
Leave delays enabled when demonstrating differences in test runtimes.

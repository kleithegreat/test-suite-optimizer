# Progress check-in (Nov 30)

## Status: implementation complete and evaluated; report drafted

**Working tool** (`rtso`, Nix flake, 41 passing tests incl. property-based checks of every bound):
- `collect`: per-test function coverage + times from any pytest project (coverage.py dynamic
  contexts, one per test; `ast` maps lines to functions).
- `changed`: changed functions from `git diff` (old + new file sides, deletions, decorators).
- `select`: optimal / approximate selection, uncoverable functions, certified quality, `--run`.
- `compare`, `--budget` (max coverage within a time budget), `--redundancy r` (multicover).

**Algorithms:** greedy (lazy, dual-fitting certificate), pricing/primal-dual, LP rounding
(deterministic + randomized), reverse delete / pruning, local search, A* over coverage
bitmasks, branch & bound, HiGHS ILP; kernelization (5 rules) + component decomposition;
budgeted max-coverage (greedy, partial enumeration, ILP); multicover (greedy, ILP).

## Preliminary results (see `results/figures/`)
1. Greedy is within 4-12% of OPT across families, far from its H(d) worst case. Pruning or
   local search closes most of that gap.
2. The LP is almost integral (OPT/LP <= 1.04), so the tool's printed certificate is tight.
3. Overlap f hurts f-approximations (LP rounding 3.3x at f=30). Cost skew destroys
   cost-ignorant greedy (261x).
4. Adversarial families hit H(n), f and n/2 exactly, so each bound is tight.
5. Exact solving is cheap in this domain. The exponential parameter is the number of
   *changed* functions, and the kernel removes most tests. HiGHS < 0.2 s everywhere.
6. Mutation study: the minimum cover detects 65.7% of killable mutants. r=2/3 multicover
   reaches 77/82% at ~5% of the time of running all covering tests.

## Design decisions to be ready to defend
- **Universe = coverable changed functions.** Uncoverable ones are reported, not optimized.
- **Bitsets as Python ints.** Word-parallel set ops with no numpy dependency in hot loops.
- **Branch on the lowest uncovered element in A*.** Out-degree f instead of m, and still
  exact (proof in docs/algorithms.md §6a). Consistent heuristic, so no re-expansions.
- **Kernel before solving.** Each rule preserves optimality, so it is safe for both exact and
  approximate solvers.
- **`auto` = A* for small components, ILP otherwise.** Justified by `scale_k.png`.
- **Function-level coverage counts body lines only.** `def` lines execute at import time.
- **Mutation study runs only covering tests per mutant.** Non-covering tests run identical
  code. Validated by full-suite spot checks (17/17).

## Remaining work (before Dec 7)
- [ ] Run `bench/history_replay.py` on a real open-source repo's git history (script ready).
- [ ] Fill in names / division of labor in `docs/report/report.tex`. Final proofreading.
- [ ] Slides + live demo (`rtso select ... --explain --run` on shopkit; `rtso compare`).
- [ ] Optional: commit-level (multi-function) mutation study, weighted functions (risk scores).

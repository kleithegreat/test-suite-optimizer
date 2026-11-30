# Algorithms: design, correctness, complexity

Notation. Tests `T = {1..m}` with execution times `c_i ≥ 0`. Changed functions
`C`. Coverage `S_i ⊆ F` (functions test `i` executes). The **universe** is
`U = C ∩ (∪_i S_i)` — changed functions some test covers; `C \ U` is reported
as *uncoverable* and is not part of the optimization. `k = |U|`, `nnz = Σ|S_i ∩ U|`,
`f = max_e |{i : e ∈ S_i}|` (overlap / frequency), `d = max_i |S_i ∩ U|`.

**Problem (weighted set cover).** Find `X ⊆ T` with `∪_{i∈X} S_i ⊇ U` minimizing
`c(X) = Σ_{i∈X} c_i`. NP-hard (Karp 1972; vertex cover is the special case
`f = 2`), and no polynomial algorithm achieves `(1-ε) ln k` unless P = NP
(Dinur–Steurer 2014), so the greedy bound below is essentially the best possible
in the worst case.

**LP relaxation** (used for bounds and rounding):

```
(P)  min Σ c_i x_i   s.t.  Σ_{i ∋ e} x_i ≥ 1  ∀e ∈ U,   0 ≤ x ≤ 1
(D)  max Σ p_e       s.t.  Σ_{e ∈ S_i} p_e ≤ c_i  ∀i,   p ≥ 0
```

Weak duality: any feasible `p` gives `Σ p_e ≤ LP* ≤ OPT`. Every algorithm that
produces a dual-feasible `p` therefore *certifies* its own quality a posteriori.

Implementation note: each `S_i ∩ U` is a Python `int` bitset, so union,
difference, subset test and popcount are word-parallel (`O(k/64)` machine ops).

---

## 1. Greedy (Chvátal 1979) — `greedy`

Repeatedly add the test minimizing `c_i / |S_i \ covered|`.

* **Feasibility.** Each step covers ≥ 1 new element (only tests with positive
  gain are candidates) and `U` is coverable, so the loop ends with a cover after
  ≤ k steps.
* **Guarantee `H(d) ≤ ln d + 1`.** When test `i` is chosen and covers `g` new
  elements, charge each the price `p_e = c_i / g`; then `c(X) = Σ p_e`. Consider
  any test `j` and order its elements by when they get covered; when the
  `r`-th-from-last of them is covered, `j` itself still had ≥ r uncovered elements
  so greedy's ratio was ≤ `c_j / r`. Summing, `Σ_{e∈S_j} p_e ≤ c_j H(|S_j|)`.
  Hence `p / H(d)` is dual feasible, so `c(X) = Σ p_e ≤ H(d) · OPT`.
* **Certificate (dual fitting).** We compute
  `α = max_j Σ_{e∈S_j} p_e / c_j` (≤ H(d) by the argument) and report
  `LB = c(X)/α ≤ OPT`. On realistic instances α is close to 1, giving much
  tighter certificates than the worst-case `H(d)`.
* **Tightness.** `generators.greedy_trap(n)` (singletons of cost `1/n, 1/(n-1), …, 1`
  vs. one test covering all for `1+ε`) makes greedy pay exactly `H(n)`; see
  `results/figures/adversarial.png`.
* **Lazy evaluation.** Ratios only increase as coverage grows, so a stale heap
  key is a lower bound on the true ratio. Pop the minimum, recompute its ratio;
  if still ≤ the next key it is the true minimum, else re-push. Identical output
  to eager greedy (verified by property test), much less work.
* **Complexity.** Eager: `O(k · m · k/64)`. Lazy: each re-evaluation is
  `O(k/64)`; in the worst case `O(m k log m)` heap operations, typically close to
  `O(m log m)`. Measured: 15 ms for m = 30 000 tests.

## 2. Pricing / primal–dual (Kleinberg–Tardos §11.4) — `primal-dual`

For each uncovered element `e` (in order), raise `p_e` until some test
containing `e` becomes *tight* (`Σ_{e'∈S_i} p_{e'} = c_i`); select all tight tests.

* **Feasibility.** After processing `e`, the test that went tight contains `e` and
  is selected.
* **Invariant.** Prices stay fair (never exceed any `c_i`) ⇒ `p` is dual feasible
  ⇒ `Σ p_e ≤ OPT`.
* **Guarantee `f`.** Selected tests are tight:
  `c(X) = Σ_{i∈X} Σ_{e∈S_i} p_e ≤ f · Σ_e p_e ≤ f · OPT`, since each `e` lies in ≤ f tests.
* **Tightness.** `primal_dual_trap(n, f)`: f groups of n unit tests, one element per
  f-tuple, "diagonal" tuples first — every test becomes tight, cost `f·n` vs OPT `n`.
* **Complexity.** `O(nnz)` — each element is raised once and touches its ≤ f tests.
* `+prune` removes redundant tests afterwards (keeps the bound, helps a lot in practice).

## 3. LP rounding — `lp-round`, `lp-randomized`

Solve (P) with HiGHS. **Deterministic:** keep `x_i ≥ 1/f`. Each row has ≤ f
variables summing to ≥ 1, so one is ≥ 1/f ⇒ feasible; `c(X) ≤ f · Σ c_i x_i =
f · LP* ≤ f · OPT`. **Randomized:** `⌈ln k⌉+2` rounds of including `i` w.p. `x_i`;
an element survives a round uncovered w.p. `Π(1-x_i) ≤ e^{-1}`, so after the rounds
it is uncovered w.p. ≤ `e^{-2}/k`; leftovers are repaired greedily and the cover
pruned. Expected cost `O(log k) · LP*`. Complexity: one LP (interior point / dual
simplex, polynomial) + `O(nnz)`.

## 4. Reverse delete — `reverse-delete` / `prune`

Start from all tests touching `U`; scan by decreasing cost and drop a test whenever
every element it covers is covered ≥ 2 times by the current set (per-element
counters ⇒ `O(|S_i|)` per check, `O(nnz + m log m)` total).

* **Feasibility** is maintained by the counter check (we only drop a test whose
  elements are all still covered by others). Output is **minimal** (no single test
  removable): a test kept at its turn has an element of count 1, and counts only
  decrease afterwards.
* **No constant guarantee.** `reverse_delete_trap(n)`: n unit singletons + a
  cost-2 test covering everything; the expensive test is redundant at first and is
  dropped, leaving cost n vs OPT 2. Minimal ≠ minimum.
* `prune` applied to another algorithm's cover never increases cost, so it keeps
  that algorithm's guarantee.

## 5. Local search — `local-search`

From greedy+prune, apply strictly improving moves: *drop* a redundant test;
*swap* `s → t` with `c_t < c_s` and `t ⊇ private(s)` (elements only `s` covers);
*2-for-1* `{s1,s2} → t` with `c_t < c_{s1}+c_{s2}` and `t ⊇ private(s1,s2)`.
Each move preserves feasibility (the removed tests' private elements are covered
by `t`; all others still have another cover) and strictly lowers cost, so it
terminates (finitely many covers). Guarantee: inherits greedy's `H(d)`; no new
worst-case bound. One pass costs `O(|X|² · m · k/64)`.

## 6. Exact algorithms

### 6a. A* over coverage states — `astar`

States are bitmasks `M ⊆ U`. From `M`, let `e` be the lowest-index uncovered
element; edges `M → M ∪ S_t` with weight `c_t` for each test `t ∋ e`.

* **Correctness.** (≥) any path from ∅ to U picks tests whose union is U, so its
  cost ≥ OPT. (≤) given an optimal cover `X*`, from any `M` the lowest uncovered
  `e` is covered by some `t ∈ X*` not yet used (a used test's elements are all in
  `M`), so following `X*` gives a path of cost ≤ OPT. Hence `dist(U) = OPT`.
  Branching on one element instead of on all tests is what cuts the out-degree
  from m to `f_e`, and it loses nothing by the (≤) argument.
* **Heuristic.** `h(M) = max_{e∉M} min_{t∋e} c_t`. Admissible (some test must cover
  the max element). Consistent: an edge adding `t` removes only elements whose
  min-cost ≤ c_t, so `h(M) ≤ c_t + h(M ∪ S_t)`. Consistency ⇒ A* never re-opens a
  state and the first time `U` is popped its distance is optimal.
* **Ordering.** Elements are renumbered rarest-first so that branching is
  narrowest near the root.
* **Complexity.** ≤ `2^k` states, each with ≤ f successors: `O(2^k · f · (k/64 + log))`
  time, `O(2^k)` memory — exponential **only in the number of changed functions**,
  not in the suite size, which is why it is the right exact method for RTS (commits
  usually touch few functions, and kernelization shrinks `k` further). In practice
  far fewer states are reached (e.g. 1.5·10^5 at k = 60 on our hard family).

### 6b. Branch and bound — `bnb`

DFS; at each node branch on the uncovered element with the fewest *available*
tests (most constrained first). Child j selects the j-th cheapest candidate and
**forbids** candidates 1..j-1: the children partition the covers of the node, so
every cover is enumerated at most once and none is missed. Prune when
`cost + LB(residual) ≥ incumbent`, where `LB` is the pricing method run on the
residual instance with forbidden tests removed (dual feasible ⇒ valid bound;
`O(nnz)` per node). Incumbent initialized from greedy+prune. With a time limit it
returns the incumbent and the root bound.

### 6c. Integer program — `ilp`

`min c·x, Ax ≥ 1, x ∈ {0,1}^m` solved with HiGHS branch-and-cut via
`scipy.optimize.milp`. Used as the reference optimum in all experiments; reports
`optimal` only when HiGHS proves it, otherwise its dual bound.

## 7. Kernelization (optimality-preserving reductions) — `reduce.py`

Iterated to a fixpoint:

| rule | condition | action | why it is safe |
|---|---|---|---|
| R0 | `S_t ∩ U' = ∅` | drop t | contributes nothing |
| R1 | `c_t = 0` | select t | free |
| R2 | e covered by exactly one test t | select t | every cover contains t |
| R3 | `S_s ⊆ S_t`, `c_s ≥ c_t` | drop s | replace s by t in any cover: still a cover, no costlier |
| R4 | `tests(e) ⊆ tests(g)` | drop g | any test covering e covers g |

Each rule maps an optimal solution of the reduced instance (+ forced tests) to an
optimal one of the original, so **exact on the kernel = exact overall**, and an
α-approximation on the kernel is an α-approximation overall (OPT also pays for
forced tests). Domination candidates are found through the rarest element of
`S_s` (R3) and by AND-ing the masks of the tests covering `e` (R4), giving
roughly `O(nnz · f)` per round instead of `O(m²)`.

**Decomposition.** Elements sharing a test are connected (union–find,
`O(nnz α)`). Every test lies inside one component, so components are independent
and `OPT = Σ OPT_component`. Exponential exact methods then pay `2^{k_component}`
instead of `2^k`.

**Pipeline (`auto`).** restrict → kernelize → decompose → per component: A* if
`k ≤ 18` (state cap 3·10^5), else HiGHS ILP (time limit), falling back to the better
of the ILP incumbent and local search. Feasibility is asserted on the final
selection; the report includes a certified lower bound (max of the solver's dual
bound and the LP bound) so any non-optimal answer comes with a provable ratio.

## 8. Extensions

* **Budgeted maximum coverage** (`--budget B`): maximize the number of changed
  functions covered within B seconds. Greedy + best single test:
  `(1 - 1/e)/2`-approximation; partial enumeration over seeds of 3 tests +
  greedy: `(1 - 1/e)` (Khuller–Moss–Naor 1999), `O(m^3)` greedy runs; exact
  MILP. Gives the time/coverage Pareto curve.
* **Multicover** (`--redundancy r`): cover each changed function by
  `min(r, f_e)` distinct tests. Greedy is `H(d)`-approximate for multicover;
  exact via MILP with right-hand side `r_e`. Motivated by the mutation study:
  one covering test often does not *check* the changed behaviour.

## 9. Scope / threats to validity

The objective is coverage of the supplied data. Function-level coverage is
collected on one revision; a change can alter which functions a test reaches
(new calls), module-level code changes are not attributed to functions, and
covering a function does not mean the test observes the bug (see the mutation
study). The `safe` baseline (all tests touching the change) is the standard
"modification-traversing" selection; our optimized selection is a deliberate
trade of some detection power for time, which `--redundancy` lets the user tune.

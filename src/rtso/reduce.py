"""Optimality-preserving reductions ("kernelization") and decomposition.

Applied repeatedly until nothing changes:

R0  Irrelevant test: S_t = {} (touches no remaining changed function) -> drop.
R1  Free test: c_t = 0 -> select it (cannot increase cost).
R2  Essential test: an element covered by exactly one test t -> select t
    (every cover contains t).
R3  Dominated test: S_s ⊆ S_t, c_s >= c_t, s != t -> drop s.  Any cover using
    s stays a cover, at no greater cost, when s is replaced by t.
    (Exact duplicates keep the lowest index.)
R4  Dominated element: tests(e) ⊆ tests(g) -> drop g.  Any test covering e also
    covers g, so every cover of the remaining elements already covers g.

Selecting a test removes its elements from the universe.  Each rule maps an
optimal solution of the reduced instance plus the forced tests to an optimal
solution of the original, so solving the kernel exactly solves the input
exactly, and an alpha-approximation on the kernel is an alpha-approximation
overall (forced tests are paid by OPT too).

Decomposition: elements are connected when some test covers both.  A test
lies entirely inside one connected component, so the problem splits into
independent sub-problems whose optimal costs add up.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import SetCoverInstance, bits, popcount


@dataclass
class Kernel:
    original: SetCoverInstance
    forced: list[int]  # original test indices that must be selected
    tests: list[int]  # surviving original test indices
    elements: list[int]  # surviving original element indices
    stats: dict = field(default_factory=dict)

    def instance(self) -> tuple[SetCoverInstance, list[int]]:
        return self.original.subinstance(self.tests, self.elements)


def reduce_instance(inst: SetCoverInstance, *, rules: str = "01234", max_rounds: int = 1000) -> Kernel:
    costs = inst.costs
    alive_tests = {i for i, m in enumerate(inst.masks) if m}
    remaining = inst.universe  # elements still to cover
    forced: list[int] = []
    stats = {r: 0 for r in ("R0", "R1", "R2", "R3", "R4")}
    stats["R0"] = inst.m - len(alive_tests)
    dropped_elems = 0  # dominated elements: implied, not yet covered

    def eff(i: int) -> int:
        return inst.masks[i] & remaining

    def select(i: int) -> None:
        nonlocal remaining
        forced.append(i)
        alive_tests.discard(i)
        remaining &= ~inst.masks[i]

    for _ in range(max_rounds):
        changed = False
        # R0: drop tests with no remaining elements
        for i in [i for i in alive_tests if eff(i) == 0]:
            alive_tests.discard(i)
            stats["R0"] += 1
            changed = True
        # R1: free tests
        if "1" in rules:
            for i in [i for i in alive_tests if costs[i] == 0]:
                if eff(i):
                    select(i)
                    stats["R1"] += 1
                    changed = True
        # element -> tests incidence (bitset over test indices)
        tests_of: dict[int, int] = {e: 0 for e in bits(remaining)}
        for i in alive_tests:
            for e in bits(eff(i)):
                tests_of[e] |= 1 << i
        # R2: essential tests
        if "2" in rules:
            for e, ts in tests_of.items():
                if (remaining >> e) & 1 and popcount(ts) == 1:
                    i = ts.bit_length() - 1
                    if i in alive_tests:
                        select(i)
                        stats["R2"] += 1
                        changed = True
            if changed:
                continue
        # R3: dominated tests (candidates share the rarest element of s)
        if "3" in rules:
            for s in sorted(alive_tests, key=lambda i: (-costs[i], -i)):
                ms = eff(s)
                if not ms:
                    continue
                rare = min(bits(ms), key=lambda e: popcount(tests_of[e]))
                for t in bits(tests_of[rare]):
                    if t == s or t not in alive_tests:
                        continue
                    mt = eff(t)
                    if ms & ~mt == 0 and (costs[s] > costs[t] or (costs[s] == costs[t] and (ms != mt or t < s))):
                        alive_tests.discard(s)
                        for e in bits(ms):
                            tests_of[e] &= ~(1 << s)
                        stats["R3"] += 1
                        changed = True
                        break
        # R4: dominated elements.  tests(e) ⊆ tests(g)  <=>  g in every test covering e.
        if "4" in rules:
            for e in sorted(bits(remaining)):
                if not (remaining >> e) & 1:
                    continue
                common = remaining
                for t in bits(tests_of[e]):
                    common &= inst.masks[t]
                common &= ~(1 << e)
                for g in bits(common):
                    # identical incidence: keep the smaller index
                    if tests_of[g] == tests_of[e] and g < e:
                        continue
                    remaining &= ~(1 << g)
                    dropped_elems += 1
                    stats["R4"] += 1
                    changed = True
        if not changed:
            break

    tests = sorted(i for i in alive_tests if eff(i))
    elements = list(bits(remaining))
    stats.update(
        forced=len(forced),
        kernel_tests=len(tests),
        kernel_elements=len(elements),
        original_tests=inst.m,
        original_elements=inst.k,
    )
    return Kernel(original=inst, forced=forced, tests=tests, elements=elements, stats=stats)


def components(inst: SetCoverInstance) -> list[tuple[list[int], list[int]]]:
    """Split into independent components; returns (tests, elements) per part."""
    parent = list(range(inst.k))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for m in inst.masks:
        es = list(bits(m))
        for a in es[1:]:
            ra, rb = find(es[0]), find(a)
            if ra != rb:
                parent[ra] = rb
    groups: dict[int, list[int]] = {}
    for e in range(inst.k):
        groups.setdefault(find(e), []).append(e)
    tests_of_group: dict[int, list[int]] = {r: [] for r in groups}
    for i, m in enumerate(inst.masks):
        if m:
            tests_of_group[find((m & -m).bit_length() - 1)].append(i)
    return [(tests_of_group[r], els) for r, els in groups.items()]

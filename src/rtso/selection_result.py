"""The tests chosen by a selector and any targets it could not cover."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SelectionResult:
    selected_tests: tuple[str, ...]
    uncovered_functions: frozenset[str]

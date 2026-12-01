"""Represent and parse the source-line span of each Python function."""

from __future__ import annotations

import ast
from dataclasses import dataclass


@dataclass(frozen=True)
class FunctionSpan:
    qualname: str
    start: int  # first decorator line (or def line)
    body_start: int
    end: int


def parse_function_spans(source: str) -> list[FunctionSpan]:
    tree = ast.parse(source)
    spans: list[FunctionSpan] = []

    def visit(node: ast.AST, prefix: str) -> None:

        for child in ast.iter_child_nodes(node):

            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = f"{prefix}{child.name}"
                start = min([child.lineno] + [d.lineno for d in child.decorator_list])
                spans.append(FunctionSpan(q, start, child.body[0].lineno, child.end_lineno or child.lineno))
                visit(child, f"{q}.<locals>.")
            elif isinstance(child, ast.ClassDef):
                visit(child, f"{prefix}{child.name}.")
            else:
                visit(child, prefix)

    visit(tree, "")

    return spans



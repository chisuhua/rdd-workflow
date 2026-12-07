"""Scan test sources for wall-clock performance assertions.

Matching shape: an ``assert`` line comparing a timing variable (``elapsed*`` /
``per_op*``) against a numeric literal with ``<``. The hit is attributed to the
enclosing ``def`` via ``ast``, so line shifts do not churn the whitelist.

The pattern is assembled from fragments on purpose: this module lives under
``tests/`` and therefore must not match its own scan (the repo gate counts raw
hits against the declared whitelist).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple

__all__ = ["scan_tree"]

_HEAD = "assert"
_TAIL = "[0-9]"

_HIT_RE = re.compile(_HEAD + r".*(elapsed|per_op)" + r".*<" + r"[ ]*" + _TAIL)


def _enclosing_functions(source: str) -> Dict[int, str]:
    """Map 1-based line number -> innermost enclosing function name."""
    mapping: Dict[int, str] = {}

    class _V(ast.NodeVisitor):
        def __init__(self) -> None:
            self.stack: List[str] = []

        def _visit_fn(self, node) -> None:
            self.stack.append(node.name)
            end = getattr(node, "end_lineno", node.lineno)
            for line in range(node.lineno, end + 1):
                mapping[line] = self.stack[-1]
            for child in node.body:
                self.visit(child)
            self.stack.pop()

        visit_FunctionDef = _visit_fn
        visit_AsyncFunctionDef = _visit_fn

    _V().visit(ast.parse(source))
    return mapping


def scan_tree(tests_dir: Path) -> Set[Tuple[str, str, int]]:
    """Return ``{(file name, function name, hit count)}`` for wall-clock asserts."""
    counts: Dict[Tuple[str, str], int] = {}
    for path in sorted(Path(tests_dir).rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        hits = [i + 1 for i, line in enumerate(source.splitlines()) if _HIT_RE.search(line)]
        if not hits:
            continue
        try:
            owners = _enclosing_functions(source)
        except SyntaxError:
            continue
        for line_no in hits:
            key = (path.name, owners.get(line_no, "<module>"))
            counts[key] = counts.get(key, 0) + 1
    return {(name, func, count) for (name, func), count in counts.items()}

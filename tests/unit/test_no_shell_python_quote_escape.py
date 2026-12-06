"""Lint：单引号包裹的 `python3 -c` 程序体内不得出现引号逃逸。

逃逸形态：bash 的单引号字符串里再写单引号 ⇒ 字符串提前闭合 ⇒ 传给 python 的
程序体里出现**裸标识符** ⇒ 运行期 NameError。
`_lib/archive.sh::prune_planner_handoff_change`（原名 prune_planner_handoff_awaiting）已经踩过一次
（见 improvement `fix-archive-prune-log-escape`）。

规则只禁这一种形态：
  * 程序体以 **单引号** 包裹（`python3 -c '...'`）时，`os.environ[` 之后
    **不得**紧跟单引号或标识符字符（那两种都会逃逸）；
  * 紧跟**双引号**（`os.environ["X"]`）是合法的；
  * `-c "..."` 双引号形态整体不扫（避免误伤合法用法）。

扫描用 bash 引号状态机近似实现：单引号段内遇到 `os.environ[` 即检查其后一个字符。
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCAN_ROOTS = ("_lib", "skills")

# 显式白名单（仓库相对路径）。默认为空 ⇒ 白名单为空即通过。
WHITELIST: set[str] = set()

PY_C_SINGLE = re.compile(r"python3?\s+-c\s+'")


def _scan_text(text: str) -> list[tuple[int, str]]:
    """返回 [(行号, 命中片段)]；空列表 = 无逃逸。"""
    hits: list[tuple[int, str]] = []
    for m in PY_C_SINGLE.finditer(text):
        pos = m.end()  # 刚过开引号
        while True:
            idx = text.find("os.environ[", pos)
            if idx == -1:
                break
            # 该命中是否仍在本单引号段内？开引号到命中之间的单引号个数为奇数
            # ⇒ 单引号段已提前闭合 ⇒ 该命中已在程序体之外（shell 代码）⇒ 不管。
            if text.count("'", m.end(), idx) % 2 == 1:
                break
            tail = idx + len("os.environ[")
            nxt = text[tail: tail + 1]
            if nxt != '"':  # 双引号 = 合法；单引号 / 标识符 = 逃逸
                line = text.count("\n", 0, idx) + 1
                hits.append((line, text[idx: idx + 40].split("\n")[0]))
            pos = tail
    return hits


def _repo_files() -> list[Path]:
    out: list[Path] = []
    for root in SCAN_ROOTS:
        out.extend(sorted((REPO / root).rglob("*.sh")))
    return out


def test_lint_detects_the_escaped_form() -> None:
    bad = "python3 -c '\nimport os\nprint(os.environ['CHANGE_NAME'])\n'"
    hits = _scan_text(bad)
    assert hits, "扫描器必须能抓住已知的逃逸形态"


def test_lint_accepts_the_double_quoted_form() -> None:
    good = 'python3 -c \'\nimport os\nprint(os.environ["CHANGE_NAME"])\n\''
    assert _scan_text(good) == []


def test_lint_ignores_double_quoted_payloads() -> None:
    good = 'python3 -c "import os; print(os.environ[\'CHANGE_NAME\'])"'
    assert _scan_text(good) == []


def test_repo_has_no_quote_escape() -> None:
    offenders: list[str] = []
    for f in _repo_files():
        rel = f.relative_to(REPO).as_posix()
        if rel in WHITELIST:
            continue
        for line, snippet in _scan_text(f.read_text(encoding="utf-8", errors="replace")):
            offenders.append(f"{rel}:{line}: {snippet}")
    assert offenders == [], "单引号 python3 -c 程序体内出现引号逃逸:\n" + "\n".join(offenders)

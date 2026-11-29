#!/usr/bin/env python3
"""canonical-root spec 对齐自检（归档前 fail-fast）。

判据（与 `.rddf/improvements/fix-canonical-root-contract-spec.md` 的 AC1–AC4 对齐）：

1. delta 里每处 `toplevel` 必须命中登记 allowlist（`#### Scenario:` 标题行豁免 ——
   标题留旧名是场景守恒规则的已知代价）；
2. 每个 requirement 的 `#### Scenario:` 标题**有序列表**与**主 spec**逐条相同（不追加新场景、不改名）；
3. 4 个 invariant id 各出现一次 + 三分支关键词齐备；
4. delta 的 `modifies:` 行指向本 change 要改的 capability。

用法：``python3 tests/scripts/check_canonical_root_spec_alignment.py``
退出码：0 = 通过；1 = 有失败项（逐条打印）。
"""
from __future__ import annotations

import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
CHANGE = "fix-canonical-root-contract-spec"
CAPABILITY = "consolidate-resolve-project-root-helpers"
def _delta_path() -> pathlib.Path:
    """delta 的位置：活动 change 目录优先；归档后落在 ``changes/archive/<date>-<change>/``。"""
    active = REPO / "openspec" / "changes" / CHANGE / "specs" / CAPABILITY / "spec.md"
    if active.is_file():
        return active
    archive_root = REPO / "openspec" / "changes" / "archive"
    for cand in sorted(archive_root.glob(f"*-{CHANGE}")):
        delta = cand / "specs" / CAPABILITY / "spec.md"
        if delta.is_file():
            return delta
    return active


DELTA = _delta_path()
MAIN = REPO / "openspec" / "specs" / CAPABILITY / "spec.md"

REQUIREMENTS = (
    "contract-file-defines-4-invariants",
    "bash-helper-satisfies-contract",
    "python-wrapper-satisfies-contract",
    "python-cli-satisfies-contract",
)
INVARIANTS = (
    "invariant_env_override",
    "invariant_git_probe",
    "invariant_cwd_fallback",
    "invariant_function_signature",
)
BRANCH_KEYWORDS = ("canonical project root", "main repo root", "submodule")
#: 唯一允许出现的 toplevel 表述（否定式 + 引用式）
ALLOWED = (
    "not the raw `git rev-parse --show-toplevel` output",
    "ADR-0033",
    "submodule",
)


def _requirement_block(text: str, req: str) -> str | None:
    m = re.search(
        rf"^### Requirement: {re.escape(req)}\s*$(.*?)(?=^### Requirement:|^## |\Z)",
        text,
        re.M | re.S,
    )
    return m.group(1) if m else None


def _scenarios(block: str) -> list[str]:
    return re.findall(r"^#### Scenario: (.+)$", block, re.M)


def main() -> int:
    if not DELTA.is_file():
        print(f"❌ delta 不存在：{DELTA}")
        return 1
    if not MAIN.is_file():
        print(f"❌ 主 spec 不存在：{MAIN}")
        return 1

    text = DELTA.read_text(encoding="utf-8")
    main_text = MAIN.read_text(encoding="utf-8")
    failures: list[str] = []

    # ① token 级 allowlist
    for i, line in enumerate(text.split("\n"), 1):
        if "toplevel" not in line or line.startswith("#### Scenario:"):
            continue
        if not any(allowed in line for allowed in ALLOWED):
            failures.append(f"[allowlist] D{i}: {line.strip()[:120]}")

    # ② 场景守恒（有序列表逐条相同）
    for req in REQUIREMENTS:
        d = _requirement_block(text, req)
        m = _requirement_block(main_text, req)
        if d is None:
            failures.append(f"[scenario] delta 缺 requirement：{req}")
            continue
        if m is None:
            failures.append(f"[scenario] 主 spec 缺 requirement：{req}")
            continue
        if _scenarios(d) != _scenarios(m):
            failures.append(
                f"[scenario] {req} 的场景列表与主 spec 不一致：\n"
                f"    delta: {_scenarios(d)}\n    main : {_scenarios(m)}"
            )

    # ③ invariant id 与三分支关键词
    # invariant id 的计数限定在「invariant 清单」那个 requirement 内 ——
    # 其它 requirement（CLI 层例外）也会提到 invariant_env_override ⇒ 全局计数会误判。
    inv_block = _requirement_block(text, "contract-file-defines-4-invariants") or ""
    for inv in INVARIANTS:
        count = inv_block.count(inv)
        if count != 1:
            failures.append(
                f"[invariant] contract-file-defines-4-invariants 内 {inv} 计数 = {count}（期望 1）"
            )
    for req in REQUIREMENTS:
        block = _requirement_block(text, req) or ""
        for kw in BRANCH_KEYWORDS:
            if kw not in block:
                failures.append(f"[keyword] {req} 缺关键词：{kw}")

    # ④ modifies 指向
    if f"modifies: {CAPABILITY}" not in text:
        failures.append(f"[target] delta 缺 `modifies: {CAPABILITY}`")

    if failures:
        print("❌ canonical-root spec 对齐自检失败：")
        for f in failures:
            print("  - " + f)
        return 1
    print("✅ canonical-root spec 对齐自检通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())

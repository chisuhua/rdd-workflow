#!/usr/bin/env python3
"""canonical-root spec 对齐自检（归档前 fail-fast）。

判据（与两份 improvement 的 AC1–AC4 对齐）：

1. delta 里每处 `toplevel` 必须命中登记 allowlist（`#### Scenario:` 标题行豁免 ——
   标题留旧名是场景守恒规则的已知代价）；
2. 每个 requirement 的 `#### Scenario:` 标题**有序列表**与**主 spec**逐条相同（不追加新场景、不改名）；
3. invariant id 各出现一次（仅 capability `consolidate-…` 有 invariant 清单）+ 三分支关键词齐备；
4. delta 的 `modifies:` 行指向本 change 要改的 capability。

用法：``python3 tests/scripts/check_canonical_root_spec_alignment.py [capability]``
（不传参数 ⇒ 默认检查 `consolidate-resolve-project-root-helpers`）。
退出码：0 = 通过；1 = 有失败项（逐条打印）。
"""
from __future__ import annotations

import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]

#: 每个 capability 一份配置（change 名 / requirement 列表 / invariant 清单所在 requirement）
CONFIGS: dict[str, dict] = {
    "consolidate-resolve-project-root-helpers": {
        "change": "fix-canonical-root-contract-spec",
        "requirements": (
            "contract-file-defines-4-invariants",
            "bash-helper-satisfies-contract",
            "python-wrapper-satisfies-contract",
            "python-cli-satisfies-contract",
        ),
        "invariant_req": "contract-file-defines-4-invariants",
        "invariants": (
            "invariant_env_override",
            "invariant_git_probe",
            "invariant_cwd_fallback",
            "invariant_function_signature",
        ),
    },
    "add-skill-layer-resolve-project-root-helper": {
        "change": "fix-canonical-root-wrapper-spec",
        "requirements": ("skill-layer-python-wrapper",),
        # 该 capability 不含 invariant 清单（那在 consolidate-… 里）⇒ 不做 id 计数
        "invariant_req": None,
        "invariants": (),
    },
}

BRANCH_KEYWORDS = ("canonical project root", "main repo root", "submodule")
#: 唯一允许出现的 toplevel 表述（否定式 + 引用式）
ALLOWED = (
    "not the raw `git rev-parse --show-toplevel` output",
    "ADR-0033",
    "submodule",
)


def _delta_path(change: str, capability: str) -> pathlib.Path:
    """delta 的位置：活动 change 目录优先；归档后落在 ``changes/archive/<date>-<change>/``。"""
    active = REPO / "openspec" / "changes" / change / "specs" / capability / "spec.md"
    if active.is_file():
        return active
    archive_root = REPO / "openspec" / "changes" / "archive"
    for cand in sorted(archive_root.glob(f"*-{change}")):
        delta = cand / "specs" / capability / "spec.md"
        if delta.is_file():
            return delta
    return active


def _requirement_block(text: str, req: str) -> str | None:
    m = re.search(
        rf"^### Requirement: {re.escape(req)}\s*$(.*?)(?=^### Requirement:|^## |\Z)",
        text,
        re.M | re.S,
    )
    return m.group(1) if m else None


def _scenarios(block: str) -> list[str]:
    return re.findall(r"^#### Scenario: (.+)$", block, re.M)


def check(capability: str) -> int:
    cfg = CONFIGS[capability]
    change = cfg["change"]
    delta_p = _delta_path(change, capability)
    main_p = REPO / "openspec" / "specs" / capability / "spec.md"

    if not delta_p.is_file():
        print(f"❌ delta 不存在：{delta_p}")
        return 1
    if not main_p.is_file():
        print(f"❌ 主 spec 不存在：{main_p}")
        return 1

    text = delta_p.read_text(encoding="utf-8")
    main_text = main_p.read_text(encoding="utf-8")
    failures: list[str] = []

    # ① token 级 allowlist
    for i, line in enumerate(text.split("\n"), 1):
        if "toplevel" not in line or line.startswith("#### Scenario:"):
            continue
        if not any(allowed in line for allowed in ALLOWED):
            failures.append(f"[allowlist] D{i}: {line.strip()[:120]}")

    # ② 场景守恒（有序列表逐条相同）
    for req in cfg["requirements"]:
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

    # ③ invariant id（限定在清单那个 requirement 内 —— 别的 requirement 提到它是合法的层例外说明）
    inv_req = cfg["invariant_req"]
    if inv_req:
        inv_block = _requirement_block(text, inv_req) or ""
        for inv in cfg["invariants"]:
            count = inv_block.count(inv)
            if count != 1:
                failures.append(f"[invariant] {inv_req} 内 {inv} 计数 = {count}（期望 1）")
    for req in cfg["requirements"]:
        block = _requirement_block(text, req) or ""
        for kw in BRANCH_KEYWORDS:
            if kw not in block:
                failures.append(f"[keyword] {req} 缺关键词：{kw}")

    # ④ modifies 指向
    if f"modifies: {capability}" not in text:
        failures.append(f"[target] delta 缺 `modifies: {capability}`")

    if failures:
        print(f"❌ canonical-root spec 对齐自检失败（{capability}）：")
        for f in failures:
            print("  - " + f)
        return 1
    print(f"✅ canonical-root spec 对齐自检通过（{capability}）")
    return 0


def main() -> int:
    capability = sys.argv[1] if len(sys.argv) > 1 else "consolidate-resolve-project-root-helpers"
    if capability not in CONFIGS:
        print(f"❌ 未知 capability：{capability}（可选：{', '.join(CONFIGS)}）")
        return 2
    return check(capability)


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""P3 archive gate — 「债务已登记」判定（ADR-0014 的归档落点）。

Called from ``_lib/archive.sh::archive_gate_check`` (P3). 与 P2.5 门
(``skills/rdd-builder/scripts/phase2_5_review.sh``) **分工不同**，不是重复：

  - P2.5 扫**未提交**的工作区 diff ⇒ 找出本 change 新引入的 TODO 标记；
  - P3 扫**已提交**的 delta（``base..branch_tip``）⇒ 判这些债务**是否已登记**
    （回执存在且写在本次实现窗口内）。

⚠ P3 判的是「债务有没有被登记」，**不是**「债务有没有被清理」—— 清理是人的
决定，门只保证「债务不会消失得无声无息」。

词表 / 豁免策略 / 回执路径三处真源都在 ``_lib/review_debt_checker``（与 P2.5 门
和 rdd-doctor 共用），本文件只做编排 + 消息。

Exit codes: 0 = 允许（无债务 / 已登记 / 无法界定 delta ⇒ 可见的跳过说明）,
             1 = 阻断（发现未登记的债务标记）。
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from _lib.review_debt_checker import (  # noqa: E402
    commit_time,
    effective_exemptions,
    find_persisted_receipt,
    scan_committed_delta,
)


def run_debt_gate(
    project_root: str,
    tasks_root: str,
    change_name: str,
    branch_tip: str,
    base: str,
) -> int:
    """Gate body. ``project_root`` holds ``.rddf/`` (debt receipts);
    ``tasks_root`` is where the code and git live (worktree-first)."""
    scan_root = Path(tasks_root)
    exemptions = effective_exemptions(project_root)
    delta = scan_committed_delta(scan_root, base, branch_tip, exemptions)

    if not delta.scope_established:
        print(
            "ℹ️  review-debt: 无法界定本 change 的提交 delta"
            f"（{base}..{branch_tip}）⇒ 债务登记检查未执行"
        )
        return 0

    if not delta.markers:
        print(
            f"ℹ️  review-debt: 提交 delta（{delta.files_scanned} 个文件）"
            "未发现未登记的 TODO 标记"
        )
        return 0

    # The receipt must have been written **during this implementation window**.
    # The window starts at the branch point (the base commit) — not at the
    # handoff's `updated_at`, which the archive flow itself bumps (the
    # artifact-baseline record) and would therefore make every receipt look
    # stale.
    window_start = commit_time(scan_root, base)
    if window_start is None:
        print(
            "⚠️  review-debt: 无法确定实现窗口起点（base commit 时间未知）"
            "⇒ 接受任何已存在的债务回执"
        )
        window_start = datetime.fromtimestamp(0, tz=timezone.utc)

    try:
        receipt = find_persisted_receipt(project_root, change_name, window_start)
    except OSError as e:
        print(f"❌ review-debt: 债务回执不可读：{e}")
        return 1

    if receipt is not None:
        print(
            f"ℹ️  review-debt: 提交 delta 含 {len(delta.markers)} 处债务标记，"
            f"已登记（{receipt}）"
        )
        return 0

    print(
        f"❌ review-debt: 本 change 的提交 delta 含 {len(delta.markers)} 处"
        "未登记的 TODO 标记 ⇒ 归档被拒"
    )
    for rel, line_no in delta.markers[:20]:
        print(f"   - {rel}:{line_no}")
    if len(delta.markers) > 20:
        print(f"   … 另有 {len(delta.markers) - 20} 处")
    print(
        f"   落债务回执 .rddf/reviews/debt/{change_name}.md"
        f"（旧 .rddf/improvements/cleanup-{change_name}-debt.md 仍兼容）"
    )
    print(
        "   或设 SKIP_REVIEW_DEBT=yes 加 SKIP_REVIEW_DEBT_REASON=..."
        "（会写 bypass 审计）"
    )
    return 1


def main(argv: list[str]) -> int:
    if len(argv) < 5:
        print(
            "usage: archive_debt_gate_cmd.py <project_root> <tasks_root> "
            "<change_name> <branch_tip> <base_sha>",
            file=sys.stderr,
        )
        return 2
    return run_debt_gate(argv[0], argv[1], argv[2], argv[3], argv[4])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

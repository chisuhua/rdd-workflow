"""rdd-doctor category: `commit-gate` —— 声明的**可用性**五面检测。

`ADR-commit-verification-gate` D3 明文决策：仓库未声明 `.rddf/commit-gate.json` ⇒ 三判据**不设门禁**。
⇒ 使用方仓「门禁根本没跑」这件事对 agent **不可见**（commit 照样过）。本 category 让四种不可用状态**可见**：

| 面 | 判据 | 结论 |
|---|---|---|
| ① 未声明 | 声明文件**不存在** | 门禁三判据不设门禁（D3）⇒ 给 `rddf commit-gate init` |
| ② 空壳 | 声明存在且 `is_shell_declaration(...)`（恰好 1 条且命令 ∈ `SHELL_COMMANDS`） | 形同虚设 ⇒ 给非平凡示例 |
| ③ 未 tracked | 声明存在、非空壳，但 `git ls-files --error-unmatch` 失败 | worktree 内无门禁（D3 要求声明须 git-tracked）⇒ 给 `git add` |
| ④ 裸入口 | 声明存在、可用且 tracked，但某条 `verify_commands` 是**裸脚本入口**（`classify_declared_entry` = `bare_script`） | 无法静态判定它是否真的验证 ⇒ 给「改成显式 argv」提示 |
| ⑤ 形态不匹配 | 声明存在、可用、tracked、非裸入口，仓内有 CMake 测试证据（非注释 `add_test(`），声明的命令**全部**是自动推导的非 cmake toolchain 候选且不含 `ctest` | 声明看起来自动推导自另一工具链，与仓内 CMake 入口不匹配 ⇒ 给 `ctest --test-dir build --output-on-failure` 提示 |

⚠ **检测 ≠ 拦截**：本 category 只报 WARNING，**不改** D3 决策、不改声明、不代提交。
⚠ **五面互斥**（按 ① → ② → ③ → ④ → ⑤ 的顺序判，最多一条 finding）。
⚠ **面 ⑤ 只拦自动推导形态**：显式 argv 声明（`explicit_argv`）或已含 `ctest` ⇒ 不报（不替使用方仓决定命令）。
⚠ 判据单一真源 = `_lib/commit_gate_declaration.py`（非平凡枚举、入口分类与声明读法都不在此复制）。
⚠ **面 ④ 只报结构事实**：它说的是「这是裸入口」，**不是**「这是假的」——
裸调用是否真的执行验证不可静态判定（本仓实测：裸 `./test.sh` rc=0 / 打印 40 行 help / 0 用例）。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import List

from doctor_render import Finding, Severity

_PKG_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
if str(_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PKG_ROOT))

from _lib.commit_gate_declaration import (  # noqa: E402
    CTEST_ARGV,
    DECLARATION_REL,
    classify_declared_entry,
    cmake_has_test_evidence,
    is_shell_declaration,
    read_declaration,
    shell_commands_display,
)

_CATEGORY = "commit-gate"


def _is_tracked(project_root: Path, rel: str) -> bool:
    """声明是否 git-tracked（非 git 目录 / 命令失败 ⇒ 视为未 tracked）。"""
    try:
        res = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", rel],
            cwd=str(project_root),
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return res.returncode == 0 and bool(res.stdout.strip())


def run(project_root: Path | str | None = None) -> List[Finding]:
    """Return findings for the `commit-gate` category. Never raises."""
    if project_root is None:
        project_root = os.environ.get("RDDF_PROJECT_ROOT", ".")
    root = Path(project_root)
    decl_path = root / DECLARATION_REL

    # ① 未声明
    if not decl_path.is_file():
        return [
            Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=DECLARATION_REL,
                line=None,
                snippet="declaration missing",
                fix_hint=(
                    "未声明 ⇒ 门禁三判据不设门禁（ADR D3 明文决策）⇒ 该仓的 commit 没有跑过任何验证命令。"
                    " 启用两条路：工具链类仓（ctest / pytest / go / cargo）直接 `rddf commit-gate init`；"
                    "脚本类入口（test.sh / npm test / make test）须**手写** `.rddf/commit-gate.json` 给出显式 argv"
                    "（init 会以 rc=3 拒绝并打印模板）；生成/手写后都须 `git add`"
                ),
            )
        ]

    decl = read_declaration(root)
    # ② 空壳（声明存在但解析失败也按「不可用」报）
    if decl is None:
        return [
            Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=DECLARATION_REL,
                line=None,
                snippet="unparsable",
                fix_hint=(
                    "声明解析失败 ⇒ 门禁视作未声明（ADR D6 fail-closed）⇒ 修复 JSON，"
                    "或 rddf commit-gate init --force 重新生成"
                ),
            )
        ]

    verify_commands = decl.get("verify_commands")
    if is_shell_declaration(verify_commands):
        return [
            Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=DECLARATION_REL,
                line=None,
                snippet=str(verify_commands),
                fix_hint=(
                    f"空壳声明（verify_commands 仅 1 条且命令 ∈ {shell_commands_display()}）"
                    "⇒ 门禁形同虚设 ⇒ 换成真实的验证命令"
                ),
            )
        ]

    # ③ 未 tracked
    if not _is_tracked(root, DECLARATION_REL):
        return [
            Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=DECLARATION_REL,
                line=None,
                snippet="untracked",
                fix_hint=(
                    "声明未 git-tracked ⇒ worktree 内无门禁（ADR D3 要求声明须 tracked，否则静默无门禁）"
                    f" ⇒ git add {DECLARATION_REL}"
                ),
            )
        ]

    # ④ 裸脚本入口（前三面已排除「不可用」形态 ⇒ 这里声明是可用的）
    #
    # 只报**结构**事实：一条不带参数的脚本路径，无法静态判定它是否真的
    # 执行验证。不是断言「它是假的」—— 那需要读脚本正文，而本判据禁止。
    # 汇总成**一条** finding，保持本 category「每面最多一条」的契约。
    bare_entries = [
        argv
        for argv in (verify_commands if isinstance(verify_commands, list) else [])
        if classify_declared_entry(argv, root) == "bare_script"
    ]
    if bare_entries:
        shown = " / ".join(" ".join(argv) for argv in bare_entries[:3])
        extra = f"（另有 {len(bare_entries) - 3} 条）" if len(bare_entries) > 3 else ""
        return [
            Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=DECLARATION_REL,
                line=None,
                snippet=shown,
                fix_hint=(
                    f"{len(bare_entries)} 条裸脚本入口：只有脚本路径、没有参数，"
                    "无法静态判定它是否真的执行验证（本仓实测：裸 ./test.sh rc=0、"
                    "只打印 help、0 个用例）⇒ 改成显式 argv（如 ./test.sh --gates），"
                    f"或确认该脚本无参时确实跑全量验证{extra}"
                ),
            )
        ]

    # ⑤ 形态不匹配（前三/四面已排除「不可用」形态 ⇒ 这里声明是可用的）
    #
    # 收紧触发条件（不替使用方仓决定命令）：只有**全部**命令都是自动推导的
    # 非 cmake `toolchain` 候选、且不含 `ctest`、且仓内有 CMake 测试证据时才报。
    # 作者手写的显式 argv（如 `python3 -m pytest test/python/`）不报。
    commands = verify_commands if isinstance(verify_commands, list) else []
    has_ctest = any(
        isinstance(argv, list) and argv and argv[0] == "ctest" for argv in commands
    )
    all_auto_toolchain = bool(commands) and all(
        classify_declared_entry(argv, root) == "toolchain" for argv in commands
    )
    if (
        commands
        and not has_ctest
        and all_auto_toolchain
        and cmake_has_test_evidence(root)
    ):
        shown = " / ".join(" ".join(argv) for argv in commands[:3])
        ctest_argv = " ".join(CTEST_ARGV)
        return [
            Finding(
                severity=Severity.WARNING,
                category=_CATEGORY,
                file=DECLARATION_REL,
                line=None,
                snippet=f"declaration looks auto-derived ({shown}) but repo has CMake test evidence (add_test)",
                fix_hint=(
                    "仓内 CMakeLists.txt 含 add_test( 而声明仅含自动推导的非 cmake 工具链命令 "
                    f"⇒ 建议 `rddf commit-gate init --force` 重新推导（{ctest_argv}；"
                    "须先完成构建配置：cmake -B build），或在声明中加入 ctest 命令"
                ),
            )
        ]

    return []


__all__ = ["run"]

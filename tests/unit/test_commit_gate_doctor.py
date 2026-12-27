"""rdd-doctor category `commit-gate` —— 声明的**可用性四面**。

判据真源：`_lib/commit_gate_declaration.py`。
⚠ 四面**互斥**（按 未声明 → 空壳/解析失败 → 未 tracked → 裸入口 判，最多一条 finding）；
⚠ 只报 WARNING（检测 ≠ 拦截）。
⚠ 面 ④（裸入口）只报**结构**事实，不断言「它是假的」——裸调用是否真的验证不可静态判定。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "rdd-doctor" / "scripts"))

from checks.commit_gate_check import run  # noqa: E402


def _write_decl(root: Path, payload: dict) -> None:
    path = root / ".rddf" / "commit-gate.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _git_init(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=root, check=True)


def test_missing_declaration_is_reported(tmp_path):
    findings = run(tmp_path)
    assert len(findings) == 1
    assert findings[0].category == "commit-gate"
    assert findings[0].file == ".rddf/commit-gate.json"
    assert "不设门禁" in findings[0].fix_hint
    assert "rddf commit-gate init" in findings[0].fix_hint


def test_fix_hint_offers_both_paths(tmp_path):
    """脚本类仓走 init 会 rc=3 ⇒ 提示必须同时给「init 生成 / 手写声明」两条路。"""
    hint = run(tmp_path)[0].fix_hint
    assert "rddf commit-gate init" in hint
    assert "手写" in hint
    assert "rc=3" in hint


def test_shell_declaration_is_reported(tmp_path):
    _write_decl(tmp_path, {"verify_commands": [["true"]]})
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "空壳" in findings[0].fix_hint
    assert "true" in findings[0].fix_hint


def test_untracked_declaration_is_reported(tmp_path):
    _git_init(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["./test.sh"]]})
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "未 git-tracked" in findings[0].fix_hint
    assert "git add" in findings[0].fix_hint


def _commit_decl(root: Path) -> None:
    subprocess.run(["git", "add", ".rddf/commit-gate.json"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "decl"], cwd=root, check=True)


def test_tracked_non_shell_declaration_is_silent(tmp_path):
    """tracked + 非空壳 + **显式 argv** ⇒ 静默（面 ①–④ 都不命中）。"""
    _git_init(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["./test.sh", "--gates"]]})
    _commit_decl(tmp_path)
    assert run(tmp_path) == []


# --- 面 ④：裸脚本入口 -------------------------------------------------------


def test_bare_script_entry_is_reported(tmp_path):
    """`[["./test.sh"]]` —— 裸脚本入口，无法静态判定是否真的验证。

    注意：这一面之前，同样的声明是**静默**的（只判到「tracked 且非空壳」为止）。
    """
    _git_init(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["./test.sh"]]})
    _commit_decl(tmp_path)
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "./test.sh" in findings[0].snippet
    assert "裸脚本入口" in findings[0].fix_hint
    # 只报结构事实 —— 不得断言「它是假的」
    assert "无法静态判定" in findings[0].fix_hint


def test_explicit_argv_entry_is_not_reported(tmp_path):
    """`[["./test.sh","--gates"]]` —— 显式 argv，不是裸入口（AC2 的反例）。"""
    _git_init(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["./test.sh", "--gates"]]})
    _commit_decl(tmp_path)
    assert run(tmp_path) == []


def test_toolchain_entry_is_not_reported(tmp_path):
    """工具链全量入口**零误报**（AC1 的反例）：pytest / go / cargo / npm test。"""
    for argv in (["python3", "-m", "pytest"], ["go", "test", "./..."],
                 ["cargo", "test"], ["npm", "test"], ["make", "test"]):
        root = tmp_path / argv[0].replace("/", "_")
        root.mkdir()
        _git_init(root)
        _write_decl(root, {"verify_commands": [argv]})
        _commit_decl(root)
        assert run(root) == [], f"{argv} must not be reported"


def test_bare_entry_face_is_one_finding_even_with_many_entries(tmp_path):
    """汇总成**一条** finding —— 保持本 category「每面最多一条」的契约。"""
    _git_init(tmp_path)
    _write_decl(tmp_path, {
        "verify_commands": [["./a.sh"], ["./b.sh"], ["./c.sh"], ["./d.sh"]],
    })
    _commit_decl(tmp_path)
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "另有 1 条" in findings[0].fix_hint


def test_faces_are_mutually_exclusive(tmp_path):
    """空壳 + 未 tracked ⇒ **只报空壳**（不重复报未 tracked）。"""
    _git_init(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["exit", "0"]]})
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "空壳" in findings[0].fix_hint


def test_unparsable_declaration_is_reported_as_unusable(tmp_path):
    path = tmp_path / ".rddf" / "commit-gate.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "解析失败" in findings[0].fix_hint

# --- 面 ⑤：形态不匹配（自动推导的非 cmake toolchain 声明 vs 仓内 CMake 证据）---


def _cmake(root: Path, body: str = "add_test(NAME a COMMAND true)\n") -> None:
    (root / "CMakeLists.txt").write_text(body, encoding="utf-8")


def test_mismatch_face_reports_auto_derived_pytest_with_cmake_evidence(tmp_path):
    _git_init(tmp_path)
    _cmake(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["python3", "-m", "pytest"]]})
    _commit_decl(tmp_path)
    findings = run(tmp_path)
    assert len(findings) == 1
    f = findings[0]
    assert f.file == ".rddf/commit-gate.json"
    assert "ctest --test-dir build --output-on-failure" in f.fix_hint
    assert "cmake -B build" in f.fix_hint


def test_mismatch_face_does_not_fire_for_explicit_argv(tmp_path):
    _git_init(tmp_path)
    _cmake(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["python3", "-m", "pytest", "test/python/"]]})
    _commit_decl(tmp_path)
    assert run(tmp_path) == []


def test_mismatch_face_does_not_fire_when_ctest_declared(tmp_path):
    _git_init(tmp_path)
    _cmake(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["ctest", "--test-dir", "build", "--output-on-failure"]]})
    _commit_decl(tmp_path)
    assert run(tmp_path) == []


def test_mismatch_face_does_not_fire_without_cmake_evidence(tmp_path):
    _git_init(tmp_path)
    _cmake(tmp_path, "enable_testing()\n")
    _write_decl(tmp_path, {"verify_commands": [["python3", "-m", "pytest"]]})
    _commit_decl(tmp_path)
    assert run(tmp_path) == []


def test_mismatch_face_respects_earlier_face_priority(tmp_path):
    """untracked declaration + CMake evidence ⇒ only face ③ (mutually exclusive)."""
    _git_init(tmp_path)
    _cmake(tmp_path)
    _write_decl(tmp_path, {"verify_commands": [["python3", "-m", "pytest"]]})
    findings = run(tmp_path)
    assert len(findings) == 1
    assert "未 git-tracked" in findings[0].fix_hint

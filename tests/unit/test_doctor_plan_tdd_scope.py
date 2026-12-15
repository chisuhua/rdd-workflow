"""plan-tdd：活跃 change 的 plan 必查；历史 plan（git age > 30 天）跳过。

import 模式（必须照抄既有做法，见 tests/unit/test_plan_tdd_check.py:8-13）：
`skills/rdd-doctor` 目录名含**连字符** → `from skills.rdd-doctor... import` 是
**SyntaxError**（连字符被解析成减号）。正确做法是把 `skills/rdd-doctor/scripts`
插进 sys.path 后按包路径 `from checks.plan_tdd_check import run` 导入。
conftest 的 dash-bridge 不含 `rdd-doctor`，救不了这个 import。
"""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
HISTORICAL_DAYS = 30
OLD_DATE = "2020-01-01T00:00:00"

_SCRIPTS_DIR = REPO_ROOT / "skills" / "rdd-doctor" / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))


def _git(root: Path, *args: str, when: str | None = None):
    env = dict(os.environ)
    if when:
        env["GIT_AUTHOR_DATE"] = when
        env["GIT_COMMITTER_DATE"] = when
    subprocess.run(["git", *args], cwd=str(root), check=True, env=env,
                   capture_output=True)


def _init_repo(root: Path):
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@t")
    _git(root, "config", "user.name", "t")


def _write_state(root: Path, changes):
    state = root / ".rddf" / "state"
    state.mkdir(parents=True, exist_ok=True)
    (state / "iteration.json").write_text(json.dumps({"version": 7, "changes": changes}))


def _write_plan(root: Path, stem: str) -> Path:
    plans = root / ".rddf" / "plans"
    plans.mkdir(parents=True, exist_ok=True)
    p = plans / f"{stem}.md"
    p.write_text("# plan without TDD markers\n")
    return p


def test_active_plan_is_flagged(tmp_path, monkeypatch):
    from checks.plan_tdd_check import run as run_check

    _write_plan(tmp_path, "live-change")
    _write_state(tmp_path, [{"name": "live-change", "status": "in_worktree"}])

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(tmp_path)
    assert len(findings) == 1, findings


def test_historical_plan_of_archived_change_is_skipped(tmp_path, monkeypatch):
    """归档 change 的旧 plan → 跳过，不产生 finding（本 change 的降噪目标）。"""
    from checks.plan_tdd_check import run as run_check

    _init_repo(tmp_path)
    _write_plan(tmp_path, "old-change")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "old plan", when=OLD_DATE)
    _write_state(tmp_path, [{"name": "old-change", "status": "archived"}])

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert run_check(tmp_path) == []


def test_active_change_plan_is_checked_even_when_old(tmp_path, monkeypatch):
    """活跃 change 优先于年龄判据 —— 休眠很久后被重新激活的 change 不能被漏掉。"""
    from checks.plan_tdd_check import run as run_check

    _init_repo(tmp_path)
    _write_plan(tmp_path, "revived-change")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "old plan", when=OLD_DATE)
    _write_state(tmp_path, [{"name": "revived-change", "status": "in_worktree"}])

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert len(run_check(tmp_path)) == 1


def test_recent_unregistered_plan_is_flagged(tmp_path, monkeypatch):
    """近期新增但未登记的 plan 仍要检查（保守方向）。"""
    from checks.plan_tdd_check import run as run_check

    _init_repo(tmp_path)
    _write_plan(tmp_path, "orphan-plan")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "plan")
    _write_state(tmp_path, [{"name": "other-change", "status": "archived"}])

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(tmp_path)
    assert len(findings) == 1, findings


def test_open_openspec_change_dir_counts_as_active(tmp_path, monkeypatch):
    """iteration.json 是 gitignored 运行时文件，会 drift；未归档的 change 目录也算活跃。"""
    from checks.plan_tdd_check import run as run_check

    _init_repo(tmp_path)
    _write_plan(tmp_path, "dir-only-change")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "old plan", when=OLD_DATE)
    (tmp_path / "openspec" / "changes" / "dir-only-change").mkdir(parents=True)
    _write_state(tmp_path, [{"name": "dir-only-change", "status": "archived"}])

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(tmp_path)
    assert len(findings) == 1, findings


def test_archived_change_plan_is_checked_when_git_age_unavailable(tmp_path, monkeypatch):
    """git age 不可得（这里是非 git 目录）→ 按「近期」处理，仍然检查。"""
    from checks.plan_tdd_check import run as run_check

    _write_plan(tmp_path, "old-change")
    _write_state(tmp_path, [{"name": "old-change", "status": "archived"}])

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert len(run_check(tmp_path)) == 1


def test_missing_or_broken_state_is_not_fatal(tmp_path, monkeypatch):
    """iteration.json 缺失 / 损坏 → 不得 raise。"""
    from checks.plan_tdd_check import run as run_check

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert run_check(tmp_path) == []                   # 缺失

    state = tmp_path / ".rddf" / "state"
    state.mkdir(parents=True)
    (state / "iteration.json").write_text("{ not json")
    assert run_check(tmp_path) == []                   # 损坏


# ── archive 目录作为正向信号（2026-11-18）────────────────────────────────────
# 动机：5 个 plan 属于已归档 change，却因「最近 30 天内被 touch 过」持续报 WARNING
# ——全是假阳性。archive 目录是**盘上**的正向信号（迭代台账是 gitignored 运行时
# 文件、会被抹掉，所以不用它），《execute》不可能再消费已归档 change 的 plan。

def _make_archive_dir(root: Path, name: str, date: str = "2026-01-01") -> None:
    d = root / "openspec" / "changes" / "archive" / f"{date}-{name}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "tasks.md").write_text("## Tasks\n- [x] t\n")


def test_plan_of_positively_archived_change_is_skipped_even_when_recent(
        tmp_path, monkeypatch):
    """archive 目录在盘上 ⇒ 不论 git age（这里甚至不是 git 仓库）都跳过。"""
    from checks.plan_tdd_check import run as run_check

    _write_plan(tmp_path, "done-change")
    _make_archive_dir(tmp_path, "done-change")

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert run_check(tmp_path) == []


def test_archive_dir_does_not_silence_a_still_active_change(tmp_path, monkeypatch):
    """冲突时以「活跃」为准：同名目录还在 openspec/changes/ 下 ⇒ 仍然检查。"""
    from checks.plan_tdd_check import run as run_check

    _write_plan(tmp_path, "both-change")
    _make_archive_dir(tmp_path, "both-change")
    (tmp_path / "openspec" / "changes" / "both-change").mkdir(parents=True)

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert len(run_check(tmp_path)) == 1


def test_archive_dir_without_date_prefix_is_recognised(tmp_path, monkeypatch):
    """`openspec archive` 正常会加日期前缀，但手建目录也应当被识别。"""
    from checks.plan_tdd_check import run as run_check

    _write_plan(tmp_path, "nodate-change")
    d = tmp_path / "openspec" / "changes" / "archive" / "nodate-change"
    d.mkdir(parents=True)

    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert run_check(tmp_path) == []


# ── 归档命名双向剥日期 + 前缀边界 + creation 时间 (fix-plan-tdd-archive-name-and-recency) ──

def _make_archive_dir_named(root: Path, dirname: str) -> None:
    d = root / "openspec" / "changes" / "archive" / dirname
    d.mkdir(parents=True, exist_ok=True)
    (d / "tasks.md").write_text("## Tasks\n- [x] t\n")


def test_archive_dir_with_date_suffix_is_skipped(tmp_path, monkeypatch):
    """AC-1: 归档目录名是 <change>-<YYYY-MM-DD>（日期后缀）⇒ plan 不报。"""
    from checks.plan_tdd_check import run as run_check, _archived_change_names

    _write_plan(tmp_path, "wave-3-finetune-base-model-pilot-phase1")
    _make_archive_dir_named(
        tmp_path, "wave-3-finetune-base-model-pilot-phase1-2026-09-23"
    )
    assert "wave-3-finetune-base-model-pilot-phase1" in _archived_change_names(tmp_path)
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert run_check(tmp_path) == []


def test_archive_prefix_boundary(tmp_path, monkeypatch):
    """AC-2: prefix boundary `stem + '-'`; non-boundary prefix must still report."""
    from checks.plan_tdd_check import run as run_check

    # foo + archived foo-phase1 ⇒ skipped
    _write_plan(tmp_path, "foo")
    _make_archive_dir(tmp_path, "foo-phase1")
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert run_check(tmp_path) == []

    # bar-amend vs archived bar-amendments-x ⇒ NOT a prefix boundary ⇒ still reported
    (tmp_path / ".rddf" / "plans" / "foo.md").unlink()
    _write_plan(tmp_path, "bar-amend")
    _make_archive_dir(tmp_path, "bar-amendments-x")
    findings = run_check(tmp_path)
    assert len(findings) == 1 and "bar-amend" in findings[0].file


def test_creation_time_used_for_recency(tmp_path, monkeypatch):
    """AC-3: recency is creation time (min), so a later governance commit doesn't revive it."""
    from datetime import datetime, timedelta, timezone

    from checks.plan_tdd_check import run as run_check

    _init_repo(tmp_path)
    old = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
    today = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

    # A: one commit 90 days ago ⇒ out of scope
    _write_plan(tmp_path, "plan-a")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "plan a", when=old)

    # B: created 90 days ago, touched 1 day ago ⇒ still out of scope (creation = min)
    _write_plan(tmp_path, "plan-b")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "plan b", when=old)
    (tmp_path / ".rddf" / "plans" / "plan-b.md").write_text("# touched\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "touch b", when=today)

    # C: created 1 day ago ⇒ in scope
    _write_plan(tmp_path, "plan-c")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "plan c", when=today)

    _write_state(tmp_path, [{"name": "something-else", "status": "archived"}])
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    findings = run_check(tmp_path)
    files = [Path(f.file).stem for f in findings]
    assert files == ["plan-c"], files


def test_untracked_plan_stays_in_scope(tmp_path, monkeypatch):
    """AC-5①: an untracked plan (no commits) stays in scope."""
    from checks.plan_tdd_check import run as run_check

    _init_repo(tmp_path)
    _write_plan(tmp_path, "untracked-plan")
    _write_state(tmp_path, [{"name": "other", "status": "archived"}])
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert len(run_check(tmp_path)) == 1


def test_active_prefix_takes_priority_over_archived_prefix(tmp_path, monkeypatch):
    """AC-6①: active family member matching the prefix wins over archived prefix."""
    from checks.plan_tdd_check import run as run_check

    _write_plan(tmp_path, "fam")
    _make_archive_dir(tmp_path, "fam-phase1")
    _write_state(tmp_path, [{"name": "fam-phase2", "status": "in_worktree"}])
    monkeypatch.setenv("RDDF_PROJECT_ROOT", str(tmp_path))
    assert len(run_check(tmp_path)) == 1


def test_archive_match_is_deterministic_sorted_first():
    """AC-6②: multiple prefix hits ⇒ sorted(archived) first match (deterministic)."""
    from checks.plan_tdd_check import _matched_archive

    assert _matched_archive("foo", {"foo-b", "foo-a", "unrelated"}) == "foo-a"
    assert _matched_archive("foo", {"bar"}) is None

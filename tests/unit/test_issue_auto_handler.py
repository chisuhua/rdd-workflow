"""Unit tests for tools/issue-auto-handler.py (auto-triage + auto-proposal).

Mocks ``gh`` subprocess calls via monkeypatched ``_run_gh``. No network /
real GitHub access. Covers:
  - G2 repo allowlist gate (pass / reject)
  - G3 daily cap gate (boundary)
  - dedup against existing proposal (from_issue.check_dedup)
  - full L2 happy path: proposal + suggestion row + comment + label
  - dry-run: no writes to state / suggestions / proposal
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

import tools.issue_auto_handler as handler  # type: ignore[import-not-found]

from tools.issue_auto_handler import GateResult, RunResult, _gate_allowlist, _gate_daily_cap, run


# ── Fixtures ────────────────────────────────────────────────────────────


@pytest.fixture
def fake_project(tmp_path: Path) -> Path:
    (tmp_path / ".rddf" / "improvements").mkdir(parents=True)
    (tmp_path / "improvement-suggestions.md").write_text(
        "| 提案 | 优先级 | 来源 | 添加时间 | 状态 |\n"
        "|------|--------|------|----------|------|\n",
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture
def sample_issue() -> dict:
    return {
        "number": 42,
        "title": "crash in skills/_lib/x.py",
        "body": "line 1\nline 2",
        "labels": [{"name": "auto-reported"}],
        "html_url": "https://github.com/chisuhua/rdd-workflow/issues/42",
        "createdAt": "2026-09-14T00:00:00Z",
    }


def _issue_list(num: int, title: str = "t") -> str:
    return json.dumps([{
        "number": num,
        "title": title,
        "body": "body",
        "labels": [{"name": "auto-reported"}],
        "html_url": f"https://github.com/x/y/issues/{num}",
        "createdAt": "2026-09-14T00:00:00Z",
    }])


# ── Gate tests ──────────────────────────────────────────────────────────


class TestAllowlistGate:
    def test_pass_when_repo_in_list(self) -> None:
        g = _gate_allowlist("chisuhua/rdd-workflow", "chisuhua/rdd-workflow,foo/bar")
        assert g.passed is True

    def test_reject_when_repo_absent(self) -> None:
        g = _gate_allowlist("evil/forks", "chisuhua/rdd-workflow")
        assert g.passed is False
        assert "not in allowlist" in g.reason

    def test_reject_when_allowlist_empty(self) -> None:
        g = _gate_allowlist("chisuhua/rdd-workflow", "")
        assert g.passed is False
        assert "allowlist empty" in g.reason


class TestDailyCapGate:
    def test_pass_below_cap(self) -> None:
        g = _gate_daily_cap(9, 10)
        assert g.passed is True

    def test_fail_at_cap(self) -> None:
        g = _gate_daily_cap(10, 10)
        assert g.passed is False
        assert "daily cap 10 reached" in g.reason

    def test_boundary_ok(self) -> None:
        g = _gate_daily_cap(0, 0)
        assert g.passed is False  # cap 0 = disabled


# ── Run-level tests (mock gh) ───────────────────────────────────────────


class TestRunGates:
    def test_repo_not_allowlisted_short_circuits(
        self, fake_project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def boom(_args: list[str]) -> str:  # pragma: no cover
            raise AssertionError("_run_gh must not be called when allowlist rejects")
        monkeypatch.setattr(handler, "_run_gh", boom)
        result = run(
            repo="evil/forks",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == []
        assert len(result.failed) == 1
        assert "G2-repo-allowlist" in result.failed[0]["reason"]

    def test_dedup_skips_existing_proposal(
        self, fake_project: Path, sample_issue: dict, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Pre-seed a proposal referencing issue 42 (mirrors check_dedup input)
        proposal = fake_project / ".rddf" / "improvements" / "existing-i42.md"
        proposal.write_text(
            "---\nissue_ref: 42\ngh_repo: chisuhua/rdd-workflow\n---\n# existing\n",
            encoding="utf-8",
        )
        calls: list[list[str]] = []

        def fake_gh(args: list[str]) -> str:
            calls.append(args)
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([sample_issue])
            raise AssertionError(f"unexpected gh call: {args}")

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == []
        assert result.skipped == [{"issue": 42, "reason": "proposal already exists"}]

    def test_daily_cap_respected(
        self, fake_project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        issues = json.dumps([
            {"number": 1, "title": "a", "body": "", "labels": [], "html_url": "", "createdAt": ""},
            {"number": 2, "title": "b", "body": "", "labels": [], "html_url": "", "createdAt": ""},
        ])

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return issues
            # strict mock（AC-7）：非 `issue list` 调用直接 raise，不静默返回 "{}"
            raise AssertionError(f"unexpected gh call: {args}")

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            daily_max=1,
            dry_run=True,
        )
        assert result.processed == [1]
        assert result.skipped == [{"issue": 2, "reason": "daily cap 1 reached"}]
        assert result.daily_remaining == 0


class TestEnqueueLabelSet:
    """AC-1: 并集候选集 + 代码侧单一真源常量。"""

    def test_union_covers_both_labels_and_sorts_globally(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """#1 仅 auto-reported、#2 仅 needs-proposal、#3 双标签 ⇒ 三者都进，且按 number 全局升序。"""
        issues = {
            "auto-reported": [{"number": 1}, {"number": 3}],
            "needs-proposal": [{"number": 2}, {"number": 3}],
        }
        label_args: list[str] = []

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                label = args[args.index("--label") + 1]
                label_args.append(label)
                return json.dumps([
                    {"number": n["number"], "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                    for n in issues.get(label, [])
                ])
            raise AssertionError(f"unexpected gh call: {args}")

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )

        assert result.processed == [1, 2, 3]
        # 每次查询的 --label 值 ∈ 代码侧常量，且**不含逗号**（gh 的 --label 是 AND 语义）
        assert set(label_args) <= set(handler._ENQUEUE_LABELS)
        assert all("," not in v for v in label_args)
        # 两次独立查询（不是一次逗号串）
        assert len(label_args) == len(handler._ENQUEUE_LABELS)

    def test_constant_excludes_triage_label(self) -> None:
        """结构断言：triage-in-progress 是排除项，不得在入队集合内。"""
        assert "triage-in-progress" not in handler._ENQUEUE_LABELS

    def test_constant_is_subset_of_adr_d1_labels(self) -> None:
        """结构断言：常量 ⊆ ADR-0070 D1 表的全部标签。"""
        adr = (Path(handler.__file__).resolve().parents[1] / "docs" / "adr"
               / "ADR-0070-issue-queue-label-contract.md").read_text(encoding="utf-8")
        d1 = adr.split("**D1 —", 1)[1].split("**D2 —", 1)[0]
        table_labels = {
            row.split("|")[1].strip().strip("`")
            for row in d1.splitlines()
            if row.startswith("| `")
        }
        assert set(handler._ENQUEUE_LABELS) <= table_labels


class TestFetchFullBeforeDedup:
    """AC-2: 拉取覆盖 open 候选全集后再 check_dedup + 应用每日上限。"""

    @staticmethod
    def _fake_gh_factory(branch_issues: dict[str, list[int]], limit_seen: list[int]):
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                label = args[args.index("--label") + 1]
                limit = int(args[args.index("--limit") + 1])
                limit_seen.append(limit)
                # fake **严格执行 --limit 截断语义**（形态 ①：取前 N 条）
                nums = branch_issues.get(label, [])[:limit]
                return json.dumps([
                    {"number": n, "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                    for n in nums
                ])
            raise AssertionError(f"unexpected gh call: {args}")
        return fake_gh

    @staticmethod
    def _label_recording_gh(branch_issues: dict[str, list[int]], label_args: list[str]):
        """记录每次查询的 `--label` 值（AC-9：CLI 传入集合 == `_ENQUEUE_LABELS`）。"""
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                label = args[args.index("--label") + 1]
                label_args.append(label)
                return json.dumps([
                    {"number": n, "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                    for n in branch_issues.get(label, [])
                ])
            raise AssertionError(f"unexpected gh call: {args}")
        return fake_gh

    def test_new_issue_beyond_old_100_window_is_not_starved(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """#1-#101 已有 issue_ref 稿；#102 仅 needs-proposal、#103 仅 auto-reported ⇒ 两者都进处理。"""
        for n in range(1, 102):
            (fake_project / ".rddf" / "improvements" / f"old-i{n}.md").write_text(
                f"---\nissue_ref: {n}\ngh_repo: chisuhua/rdd-workflow\n---\n# old\n",
                encoding="utf-8",
            )
        branch = {
            "auto-reported": list(range(1, 102)) + [103],
            "needs-proposal": [102],
        }
        limit_seen: list[int] = []
        monkeypatch.setattr(handler, "_run_gh", self._fake_gh_factory(branch, limit_seen))

        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            daily_max=1000,
            dry_run=True,
        )
        assert 102 in result.processed
        assert 103 in result.processed
        # 去重跳过不消耗每日上限：101 条跳过 + 2 条处理，总上限 1000 远未触顶
        assert result.daily_remaining == 1000 - len(result.processed)

    def test_symmetric_single_branch_over_limit(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """对称 case：单分支 105 个 + 另一分支 1 个 ⇒ 仍不得饿死另一分支的 issue。"""
        branch = {
            "auto-reported": list(range(1, 106)),   # 单分支 105
            "needs-proposal": [200],                # 另一分支 1
        }
        limit_seen: list[int] = []
        monkeypatch.setattr(handler, "_run_gh", self._fake_gh_factory(branch, limit_seen))

        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            daily_max=1000,
            dry_run=True,
        )
        assert 200 in result.processed
        # 请求的 limit 必须 > 105，否则单分支会被截断（**截断语义由 fake 严格执行**）
        assert all(lim > 105 for lim in limit_seen)


class TestZeroResultAndMissingLabel:
    """AC-8: 零命中 / label 不存在 ⇒ 空集 + 可读诊断，**不**炸整轮。"""

    def test_one_branch_zero_result_other_branch_still_processed(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(handler, "_run_gh", TestFetchFullBeforeDedup._fake_gh_factory(
            {"auto-reported": [7], "needs-proposal": []}, []
        ))
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == [7]
        assert result.failed == []

    def test_missing_label_yields_empty_set_with_diagnostic(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """label 不存在 ⇒ gh 非 0 ⇒ 该分支空集 + 诊断；另一分支照常处理。"""
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                label = args[args.index("--label") + 1]
                if label == "needs-proposal":
                    raise RuntimeError("label not found")
                return json.dumps([
                    {"number": 5, "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                ])
            raise AssertionError(f"unexpected gh call: {args}")

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == [5]
        assert result.failed == []
        assert any("needs-proposal" in d for d in handler.handler_diagnostics())

    def test_both_branches_empty_exits_zero(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(handler, "_run_gh", TestFetchFullBeforeDedup._fake_gh_factory({}, []))
        rc = handler.main([
            "--repo", "chisuhua/rdd-workflow",
            "--project-root", str(fake_project),
            "--allowlist", "chisuhua/rdd-workflow",
            "--dry-run",
        ])
        assert rc == 0


class TestLabelCliContract:
    """AC-9: CLI 传入的标签集合 == `_ENQUEUE_LABELS`（本地手工跑与 CI 恒等）。"""

    def test_default_label_set_equals_constant(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        seen: list[str] = []
        monkeypatch.setattr(handler, "_run_gh", TestFetchFullBeforeDedup._label_recording_gh(
            {"auto-reported": [], "needs-proposal": []}, seen
        ))
        handler.main([
            "--repo", "chisuhua/rdd-workflow",
            "--project-root", str(fake_project),
            "--allowlist", "chisuhua/rdd-workflow",
            "--dry-run",
        ])
        assert set(seen) == set(handler._ENQUEUE_LABELS)

    def test_repeated_label_flag_overrides_set(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        seen: list[str] = []
        monkeypatch.setattr(handler, "_run_gh", TestFetchFullBeforeDedup._label_recording_gh(
            {"needs-proposal": [], "auto-reported": []}, seen
        ))
        handler.main([
            "--repo", "chisuhua/rdd-workflow",
            "--project-root", str(fake_project),
            "--allowlist", "chisuhua/rdd-workflow",
            "--label", "needs-proposal",
            "--dry-run",
        ])
        assert seen == ["needs-proposal"]

    def test_default_label_constant_retired(self) -> None:
        """`_DEFAULT_LABEL` 不再作过滤默认值（ADR D1 定的是集合）。"""
        assert not hasattr(handler, "_DEFAULT_LABEL")


class TestNeutralProvenance:
    """AC-5: 纯 needs-proposal 入队的 issue ⇒ 评论不含 auto-reported 字面量。"""

    def test_comment_is_neutral_for_needs_proposal_only_issue(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        issue = {
            "number": 31,
            "title": "manual analysis",
            "body": "body",
            "labels": [{"name": "needs-proposal"}],
            "html_url": "https://github.com/chisuhua/rdd-workflow/issues/31",
            "createdAt": "2026-12-29T00:00:00Z",
        }
        comments: list[str] = []

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([issue])
            if args[0] == "issue" and args[1] == "comment":
                comments.append(args[args.index("--body") + 1])
                return "ok"
            if args[0] == "issue" and args[1] == "edit":
                return "ok"
            raise AssertionError(f"unexpected gh call: {args}")

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=False,
        )
        assert result.processed == [31]
        assert len(comments) == 1
        body = comments[0]
        assert "chisuhua/rdd-workflow#31" in body
        assert "auto-reported" not in body      # **任意形态**都不许出现
        assert "(auto-reported)" not in body


class TestFailureIsolation:
    """AC-4 ③: 单点失败不炸穿整批（RuntimeError 与 TimeoutExpired 各一次）。"""

    @staticmethod
    def _two_issue_gh(fail_on: int, exc: Exception, comments: list[str]):
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([
                    {"number": 1, "title": "a", "body": "", "labels": [], "html_url": "", "createdAt": ""},
                    {"number": 2, "title": "b", "body": "", "labels": [], "html_url": "", "createdAt": ""},
                ])
            if args[0] == "issue" and args[1] == "comment":
                num = int(args[2])
                if num == fail_on:
                    raise exc
                comments.append(str(num))
                return "ok"
            if args[0] == "issue" and args[1] == "edit":
                return "ok"
            raise AssertionError(f"unexpected gh call: {args}")
        return fake_gh

    @pytest.mark.parametrize("exc", [
        RuntimeError("gh exploded"),
        subprocess.TimeoutExpired(cmd="gh", timeout=60),
    ])
    def test_single_failure_does_not_abort_batch(self, fake_project: Path, exc: Exception, monkeypatch: pytest.MonkeyPatch) -> None:
        comments: list[str] = []
        monkeypatch.setattr(handler, "_run_gh", self._two_issue_gh(1, exc, comments))
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=False,
        )
        # run() 不崩溃逃逸
        assert [f["issue"] for f in result.failed] == [1]
        # 失败者不写 processed；后续 issue 仍被处理
        assert 1 not in result.processed
        assert 2 in result.processed
        # 已写 scaffold 文件仍在
        assert list((fake_project / ".rddf" / "improvements").glob("*-i1.md"))


class TestStrictMock:
    """AC-7: fake gh 对 `issue list` 之外的调用直接 raise；dry-run 零远端写 + 零 state 落盘。"""

    def test_strict_mock_raises_on_non_list_call(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([])
            raise AssertionError(f"unexpected gh call: {args}")

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        # 两个分支都返回空 ⇒ 无任何远端写调用 ⇒ 不触发 strict raise
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == []

    def test_dry_run_makes_no_remote_writes_and_no_state(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        calls: list[list[str]] = []

        def fake_gh(args: list[str]) -> str:
            calls.append(args)
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([
                    {"number": 42, "title": "t", "body": "", "labels": [],
                     "html_url": "", "createdAt": ""}
                ])
            raise AssertionError(f"unexpected gh call: {args}")

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == [42]
        assert not [c for c in calls if c[1] in ("edit", "comment")]
        assert not (fake_project / ".rddf" / "state" / ".issue-auto-handler.json").exists()


class TestProvenanceIndependence:
    """AC-6: 溯源指针不依赖标签存活（frontmatter + suggestions 来源列）。"""

    def test_scaffold_frontmatter_and_suggestions_source_column(
        self, fake_project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        issue = {
            "number": 77,
            "title": "manual issue",
            "body": "body",
            "labels": [{"name": "needs-proposal"}],
            "html_url": "https://github.com/chisuhua/rdd-workflow/issues/77",
            "createdAt": "2026-12-29T00:00:00Z",
        }

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([issue])
            return "ok"

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=False,
        )
        assert result.processed == [77]

        scaffold = list((fake_project / ".rddf" / "improvements").glob("*-i77.md"))
        assert len(scaffold) == 1
        text = scaffold[0].read_text(encoding="utf-8")
        assert re.search(r"^issue_ref: 77$", text, re.MULTILINE)
        assert re.search(r"^gh_repo: chisuhua/rdd-workflow$", text, re.MULTILINE)

        suggestions = (fake_project / "improvement-suggestions.md").read_text(encoding="utf-8")
        assert "chisuhua/rdd-workflow#77" in suggestions   # 来源列含 issue 号


class TestWorkflowContract:
    """AC-3 / AC-4 ①②: workflow 的并发策略、commit 条件、消费步骤位置。"""

    @staticmethod
    def _workflow_text() -> str:
        path = (Path(handler.__file__).resolve().parents[1] / ".github" / "workflows"
                / "issue-auto-handler.yml")
        return path.read_text(encoding="utf-8")

    def test_cancel_in_progress_is_false(self) -> None:
        text = self._workflow_text()
        assert "cancel-in-progress: false" in text

    def test_commit_step_condition_is_evaluable_whitelist(self) -> None:
        text = self._workflow_text()
        # 取 commit 步骤的 `if:` 条件
        cond = ""
        in_commit_step = False
        for line in text.splitlines():
            if "name: Commit auto-generated proposals" in line:
                in_commit_step = True
                continue
            if in_commit_step:
                m = re.match(r"^\s*if:\s*(.+?)\s*$", line)
                if m:
                    cond = m.group(1)
                    break
                if line.strip().startswith("run:"):
                    break
        assert cond, "commit 步骤必须有 if: 条件"
        assert cond != "success()"                     # **不接受** success()（失败即丢整批）
        assert any(w in cond for w in ("always()", "!cancelled()", "success() || failure()"))

    def test_consume_step_is_after_push_step(self) -> None:
        text = self._workflow_text()
        names = re.findall(r"^\s*- name:\s*(.+?)\s*$", text, re.MULTILINE)
        push_idx = next(i for i, n in enumerate(names) if "Commit auto-generated proposals" in n)
        consume_idx = next(
            i for i, n in enumerate(names)
            if "Consume needs-proposal" in n
        )
        assert consume_idx > push_idx

    def test_workflow_never_removes_auto_reported(self) -> None:
        """全程不得出现 `--remove-label auto-reported`（来源标签永不移除，AC-3 ③）。"""
        assert "--remove-label auto-reported" not in self._workflow_text()


class TestConsumeTickets:
    """AC-3 ②③④: handler 阶段**不发** --remove-label needs-proposal；消费输入面显式存在。"""

    def test_handler_phase_never_removes_needs_proposal(
        self, fake_project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        issue = {
            "number": 88,
            "title": "manual issue",
            "body": "body",
            "labels": [{"name": "needs-proposal"}],
            "html_url": "",
            "createdAt": "",
        }
        gh_calls: list[list[str]] = []

        def fake_gh(args: list[str]) -> str:
            gh_calls.append(args)
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([issue])
            return "ok"

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=False,
        )
        # write_scaffold / _handle_issue 阶段不发摘票命令
        assert not [c for c in gh_calls if "--remove-label" in c]
        # 全程从不出现 --remove-label auto-reported（来源标签永不移除）
        assert not [c for c in gh_calls if "auto-reported" in c and "--remove-label" in c]

    def test_consume_removes_only_tickets_with_landed_scaffold(
        self, fake_project: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """消费输入面 = 已落地的 issue_ref frontmatter 反查。"""
        # #100 有已落地稿 ⇒ 摘票；#200 无稿 ⇒ 不摘
        (fake_project / ".rddf" / "improvements" / "old-i100.md").write_text(
            "---\nissue_ref: 100\ngh_repo: chisuhua/rdd-workflow\n---\n# old\n",
            encoding="utf-8",
        )
        removes: list[int] = []

        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([
                    {"number": 100, "title": "t", "body": "", "labels": [{"name": "needs-proposal"}],
                     "html_url": "", "createdAt": ""},
                    {"number": 200, "title": "t", "body": "", "labels": [{"name": "needs-proposal"}],
                     "html_url": "", "createdAt": ""},
                ])
            if args[0] == "issue" and args[1] == "edit":
                num = int(args[2])
                if "--remove-label" in args:
                    removes.append(num)
                return "ok"
            raise AssertionError(f"unexpected gh call: {args}")

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = handler.consume_tickets(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
        )
        assert result.removed == [100]
        assert 200 not in removes


class TestHappyPath:
    def test_l2_full_flow(self, fake_project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        issue = {
            "number": 11,
            "title": "[reflect] plan: plan:plan-done:general-error",
            "body": "Reflection Analysis body",
            "labels": [{"name": "auto-reported"}],
            "html_url": "https://github.com/chisuhua/rdd-workflow/issues/11",
            "createdAt": "2026-09-14T00:00:00Z",
        }
        gh_calls: list[list[str]] = []

        def fake_gh(args: list[str]) -> str:
            gh_calls.append(args)
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([issue])
            return "ok"

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            daily_max=10,
            dry_run=False,
        )

        # 1. processed
        assert result.processed == [11]
        assert result.daily_remaining == 9

        # 2. proposal file created under .rddf/improvements/
        proposal_files = list((fake_project / ".rddf" / "improvements").glob("*-i11.md"))
        assert len(proposal_files) == 1

        # 3. suggestion row appended
        suggestions = (fake_project / "improvement-suggestions.md").read_text(encoding="utf-8")
        assert "auto-handler from-issue (chisuhua/rdd-workflow#11)" in suggestions

        # 4. comment + label gh calls issued
        comment_calls = [c for c in gh_calls if c[:2] == ["issue", "comment"]]
        assert len(comment_calls) == 1
        label_calls = [c for c in gh_calls if c[:2] == ["issue", "edit"]]
        assert len(label_calls) == 1
        assert "triage-in-progress" in label_calls[0]

        # 5. state file persisted
        state = json.loads((fake_project / ".rddf" / "state" / ".issue-auto-handler.json").read_text())
        assert state["processed"] == [11]

    def test_dry_run_no_writes(self, fake_project: Path, sample_issue: dict, monkeypatch: pytest.MonkeyPatch) -> None:
        def fake_gh(args: list[str]) -> str:
            if args[0] == "issue" and args[1] == "list":
                return json.dumps([sample_issue])
            return "{}"

        monkeypatch.setattr(handler, "_run_gh", fake_gh)
        result = run(
            repo="chisuhua/rdd-workflow",
            project_root=fake_project,
            allowlist="chisuhua/rdd-workflow",
            dry_run=True,
        )
        assert result.processed == [42]
        assert not (fake_project / ".rddf" / "state" / ".issue-auto-handler.json").exists()
        assert list((fake_project / ".rddf" / "improvements").glob("*.md")) == []
        suggestions = (fake_project / "improvement-suggestions.md").read_text(encoding="utf-8")
        assert "auto-handler" not in suggestions